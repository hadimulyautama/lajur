"""Material request lifecycle, history and full-filter exports under inventory permissions."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from . import business_policy, history, inventory
from . import material_workflow as workflow
from . import operations_ui as ui
from . import views as v
from .db import transaction
from .security import require_role

STATES = {"draft": "Draf", "submitted": "Diajukan", "cancelled": "Dibatalkan"}
FULFILLMENT = {
    "open": "Belum dipenuhi",
    "partial": "Sebagian",
    "fulfilled": "Terpenuhi",
    "draft": "Belum diajukan",
    "cancelled": "Ditutup",
}
ACTIONS = {"create": "Dibuat", "edit": "Draf diubah", "submit": "Diajukan", "cancel": "Dibatalkan"}


def detail_actions(conn: sqlite3.Connection, actor: sqlite3.Row, item: dict[str, Any]) -> str:
    root = "/inventory/materials/" + item["id"]
    enabled = business_policy.settings(conn, "inventory")["values"]["material_enabled"]
    action = v.link(root + "/export.csv", "CSV histori material", "button secondary")
    if enabled and item["workflow_state"] == "draft":
        action += ui.action_link(root + "/edit", "Ubah draf", actor)
        action += ui.action_link(root + "/submit", "Ajukan permintaan", actor)
    elif (
        enabled
        and item["workflow_state"] == "submitted"
        and any(x["remaining_milli"] > 0 for x in item["lines"])
    ):
        action += ui.action_link(root + "/issue", "Keluarkan material", actor)
    if item["workflow_state"] != "cancelled" and not any(x["fulfilled_milli"] for x in item["lines"]):
        action += ui.action_link(root + "/cancel", "Batalkan permintaan", actor)
    return action


def history_panel(item: dict[str, Any]) -> str:
    html = (
        '<section class="panel editor"><h2>Status permintaan: '
        + v.h(STATES[item["workflow_state"]])
        + "</h2><p>Versi "
        + str(item["revision"])
        + " · Pemenuhan: "
        + v.h(FULFILLMENT[item["status"]])
        + "</p><p>Tanggal dokumen asli tetap. Perubahan draf/pengajuan/pembatalan tidak memposting jurnal atau stok. Rincian asal dan setiap versi dipertahankan.</p></section>"
    )
    html += ui.panel(
        "Riwayat versi permintaan",
        ["Versi", "Tanggal aksi", "Aksi", "Status", "Alasan", "Rincian saat versi"],
        [
            [
                str(e["revision"]),
                v.h(e["effective_date"]),
                v.h(ACTIONS[e["action"]]),
                v.h(STATES[e["state"]]),
                v.h(e["snapshot"]["reason"]),
                "<br>".join(
                    v.h(
                        line["product"]["sku"]
                        + " · "
                        + line["product"]["name"]
                        + " = "
                        + ui.quantity(line["quantity_milli"])
                    )
                    for line in e["lines"]
                ),
            ]
            for e in item["events"]
        ],
    )
    if not item["events"]:
        html += "<p>Permintaan lama tanpa event dianggap telah diajukan; histori sumber tidak direplay.</p>"
    return html


def _list(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    enabled = business_policy.settings(conn, "inventory")["values"]["material_enabled"]
    with transaction(conn):
        page = history.page_records(conn, "material_requests", params)
        records = [inventory.get_material_request(conn, row["id"]) for row in page.items]
    actions = ui.action_link("/inventory/materials/new", "+ Permintaan baru", actor) if enabled else ""
    html = v.page_heading(
        "INVENTORI / MATERIAL",
        "Permintaan & pemakaian material",
        "Draf perlu diajukan sebelum stok dikeluarkan. Status pengajuan berbeda dari status pemenuhan stok.",
        actions,
    )
    if not enabled:
        html += '<div class="alert" role="status">Modul material nonaktif untuk permintaan/pengeluaran baru. Histori dan koreksi pengembalian tetap tersedia.</div>'
    extra = ui.choose("Status pengajuan", "state", list(STATES.items()), params, required=False) + ui.choose(
        "Gudang", "warehouse_id", ui.options(conn, "warehouses"), params, required=False
    )
    html += history.filters("/inventory/materials", params, extra)
    html += v.link(
        ui.url("/inventory/materials/export.csv", **params),
        "Ekspor semua hasil filter dan histori (CSV)",
        "button secondary",
    )
    html += ui.panel(
        "Permintaan perusahaan aktif",
        [
            "Permintaan",
            "Tanggal",
            "Gudang",
            "Versi",
            "Pengajuan",
            "Pemenuhan",
            "Belum dipenuhi",
            "Sisa permintaan aktif",
        ],
        [
            [
                v.link("/inventory/materials/" + r["id"], r["name"]),
                v.h(r["effective_date"]),
                v.h(r["warehouse"]),
                str(r["revision"]),
                v.h(STATES[r["workflow_state"]]),
                v.h(FULFILLMENT[r["status"]]),
                ui.quantity(sum(x["remaining_milli"] for x in r["lines"])),
                ui.quantity(
                    sum(x["remaining_milli"] for x in r["lines"]) if r["workflow_state"] == "submitted" else 0
                ),
            ]
            for r in records
        ],
    )
    return ui.UIResult("Material", html + history.pager("/inventory/materials", params, page), "Inventori")


def _records(
    conn: sqlite3.Connection, params: dict[str, str], identity: str | None
) -> Iterator[dict[str, Any]]:
    ids = (
        [identity]
        if identity
        else (row["id"] for row in history.iter_records(conn, "material_requests", params))
    )
    for request_id in ids:
        item = inventory.get_material_request(conn, request_id)
        common = {
            "request_id": request_id,
            "request_date": item["effective_date"],
            "name": item["name"],
            "version": item["revision"],
            "state": item["workflow_state"],
            "warehouse_id": item["warehouse_id"],
            "warehouse": item["warehouse"],
        }
        for line in item["lines"]:
            yield {
                **common,
                "record": "current_line",
                "line_id": line["id"],
                "product_id": line["product_id"],
                "sku": line["sku"],
                "product": line["name"],
                "unit": line["unit"],
                "quantity": ui.quantity(line["quantity_milli"]),
                "fulfilled": ui.quantity(line["fulfilled_milli"]),
                "remaining": ui.quantity(line["remaining_milli"]),
                "tags": ",".join(t["tag_id"] for t in item["tags"]),
            }
        for event in item["events"]:
            for line in event["lines"]:
                yield {
                    **common,
                    "record": "event_line",
                    "name": event["snapshot"]["name"],
                    "version": event["revision"],
                    "state": event["state"],
                    "event_id": event["id"],
                    "event_date": event["effective_date"],
                    "reason": event["snapshot"]["reason"],
                    "actor_id": event["actor_id"],
                    "warehouse_id": event["warehouse_id"],
                    "warehouse": event["snapshot"]["warehouse"],
                    "line_id": line["line_id"],
                    "product_id": line["product"]["product_id"],
                    "sku": line["product"]["sku"],
                    "product": line["product"]["name"],
                    "unit": line["product"]["unit"],
                    "quantity": ui.quantity(line["quantity_milli"]),
                    "tags": ",".join(t["tag_id"] for t in event["tags"]),
                }
        for issue in item["issues"]:
            for line in issue["lines"]:
                yield {
                    **common,
                    "record": "issue_line",
                    "version": issue["request_revision"],
                    "event_id": issue["request_event_id"],
                    "state": "submitted_at_issue",
                    "operation_id": issue["operation_id"],
                    "line_id": line["request_line_id"],
                    "product_id": line["product_id"],
                    "event_date": issue["effective_date"],
                    "quantity": ui.quantity(line["quantity_milli"]),
                    "cost": ui.dec(line["cost_minor"]),
                    "returned": ui.quantity(line["returned_milli"]),
                }


def _export(
    conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str], identity: str | None = None
) -> ui.UIResult:
    columns = [
        (k, label)
        for k, label in [
            ("record", "Jenis baris"),
            ("request_id", "ID permintaan"),
            ("name", "Nama permintaan"),
            ("request_date", "Tanggal asal"),
            ("version", "Versi"),
            ("state", "Pengajuan"),
            ("warehouse_id", "ID gudang"),
            ("warehouse", "Gudang"),
            ("event_id", "ID versi"),
            ("event_date", "Tanggal kejadian"),
            ("reason", "Alasan"),
            ("actor_id", "ID pelaku"),
            ("line_id", "ID rincian"),
            ("product_id", "ID produk"),
            ("sku", "SKU"),
            ("product", "Produk saat versi"),
            ("unit", "Satuan dasar"),
            ("quantity", "Qty saat versi/keluar"),
            ("fulfilled", "Dipenuhi bersih kini"),
            ("remaining", "Sisa kini"),
            ("tags", "ID tag"),
            ("operation_id", "ID mutasi sumber"),
            ("cost", "Nilai keluar asli"),
            ("returned", "Qty kembali kini"),
        ]
    ]
    return ui.UIResult(
        stream=history.csv_stream(
            conn, actor, "material_requests", params, _records(conn, params, identity), columns
        ),
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", 'attachment; filename="material-requests.csv"')],
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    if path == "/inventory/materials" and method == "GET":
        return _list(conn, actor, params)
    if path == "/inventory/materials/export.csv" and method == "GET":
        return _export(conn, actor, params)
    match = re.fullmatch(r"/inventory/materials/([^/]+)/(edit|submit|cancel|export\.csv)", path)
    if not match:
        return None
    identity, action = match.groups()
    if action == "export.csv" and method == "GET":
        return _export(conn, actor, params, identity)
    require_role(actor)
    item = inventory.get_material_request(conn, identity)
    target = "/inventory/materials/" + identity
    data, error = dict(values), ""
    if method == "GET":
        data, previous = ui._intent(conn, path, params, actor, target)
        if previous:
            return previous
        if action != "cancel":
            workflow.ensure_enabled(conn)
            if item["workflow_state"] != "draft":
                raise ac.ValidationError("Hanya draf dapat diubah/diajukan.")
    else:
        payload = {k: values.get(k) for k in ["revision", "date", "reason"]}
        if action == "edit":
            cols = values.get("_columns", {})
            products, quantities = cols.get("line_product_id", []), cols.get("line_quantity", [])
            if len(products) != len(quantities):
                raise ac.ValidationError("Jumlah kolom material tidak cocok.")
            payload.update({k: values.get(k) for k in ["name", "warehouse_id", "description"]})
            payload["lines"] = [
                {"product_id": p, "quantity": q} for p, q in zip(products, quantities, strict=True)
            ]
            payload["tag_ids"] = [k[4:] for k, checked in values.items() if k.startswith("tag_") and checked]
            data["lines"] = payload["lines"]
        try:
            workflow.change(conn, actor, identity, action, payload, str(values.get("key", "")))
            return ui.UIResult(redirect=target)
        except ac.ValidationError as exc:
            error = str(exc)
    defaults = [date.today().isoformat(), workflow.latest_date(conn, item)]
    lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
    if lock:
        try:
            defaults.append((date.fromisoformat(lock) + timedelta(days=1)).isoformat())
        except OverflowError:
            raise ac.ValidationError("Tidak ada tanggal terbuka.") from None
    fields = (
        "<p>Dokumen asal "
        + v.h(item["effective_date"])
        + '. Aksi ini nonposting; tidak memindahkan stok atau mengubah jurnal. Tanggal asal tetap, koreksi tanggal melalui pembatalan dan permintaan pengganti.</p><input type="hidden" name="revision" value="'
        + v.h(data.get("revision", item["revision"]))
        + '">'
    )
    fields += ui.entry("Tanggal aksi", "date", data, max(defaults), "date") + ui.entry(
        "Alasan", "reason", data, "Pengajuan material" if action == "submit" else ""
    )
    if action == "edit":
        fields += (
            ui.entry("Nama permintaan", "name", data, item["name"])
            + ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), data, item["warehouse_id"])
            + ui.entry("Keterangan", "description", data, item["description"], required=False)
        )
        fields += ui._tag_fields(conn, data, [t["tag_id"] for t in item["tags"]] if method == "GET" else [])
        fields += '<div class="line-editor" data-line-editor><div data-rows>'
        lines = (
            data.get("lines")
            if method == "POST"
            else [
                {"product_id": x["product_id"], "quantity": ui.quantity(x["quantity_milli"])}
                for x in item["lines"]
            ]
        )
        tracked = ui.options(conn, "products", "WHERE id IN (SELECT product_id FROM inventory_items)")
        for line in lines or [{}]:
            fields += (
                '<div class="line-row">'
                + ui.choose(
                    "Produk bahan",
                    "line_product_id",
                    tracked,
                    {"line_product_id": line.get("product_id", "")},
                )
                + ui.entry(
                    "Kuantitas diminta",
                    "line_quantity",
                    {"line_quantity": line.get("quantity", "")},
                    type_="number",
                    extra='min="0.001" step="0.001"',
                )
                + '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
            )
        fields += (
            '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
        )
    fields += "<p>Versi berubah akan ditolak. " + v.link(path, "Mulai ulang dengan data terbaru") + ".</p>"
    title = {
        "edit": "Ubah draf material",
        "submit": "Ajukan permintaan material",
        "cancel": "Batalkan permintaan material",
    }[action]
    return ui.form(title, item["name"], csrf, path, fields, data, target, title, error)
