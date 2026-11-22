"""Multi-product adjustment creation, linked detail, correction and full-history output."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from datetime import date
from typing import Any

from . import accounting as ac
from . import adjustment_batches as domain
from . import adjustment_uploads, configuration, history, inventory_metadata_ui
from . import operations_ui as ui
from . import views as v
from .db import transaction
from .security import require_role

ROOT = "/inventory/adjustment-batches"
NOTICE = "Kelompok ini diposting atomik dengan mutasi dan jurnal anak terhubung. Kuantitas memakai satuan yang dipilih; nilai masuk adalah total baris, nilai keluar dihitung Averaging server. Bukti opsional dapat diunggah saat membuat atau mengoreksi kelompok; persetujuan tetap berlaku. Bukti sumber tidak dipindahkan atau dihapus saat koreksi."


def proof_fields(
    conn: sqlite3.Connection, actor: sqlite3.Row | None, data: dict[str, Any], subject: str = "Kelompok"
) -> str:
    if not ui.can_write("/files/upload"):
        return (
            '<p role="note">Peran Anda belum memiliki izin menulis lampiran. '
            + v.h(subject)
            + " dapat diajukan tanpa bukti; izin inventori saja tidak mengizinkan unggahan.</p>"
        )
    html = '<fieldset class="adjustment-proof"><legend>Bukti lampiran (opsional)</legend><label>PDF pasif, TXT/CSV UTF-8, PNG/JPEG/WebP; maksimal 10 MiB<input type="file" name="proof" accept=".pdf,.txt,.csv,.png,.jpg,.jpeg,.webp"></label><p>Berkas ditampung secara privat sebelum review. Tanpa posting tidak ada mutasi/jurnal; file baru mengganti pilihan bukti pada form ini.</p>'
    if data.get("upload_id") and actor is not None:
        proof = adjustment_uploads.owned(conn, actor, str(data["upload_id"]), str(data.get("key", "")))
        html += (
            '<input type="hidden" name="upload_id" value="'
            + v.h(proof["id"])
            + '"><p>Bukti tertampung: '
            + v.link(ROOT + "/uploads/" + proof["id"] + "/download", proof["filename"])
            + " · SHA256 "
            + v.h(proof["content_sha256"])
            + "</p>"
        )
    return html + "</fieldset>"


def _lines(conn: sqlite3.Connection, data: dict[str, Any]) -> str:
    products = [
        dict(x)
        for x in conn.execute(
            "SELECT id,sku,name,unit FROM products WHERE id IN(SELECT product_id FROM inventory_items) ORDER BY name,id"
        )
        if configuration.master_is_active(conn, "products", x["id"])
    ]
    from .product_lookup import codes

    scan_codes = codes(conn, {p["id"] for p in products})
    units = [
        dict(x)
        for x in conn.execute(
            "SELECT product_id,unit_name FROM inventory_unit_conversions ORDER BY unit_name,id"
        )
    ]
    html = '<div class="line-editor" data-line-editor data-adjustment-lines><div data-rows>'
    for line in data.get("lines") or [{}]:
        selected = str(line.get("product_id", ""))
        html += '<div class="line-row adjustment-row"><div><label>Produk<select name="line_product_id" required><option value="">Pilih produk…</option>'
        for p in products:
            html += (
                '<option value="'
                + v.h(p["id"])
                + '" data-sku="'
                + v.h(p["sku"])
                + '" data-scan-codes="'
                + v.h(json.dumps(scan_codes.get(p["id"], []), ensure_ascii=False))
                + '"'
                + (" selected" if p["id"] == selected else "")
                + ">"
                + v.h(p["sku"] + " · " + p["name"] + " (" + p["unit"] + ")")
                + "</option>"
            )
        html += '</select></label><label>Kode barcode / SKU<input type="text" data-adjustment-sku autocomplete="off" maxlength="2000"></label><button class="button secondary" type="button" data-find-adjustment-sku disabled>Temukan kode</button><span role="status" aria-live="polite" data-sku-status></span></div>'
        html += ui.choose(
            "Arah",
            "line_direction",
            [("in", "Masuk"), ("out", "Keluar")],
            {"line_direction": line.get("direction", "in")},
        )
        html += '<label>Satuan<select name="line_unit_name"><option value="">Satuan dasar produk</option>'
        entered_unit = str(line.get("unit_name") or "")
        if entered_unit and not any(
            unit["product_id"] == selected and unit["unit_name"].casefold() == entered_unit.casefold()
            for unit in units
        ):
            fields_unit = next((p["unit"] for p in products if p["id"] == selected), "")
            label = (
                entered_unit
                if entered_unit.casefold() == fields_unit.casefold()
                else entered_unit + " (periksa satuan)"
            )
            html += (
                '<option selected data-product="'
                + v.h(selected)
                + '" value="'
                + v.h(entered_unit)
                + '">'
                + v.h(label)
                + "</option>"
            )
        for unit in units:
            html += (
                '<option data-product="'
                + v.h(unit["product_id"])
                + '" value="'
                + v.h(unit["unit_name"])
                + '"'
                + (
                    " selected"
                    if str(line.get("unit_name") or "").casefold() == unit["unit_name"].casefold()
                    and selected == unit["product_id"]
                    else ""
                )
                + ">"
                + v.h(unit["unit_name"])
                + "</option>"
            )
        html += "</select></label>"
        html += ui.entry(
            "Kuantitas",
            "line_quantity",
            {"line_quantity": line.get("quantity", "1")},
            type_="number",
            extra='min="0.001" step="0.001"',
        )
        html += ui.entry(
            "Nilai total masuk (IDR)",
            "line_value",
            {"line_value": line.get("value", "")},
            type_="number",
            required=False,
            extra='min="0.01" step="0.01"',
        )
        html += '<button type="button" class="remove-line" aria-label="Hapus baris produk">×</button></div>'
    return (
        html
        + '</div><button type="button" class="button secondary" data-add-line>+ Tambah produk</button><p>Produk unik per kelompok; maksimal 50 baris. SKU yang tidak ditemukan/ambigu tidak memilih atau menyimpan otomatis. Tanpa JavaScript gunakan pemilihan produk manual dan pilih jumlah baris sebelum mengisi.</p></div>'
    )


def _form(
    conn: sqlite3.Connection,
    csrf: str,
    data: dict[str, Any],
    params: dict[str, str],
    identity: str | None = None,
    void: bool = False,
    error: str = "",
    actor: sqlite3.Row | None = None,
) -> ui.UIResult:
    options = domain.options(conn, identity) if identity else {}
    if options and not options["can_correct"]:
        if error:
            return ui.UIResult(
                "Kelompok telah dikoreksi",
                v.page_heading("INVENTORI", "Kelompok telah dikoreksi", error)
                + v.link(ROOT + "/" + str(identity), "Buka histori yang tersimpan"),
                "Inventori",
                status="422 Unprocessable Entity",
            )
        return ui.UIResult(redirect=ROOT + "/" + str(identity))
    current = options["item"] if options else None
    defaults = {"date": date.today().isoformat(), **data}
    if current:
        if not data.get("date"):
            defaults["date"] = max(date.today().isoformat(), current["effective_date"])
        old = current["metadata"]
        oldlines = [
            {
                "product_id": x["movement"]["product_id"],
                "quantity": x["input_quantity"],
                "unit_name": x["input_unit"],
                "direction": x["movement"]["direction"],
                "value": domain.decimal(x["movement"]["value_minor"])
                if x["movement"]["direction"] == "in"
                else "",
            }
            for x in current["lines"]
        ]
        defaults = {
            "warehouse_id": current["warehouse_id"],
            "description": current["description"],
            "reference": old["reference"],
            "tag_ids": [x["tag_id"] for x in old["tags"]],
            "responsible_user_id": old["responsible_user_id"],
            "performed_by_user_id": old["performed_by_user_id"],
            "lines": oldlines,
            "mode": "replace" if options["can_replace_void"] else "compensate",
            **defaults,
        }
    try:
        count = int(params.get("rows", len(defaults.get("lines") or [{}])))
        if not 1 <= count <= 50:
            raise ValueError()
    except (ValueError, TypeError):
        raise ac.ValidationError("Jumlah baris harus 1–50.") from None
    if not defaults.get("lines"):
        defaults["lines"] = [{} for _ in range(count)]
    action = ROOT + "/" + identity + ("/void" if void else "/correct") if identity else ROOT + "/new"
    fields = '<div class="form-grid">' + ui.entry("Tanggal", "date", defaults, type_="date")
    if not current:
        fields += ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), defaults)
    else:
        fields += "<p>Gudang sumber: " + v.h(current["metadata"]["warehouse_name"]) + "</p>"
        fields += ui.entry("Alasan koreksi (wajib)", "reason", defaults)
        fields += (
            '<input type="hidden" name="expected_state_hash" value="'
            + v.h(data.get("expected_state_hash", options["state_hash"]))
            + '">'
        )
        if void:
            fields += '<input type="hidden" name="mode" value="void">'
        else:
            fields += ui.choose(
                "Kebijakan koreksi",
                "mode",
                (
                    [("replace", "Pembalik seluruh sumber + kelompok pengganti")]
                    if options["can_replace_void"]
                    else []
                )
                + [("compensate", "Delta baru periode terbuka; sejarah tetap")],
                defaults,
            )
        if options["reasons"]:
            fields += "<p>" + v.h(" ".join(options["reasons"])) + "</p>"
    if not void:
        fields += ui.entry("Keterangan", "description", defaults)
        protected = ac.subledger_control_accounts(conn)
        fields += ui.choose(
            "Akun selisih (kosong: pemetaan perusahaan)",
            "offset_account_id",
            [(i, n) for i, n in v.account_options(conn) if i not in protected],
            defaults,
            required=False,
        )
        fields += (
            "</div>"
            + _lines(conn, defaults)
            + inventory_metadata_ui.fields(conn, defaults, show_file_hint=False)
        )
    else:
        fields += (
            "</div><p>Semua sumber dibalik tepat satu kali; jurnal dan metadata asal tetap tersimpan.</p>"
        )
    if not void:
        fields += proof_fields(conn, actor, defaults)
    page = ui.form(
        "Batalkan kelompok penyesuaian"
        if void
        else "Koreksi kelompok"
        if current
        else "Penyesuaian beberapa produk",
        NOTICE,
        csrf,
        action,
        fields,
        defaults,
        ROOT + "/" + identity if identity else ROOT,
        "Posting pembalik seluruh kelompok"
        if void
        else "Simpan koreksi atomik"
        if current
        else "Posting seluruh kelompok",
        error,
        multipart=not void,
    )
    if not current:
        page.content = (
            '<form class="report-filters" method="get" action="'
            + action
            + '"><input type="hidden" name="intent" value="'
            + v.h(defaults.get("key", ""))
            + '">'
            + ui.entry(
                "Jumlah baris sebelum mengisi",
                "rows",
                {"rows": count},
                type_="number",
                extra='min="1" max="50" step="1"',
            )
            + '<button class="button secondary">Siapkan baris</button></form>'
            + page.content
        )
    return page


def _payload(values: dict[str, Any], *, correcting: bool = False) -> dict[str, Any]:
    data = inventory_metadata_ui.from_form(
        {k: val for k, val in ui._clean(values).items() if k != "_upload_error"}
    )
    if data.get("mode") == "void":
        if data.get("upload_id"):
            raise ac.ValidationError(
                "Void mempertahankan bukti sumber; unggahan baru memerlukan kelompok pengganti atau delta."
            )
        return {k: v for k, v in data.items() if k in {"mode", "date", "reason", "expected_state_hash"}}
    columns = values.get("_columns", {})
    if not isinstance(columns, dict):
        raise ac.ValidationError("Kolom baris penyesuaian tidak valid.")
    names = ["line_product_id", "line_direction", "line_unit_name", "line_quantity", "line_value"]
    arrays = [columns.get(name, []) for name in names]
    if any(not isinstance(x, list) for x in arrays) or not arrays[0] or len({len(x) for x in arrays}) != 1:
        raise ac.ValidationError("Kolom produk,arah,satuan,kuantitas dan nilai harus seimbang.")
    data = {k: v for k, v in data.items() if not k.startswith("line_")}
    data["lines"] = [
        dict(zip(["product_id", "direction", "unit_name", "quantity", "value"], row, strict=True))
        for row in zip(*arrays, strict=True)
    ]
    return data


def _detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, item: dict[str, Any], *, printing: bool = False
) -> ui.UIResult:
    identity = item["id"]
    root = ROOT + "/" + identity
    options = domain.options(conn, identity)
    actions = v.link(root + "/print", "Cetak kelompok", "button secondary")
    if options["can_correct"]:
        actions += ui.action_link(root + "/correct", "Koreksi seluruh kelompok", actor)
        if options["can_replace_void"]:
            actions += ui.action_link(root + "/void", "Batalkan seluruh kelompok", actor)
    html = v.page_heading("INVENTORI / KELOMPOK", item["number"], NOTICE, actions if not printing else "")
    html += (
        '<section class="panel editor"><h2>'
        + v.h(item["company"]["name"])
        + "</h2><p>"
        + v.h(item["description"])
        + "</p><dl>"
    )
    for label, value in [
        ("Tanggal", item["effective_date"]),
        ("Gudang saat posting", item["metadata"]["warehouse_name"]),
        ("Status seluruh peristiwa tercatat", item["status"]),
        ("Nilai masuk", ac.amount_display(item["value_in_minor"])),
        ("Nilai keluar", ac.amount_display(item["value_out_minor"])),
    ]:
        html += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    html += "</dl></section>" + inventory_metadata_ui.detail(item["metadata"])
    rows = []
    for line in item["lines"]:
        op = line["operation"]
        movement = line["movement"]
        links = v.link("/inventory/operations/" + op["id"], "Mutasi & lampiran")
        if op["journal_document_id"]:
            links += " · " + v.link("/documents/" + op["journal_document_id"], "Jurnal")
        rows.append(
            [
                v.h(line["product"]["sku"] + " · " + line["product"]["name"]),
                v.h(line["input_quantity"] + " " + line["input_unit"]),
                ui.quantity(movement["quantity_milli"]),
                v.h(movement["direction"]),
                ac.amount_display(movement["value_minor"]),
                links,
            ]
        )
    html += ui.panel(
        "Semua baris terhubung",
        ["Produk snapshot", "Input satuan", "Kuantitas dasar", "Arah", "Nilai IDR", "Relasi"],
        rows,
    )
    proofs = adjustment_uploads.proofs(conn, identity)
    if proofs:
        html += ui.panel(
            "Bukti saat posting",
            ["Berkas", "Ukuran byte", "SHA256"],
            [
                [
                    v.h(proof["filename"])
                    if printing
                    else v.link(ROOT + "/uploads/" + proof["id"] + "/download", proof["filename"]),
                    str(proof["byte_length"]),
                    v.h(proof["content_sha256"]),
                ]
                for proof in proofs
            ],
        )
    parent_count = conn.execute(
        "SELECT id,number FROM inventory_stocktakes WHERE batch_id=?", (identity,)
    ).fetchone()
    if parent_count:
        html += (
            '<p class="alert info">Selisih berasal dari '
            + v.link("/inventory/counts/" + parent_count["id"], parent_count["number"])
            + ". Koreksi melalui perhitungan baru; sumber ini tetap utuh.</p>"
        )
    if item["correction"]:
        event = item["correction"]
        html += (
            '<section class="panel editor"><h2>Koreksi immutable</h2><p>'
            + v.h(event["mode"] + " · " + event["effective_date"] + " · " + event["reason"])
            + "</p>"
        )
        if event["replacement_batch_id"]:
            html += v.link(ROOT + "/" + event["replacement_batch_id"], "Buka kelompok pengganti / delta")
        html += "</section>"
    if printing:
        body = (
            '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
            + v.h(item["number"])
            + '</title><link rel="stylesheet" href="/static/billing-print.css"></head><body class="billing-print"><p class="screen-only">'
            + v.link(root, "Kembali ke kelompok")
            + " · Gunakan menu cetak browser.</p>"
            + html
            + "</body></html>"
        )
        return ui.UIResult(body=body.encode(), content_type="text/html; charset=utf-8")
    return ui.UIResult(item["number"], html, "Inventori")


def _records(conn: sqlite3.Connection, params: dict[str, str]) -> Iterator[dict[str, Any]]:
    where, values = history._criteria(
        params, "number||' '||description||' '||metadata_json", "effective_date"
    )
    query = (
        "SELECT id FROM inventory_adjustment_batches WHERE "  # noqa: S608
        + where
        + " ORDER BY effective_date DESC,created_at DESC,id DESC"
    )
    for row in conn.execute(query, values):
        yield domain.get(conn, row[0])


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
    from .business_policy import _no_tenant

    _no_tenant(params)
    _no_tenant(values)
    upload = re.fullmatch(ROOT + r"/uploads/([^/]+)/download", path)
    if upload and method == "GET":
        meta, content = adjustment_uploads.download(conn, actor, upload[1])
        return ui.UIResult(
            body=content,
            content_type=meta["content_type"],
            headers=[
                ("Content-Disposition", meta["content_disposition"]),
                ("Cache-Control", "private, no-store"),
            ],
        )
    if path in {ROOT, ROOT + "/export.csv"} and method == "GET":
        if path.endswith(".csv"):

            def rows() -> Iterator[dict[str, Any]]:
                for item in _records(conn, params):
                    for line in item["lines"]:
                        yield {
                            "number": item["number"],
                            "date": item["effective_date"],
                            "status": item["status"],
                            "reference": item["metadata"]["reference"],
                            "sku": line["product"]["sku"],
                            "product": line["product"]["name"],
                            "quantity": line["input_quantity"],
                            "unit": line["input_unit"],
                            "base": line["movement"]["quantity_milli"],
                            "direction": line["movement"]["direction"],
                            "value": line["movement"]["value_minor"],
                            "operation": line["operation_id"],
                            "journal": line["operation"]["journal_document_id"],
                        }

            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "adjustment_batches",
                    params,
                    rows(),
                    [
                        (k, n)
                        for k, n in [
                            ("number", "Nomor kelompok"),
                            ("date", "Tanggal"),
                            ("status", "Status seluruh peristiwa"),
                            ("reference", "Referensi snapshot"),
                            ("sku", "SKU"),
                            ("product", "Produk"),
                            ("quantity", "Input kuantitas"),
                            ("unit", "Input satuan"),
                            ("base", "Kuantitas milli dasar"),
                            ("direction", "Arah"),
                            ("value", "Nilai minor IDR"),
                            ("operation", "ID mutasi"),
                            ("journal", "ID jurnal"),
                        ]
                    ],
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="kelompok-penyesuaian.csv"')],
            )
        with transaction(conn):
            page = history.collect_page(_records(conn, params), params)
        html = v.page_heading(
            "INVENTORI",
            "Kelompok penyesuaian",
            NOTICE,
            ui.action_link(ROOT + "/new", "+ Beberapa produk", actor),
        )
        html += history.filters(ROOT, params) + v.link(
            ui.url(ROOT + "/export.csv", **params), "Ekspor seluruh hasil CSV", "button secondary"
        )
        html += ui.panel(
            "Kelompok tersimpan",
            ["Nomor", "Tanggal", "Keterangan / referensi", "Baris", "Status"],
            [
                [
                    v.link(ROOT + "/" + x["id"], x["number"]),
                    v.h(x["effective_date"]),
                    v.h(x["description"] + " / " + x["metadata"]["reference"]),
                    str(len(x["lines"])),
                    v.h(x["status"]),
                ]
                for x in page.items
            ],
        )
        return ui.UIResult("Kelompok penyesuaian", html + history.pager(ROOT, params, page), "Inventori")
    match = re.fullmatch(ROOT + r"/([^/]+)(?:/(correct|void|print))?", path)
    creating = path == ROOT + "/new"
    if creating or match and match[2] in {"correct", "void"}:
        identity = match[1] if match and not creating else None
        void = bool(identity and match and match[2] == "void")
        if method == "GET":
            data, replay = ui._intent(
                conn, path, params, actor, ROOT + "/{id}" if creating else ROOT + "/" + str(identity)
            )
            return replay or _form(conn, csrf, data, params, identity, void, actor=actor)
        if method != "POST":
            return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
        require_role(actor)
        entered = dict(values)
        try:
            data = _payload(values, correcting=bool(identity))
            entered.update(data)
            if values.get("_upload_error"):
                raise ac.ValidationError(str(values["_upload_error"]))
            if void:
                data["mode"] = "void"
            if creating:
                target = domain.create(conn, actor, data, str(values.get("key", "")))
            else:
                domain.correct(conn, actor, str(identity), data, str(values.get("key", "")))
                target = str(identity)
            return ui.UIResult(redirect=ROOT + "/" + str(target))
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            return _form(
                conn,
                csrf,
                entered,
                params,
                identity,
                void,
                str(exc) if isinstance(exc, ac.ValidationError) else "Relasi kelompok/nomor tidak valid.",
                actor=actor,
            )
    if match and method == "GET":
        with transaction(conn):
            return _detail(conn, actor, domain.get(conn, match[1]), printing=match[2] == "print")
    raise LookupError()
