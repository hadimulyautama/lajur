"""Physical count selection, preview and immutable records with real difference posting."""

# ruff: noqa: S608
# SQL structural fragments are fixed helper expressions; user filters are bound.

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from datetime import date
from typing import Any

from . import accounting as ac
from . import (
    adjustment_batches_ui,
    business_policy,
    configuration,
    history,
    inventory_metadata_ui,
    stocktakes,
)
from . import operations_ui as ui
from . import views as v
from .db import transaction
from .security import require_role

ROOT = "/inventory/counts"
NOTICE = "Jumlah tercatat adalah saldo saat pratinjau, bukan histori yang direkonstruksi. Selisih diposting atomik melalui Averaging; tanpa selisih hanya catatan count, tanpa mutasi atau jurnal palsu. Hitung ulang membuat catatan baru; sumber tetap tersimpan."


def _selection(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, data: dict[str, Any], error: str = ""
) -> ui.UIResult:
    selected = {x.get("product_id") for x in data.get("lines", [])}
    fields = (
        '<div class="form-grid">'
        + ui.entry("Tanggal perhitungan", "date", data, date.today().isoformat(), "date")
        + ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), data)
        + ui.entry("Keterangan", "description", data)
        + "</div>"
    )
    if data.get("previous_stocktake_id"):
        previous = stocktakes.get(conn, str(data["previous_stocktake_id"]))
        fields += (
            '<input type="hidden" name="previous_stocktake_id" value="'
            + v.h(previous["id"])
            + '"><p>Hitung ulang dari '
            + v.link(ROOT + "/" + previous["id"], previous["number"])
            + "; jumlah tercatat akan dibaca ulang dari saldo sekarang.</p>"
        )
    rows = []
    for product in conn.execute(
        "SELECT p.* FROM products p JOIN inventory_items i ON i.product_id=p.id ORDER BY p.name,p.id"
    ):
        if not configuration.master_is_active(conn, "products", product["id"]):
            continue
        rows.append(
            [
                '<label><input type="checkbox" name="line_product_id" value="'
                + v.h(product["id"])
                + '"'
                + (" checked" if product["id"] in selected else "")
                + ">"
                + v.h(product["sku"])
                + "</label>",
                v.h(product["name"]),
                v.h(product["unit"]),
            ]
        )
    fields += (
        "<fieldset><legend>Pilih 1–50 produk yang benar-benar dihitung</legend>"
        + v.table(["Pilih / SKU", "Produk", "Satuan dasar"], rows)
        + "</fieldset>"
    )
    return ui.form(
        "Perhitungan stok fisik",
        NOTICE,
        csrf,
        ROOT + "/preview",
        fields,
        data,
        ROOT,
        "Pratinjau jumlah tercatat",
        error,
    )


def _payload(values: dict[str, Any]) -> dict[str, Any]:
    data = inventory_metadata_ui.from_form(ui._clean(values))
    data.pop("proof", None)
    data.pop("_upload_error", None)
    data["key"] = str(values.get("key", ""))
    columns = values.get("_columns", {})
    if not isinstance(columns, dict):
        raise ac.ValidationError("Kolom perhitungan tidak valid.")
    products = columns.get("line_product_id", [])
    if not isinstance(products, list) or not products:
        raise ac.ValidationError("Pilih sedikitnya satu produk untuk dihitung.")
    if "line_actual_quantity" in columns:
        names = ["line_product_id", "line_actual_quantity", "line_unit_name", "line_value"]
        arrays = [columns.get(n, []) for n in names]
        if any(not isinstance(a, list) for a in arrays) or len({len(a) for a in arrays}) != 1:
            raise ac.ValidationError("Baris produk, aktual, satuan dan nilai tidak seimbang.")
        data["lines"] = [
            dict(zip(["product_id", "actual_quantity", "unit_name", "value"], row, strict=True))
            for row in zip(*arrays, strict=True)
        ]
    else:
        data["lines"] = [{"product_id": x} for x in products]
    return data


def _editor(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, data: dict[str, Any], error: str = ""
) -> ui.UIResult:
    snap = stocktakes.preview(
        conn, str(data.get("warehouse_id", "")), [x["product_id"] for x in data["lines"]]
    )
    states = {x["product"]["id"]: x for x in snap["state"]["products"]}
    fields = (
        '<input type="hidden" name="expected_state_hash" value="'
        + v.h(data.get("expected_state_hash", snap["state_hash"]))
        + '"><div class="form-grid">'
        + ui.entry("Tanggal perhitungan", "date", data, type_="date")
        + ui.entry("Keterangan", "description", data)
        + '<input type="hidden" name="warehouse_id" value="'
        + v.h(data["warehouse_id"])
        + '"><p>Gudang: '
        + v.h(next(n for i, n in ui.options(conn, "warehouses") if i == data["warehouse_id"]))
        + "</p>"
    )
    if data.get("previous_stocktake_id"):
        fields += (
            '<input type="hidden" name="previous_stocktake_id" value="'
            + v.h(data["previous_stocktake_id"])
            + '">'
        )
    protected = ac.subledger_control_accounts(conn)
    fields += (
        ui.choose(
            "Akun selisih (kosong: pemetaan perusahaan)",
            "offset_account_id",
            [(i, n) for i, n in v.account_options(conn) if i not in protected],
            data,
            required=False,
        )
        + '</div><div class="count-lines">'
    )
    for raw in data["lines"]:
        state = states[raw["product_id"]]
        product = state["product"]
        unit = str(raw.get("unit_name") or product["unit"])
        units = [(product["unit"], product["unit"])] + [
            (x["unit_name"], x["unit_name"]) for x in state["conversions"]
        ]
        if unit not in {x[0] for x in units}:
            units.append((unit, unit + " (periksa satuan)"))
        actual = raw.get("actual_quantity", ui.quantity(state["balance"]["quantity_milli"]))
        fields += (
            '<fieldset class="panel editor count-line"><legend>'
            + v.h(product["sku"] + " · " + product["name"])
            + '</legend><input type="hidden" name="line_product_id" value="'
            + v.h(product["id"])
            + '"><p>Tercatat saat pratinjau: <strong>'
            + v.h(ui.quantity(state["balance"]["quantity_milli"]) + " " + product["unit"])
            + "</strong> · nilai stok "
            + ac.amount_display(state["balance"]["value_minor"])
            + '</p><div class="form-grid">'
        )
        fields += (
            ui.entry(
                "Jumlah aktual",
                "line_actual_quantity",
                {"line_actual_quantity": actual},
                type_="number",
                extra='min="0" step="0.001"',
            )
            + ui.choose("Satuan aktual", "line_unit_name", units, {"line_unit_name": unit})
            + ui.entry(
                "Nilai TOTAL selisih masuk IDR (opsional)",
                "line_value",
                {"line_value": raw.get("value", "")},
                type_="number",
                required=False,
                extra='min="0.01" step="0.01"',
            )
            + "</div><p>Kosongkan nilai bila jumlah berkurang/tetap. Untuk kenaikan, kosong memakai rata-rata stok tercatat jika tersedia; stok awal tanpa rata-rata memerlukan nilai selisih positif. Ini nilai selisih, bukan nilai semua stok.</p></fieldset>"
        )
    fields += (
        "</div>"
        + inventory_metadata_ui.fields(conn, data, show_file_hint=False)
        + adjustment_batches_ui.proof_fields(conn, actor, data, "Perhitungan")
    )
    if ui.can_write(ROOT + "/preview"):
        fields += (
            '<button class="button secondary" type="submit" formaction="'
            + ROOT
            + '/preview" formenctype="application/x-www-form-urlencoded">Perbarui jumlah tercatat</button><p>Pratinjau ulang mempertahankan isian, tetapi file baru yang belum tertampung perlu dipilih ulang.</p>'
        )
    return ui.form(
        "Isi jumlah aktual",
        NOTICE,
        csrf,
        ROOT + "/new",
        fields,
        data,
        ROOT,
        "Catat perhitungan dan selisih",
        error,
        multipart=True,
    )


def _records(conn: sqlite3.Connection, params: dict[str, str]) -> Iterator[dict[str, Any]]:
    text = "number||' '||description||' '||metadata_json||' '||state_before_json"
    where, values = history._criteria(params, text, "effective_date")
    if params.get("warehouse_id"):
        where += " AND warehouse_id=?"
        values.append(params["warehouse_id"])
    for row in conn.execute(
        "SELECT id FROM inventory_stocktakes WHERE "
        + where
        + " ORDER BY effective_date DESC,created_at DESC,id DESC",
        values,
    ):  # noqa: S608 — fixed structural criteria, bound inputs.
        yield stocktakes.get(conn, row[0])


def _detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, item: dict[str, Any], printing: bool = False
) -> ui.UIResult:
    path = ROOT + "/" + item["id"]
    actions = v.link(path + "/print", "Cetak perhitungan", "button secondary") + ui.action_link(
        ROOT + "/new?previous=" + item["id"], "Hitung ulang dari saldo terkini", actor
    )
    html = v.page_heading("INVENTORI / COUNT FISIK", item["number"], NOTICE, actions if not printing else "")
    html += (
        '<section class="panel editor"><h2>'
        + v.h(item["company"]["name"])
        + "</h2><p>"
        + v.h(
            item["effective_date"] + " · " + item["metadata"]["warehouse_name"] + " · " + item["description"]
        )
        + "</p><p>Catatan jumlah ketika dihitung; bukan saldo gudang sekarang.</p>"
    )
    if item["previous_stocktake_id"]:
        html += v.link(ROOT + "/" + item["previous_stocktake_id"], "Perhitungan sumber sebelumnya")
    if item["batch_id"]:
        html += v.link(
            "/inventory/adjustment-batches/" + item["batch_id"], "Kelompok selisih dan seluruh jurnal"
        )
    else:
        html += "<p>Tanpa selisih: tidak ada mutasi atau jurnal baru.</p>"
    html += "</section>" + inventory_metadata_ui.detail(item["metadata"])
    html += ui.panel(
        "Jumlah dan nilai saat count",
        [
            "Produk snapshot",
            "Tercatat dasar",
            "Aktual input",
            "Aktual dasar",
            "Selisih dasar",
            "Perubahan nilai IDR",
        ],
        [
            [
                v.h(x["product"]["sku"] + " · " + x["product"]["name"]),
                ui.quantity(x["recorded_quantity_milli"]),
                v.h(x["input_quantity"] + " " + x["input_unit"]),
                ui.quantity(x["actual_quantity_milli"]),
                ui.quantity(x["delta_milli"]),
                ac.amount_display(x["value_delta_minor"]),
            ]
            for x in item["lines"]
        ],
    )
    proofs = conn.execute(
        "SELECT u.id,u.filename,u.content_sha256 FROM stocktake_proofs p JOIN adjustment_uploads u ON u.id=p.upload_id WHERE p.stocktake_id=?",
        (item["id"],),
    ).fetchall()
    if proofs:
        html += ui.panel(
            "Bukti saat perhitungan",
            ["Berkas", "SHA256"],
            [
                [
                    v.h(x["filename"])
                    if printing
                    else v.link(
                        "/inventory/adjustment-batches/uploads/" + x["id"] + "/download", x["filename"]
                    ),
                    v.h(x["content_sha256"]),
                ]
                for x in proofs
            ],
        )
    if not printing:
        return ui.UIResult(item["number"], html, "Inventori")
    body = (
        '<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(item["number"])
        + '</title><link rel="stylesheet" href="/static/billing-print.css"><body class="billing-print"><p class="screen-only">'
        + v.link(path, "Kembali ke perhitungan")
        + "</p>"
        + html
        + "</body></html>"
    )
    return ui.UIResult(body=body.encode(), content_type="text/html; charset=utf-8")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path != ROOT and not path.startswith(ROOT + "/"):
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    if path in {ROOT, ROOT + "/export.csv"} and method == "GET":
        if path.endswith(".csv"):

            def rows() -> Iterator[dict[str, Any]]:
                for item in _records(conn, params):
                    for line in item["lines"]:
                        yield {
                            "number": item["number"],
                            "date": item["effective_date"],
                            "description": item["description"],
                            "warehouse": item["metadata"]["warehouse_name"],
                            "sku": line["product"]["sku"],
                            "product": line["product"]["name"],
                            "recorded": line["recorded_quantity_milli"],
                            "actual": line["actual_quantity_milli"],
                            "delta": line["delta_milli"],
                            "value_delta": line["value_delta_minor"],
                            "operation": line["operation_id"],
                            "batch": item["batch_id"],
                            "previous": item["previous_stocktake_id"],
                        }

            columns = [
                ("number", "Nomor count"),
                ("date", "Tanggal"),
                ("description", "Keterangan"),
                ("warehouse", "Gudang snapshot"),
                ("sku", "SKU snapshot"),
                ("product", "Produk snapshot"),
                ("recorded", "Tercatat milli dasar"),
                ("actual", "Aktual milli dasar"),
                ("delta", "Selisih milli dasar"),
                ("value_delta", "Perubahan nilai minor IDR"),
                ("operation", "ID mutasi"),
                ("batch", "ID kelompok selisih"),
                ("previous", "ID count sumber"),
            ]
            return ui.UIResult(
                stream=history.csv_stream(conn, actor, "stocktakes", params, rows(), columns),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="perhitungan-stok.csv"')],
            )
        with transaction(conn):
            page = history.collect_page(_records(conn, params), params)
        html = v.page_heading(
            "INVENTORI / COUNT FISIK",
            "Perhitungan stok fisik",
            NOTICE,
            ui.action_link(ROOT + "/new", "+ Hitung stok", actor),
        )
        html += history.filters(
            ROOT,
            params,
            extra=ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), params, required=False),
        ) + v.link(ui.url(ROOT + "/export.csv", **params), "Ekspor seluruh hasil CSV", "button secondary")
        html += ui.panel(
            "Catatan perhitungan",
            ["Nomor", "Tanggal", "Keterangan", "Gudang snapshot", "Baris", "Efek"],
            [
                [
                    v.link(ROOT + "/" + x["id"], x["number"]),
                    v.h(x["effective_date"]),
                    v.h(x["description"]),
                    v.h(x["metadata"]["warehouse_name"]),
                    str(len(x["lines"])),
                    "Selisih diposting" if x["batch_id"] else "Tanpa selisih",
                ]
                for x in page.items
            ],
        )
        return ui.UIResult("Perhitungan stok", html + history.pager(ROOT, params, page), "Inventori")
    if path == ROOT + "/new" and method == "GET":
        data, replay = ui._intent(conn, path, params, actor, ROOT + "/{id}")
        if replay:
            return replay
        pending = conn.execute(
            "SELECT request_id FROM approval_request_keys WHERE actor_id=? AND key=?",
            (actor["id"], data["key"]),
        ).fetchone()
        if pending:
            return ui.UIResult(redirect="/approvals/" + pending[0])
        if params.get("previous"):
            previous = stocktakes.get(conn, params["previous"])
            data.update(
                previous_stocktake_id=previous["id"],
                warehouse_id=previous["warehouse_id"],
                description="Hitung ulang " + previous["number"],
                date=max(date.today().isoformat(), previous["effective_date"]),
                lines=[{"product_id": x["product_id"]} for x in previous["lines"]],
            )
        return _selection(conn, actor, csrf, data)
    if path in {ROOT + "/new", ROOT + "/preview"}:
        require_role(actor)
        if method != "POST":
            return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "POST")])
        entered = {**values}
        try:
            data = _payload(values)
            entered.update(data)
            if path.endswith("/preview"):
                data.pop("expected_state_hash", None)
                return _editor(conn, actor, csrf, data)
            if values.get("_upload_error"):
                raise ac.ValidationError(str(values["_upload_error"]))
            identity = stocktakes.create(
                conn, actor, {k: v for k, v in data.items() if k != "key"}, str(values.get("key", ""))
            )
            return ui.UIResult(redirect=ROOT + "/" + identity)
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            message = (
                str(exc)
                if isinstance(exc, ac.ValidationError)
                else "Relasi perhitungan tidak valid; tidak ada posting sebagian."
            )
            if entered.get("lines") and entered.get("warehouse_id"):
                return _editor(conn, actor, csrf, entered, message)
            return _selection(conn, actor, csrf, entered, message)
    match = re.fullmatch(ROOT + r"/([^/]+)(?:/(print))?", path)
    if match and method == "GET":
        return _detail(conn, actor, stocktakes.get(conn, match[1]), bool(match[2]))
    raise LookupError()
