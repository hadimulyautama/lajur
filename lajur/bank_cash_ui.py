"""Kirim/Terima uang workspaces; all posting and totals are server-authoritative."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Iterator
from datetime import date
from typing import Any

from . import accounting as ac
from . import bank_cash, configuration, document_snapshots, history, report_catalog
from . import operations_ui as ui
from . import views as v
from .db import transaction

ROOT = "/bank/cash-documents"


def _print_page(title: str, body: str) -> str:
    # v.table emits this trusted wrapper. Add a print-page-only keyboard region
    # without changing global table markup or transforming user-supplied HTML.
    body = body.replace(
        '<div class="table-wrap">',
        '<div class="table-wrap" tabindex="0" role="region" aria-label="'
        + v.h("Tabel rincian " + title)
        + '">',
    )
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(title)
        + '</title><link rel="stylesheet" href="/static/bank-print.css"></head>'
        '<body class="bank-print"><main><p class="screen-only">Gunakan menu Cetak browser untuk cetak atau simpan PDF. Pada layar kecil, fokuskan tabel dengan Tab lalu gunakan tombol panah kiri/kanan atau geser mendatar.</p>'
        + body
        + "</main></body></html>"
    )


def _entered(values: dict[str, Any]) -> dict[str, Any]:
    result = ui._clean(values)
    result["key"] = values.get("key", "")
    columns = values.get("_columns", {})
    names = ("account_id", "description", "amount", "tax_id")
    if columns:
        if not isinstance(columns, dict):
            raise ac.ValidationError("Kolom baris tidak valid.")
        if any(not isinstance(columns.get("line_" + name), list) for name in names):
            raise ac.ValidationError("Kolom baris harus berupa daftar field form.")
        lengths = [len(columns.get("line_" + name, [])) for name in names]
        if not lengths or not 1 <= lengths[0] <= 50 or len(set(lengths)) != 1:
            raise ac.ValidationError("Lengkapi seluruh kolom pada 1–50 baris.")
        result["lines"] = [
            {name: columns["line_" + name][index] for name in names} for index in range(lengths[0])
        ]
    elif "line_account_id" in values:
        result["lines"] = [{name: values.get("line_" + name, "") for name in names}]
    for name in list(result):
        if name.startswith("line_") or name.startswith("tag_"):
            result.pop(name)
    result["tag_ids"] = [
        name[4:] for name, value in values.items() if name.startswith("tag_") and name != "tag_ids" and value
    ]
    return result


def _form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    direction = str(data.get("direction") or "spend")
    if direction not in {"spend", "receive"}:
        raise ac.ValidationError("Jenis transaksi tidak valid.")
    fields = '<div class="form-grid">'
    fields += (
        '<div class="field"><span>Jenis transaksi</span><strong>'
        + ("Kirim uang" if direction == "spend" else "Terima uang")
        + '</strong><input type="hidden" name="direction" value="'
        + direction
        + '"></div>'
    )
    fields += ui.choose("Rekening", "account_id", ui._bank_options(conn), data)
    fields += ui.choose("Kontak", "contact_id", ui.options(conn, "contacts"), data)
    fields += ui.entry("Tanggal transaksi", "date", data, date.today().isoformat(), "date")
    fields += ui.entry("Nomor transaksi (opsional)", "number", data, required=False)
    fields += ui.entry("Keterangan", "description", data)
    fields += (
        '<label class="field"><span>Referensi (opsional)</span><textarea name="reference" maxlength="1000">'
        + v.h(data.get("reference", ""))
        + "</textarea></label>"
    )
    fields += ui.choose(
        "Nominal baris",
        "tax_mode",
        [("exclusive", "Sebelum pajak"), ("inclusive", "Sudah termasuk pajak")],
        data,
        "exclusive",
    )
    fields += '</div><p class="muted">Nomor transaksi kosong diisi otomatis; nomor jurnal disimpan terpisah. Pajak dihitung per baris dan nominal termasuk pajak dipertahankan tepat. Tidak ada instruksi pembayaran dikirim ke bank.</p>'
    tags = configuration.list_records(conn, "tag")
    if tags:
        fields += "<fieldset><legend>Tag (opsional)</legend>"
        chosen = data.get("tag_ids", [])
        for tag in tags:
            selected = " checked" if tag["id"] in chosen else ""
            fields += (
                '<label><input type="checkbox" name="tag_'
                + v.h(tag["id"])
                + '" value="1"'
                + selected
                + ">"
                + v.h(tag["name"])
                + "</label>"
            )
        fields += "</fieldset>"
    protected = ac.subledger_control_accounts(conn)
    accounts = []
    for account in conn.execute(
        "SELECT id,code,name,system_role FROM accounts WHERE active=1 ORDER BY code,id"
    ):
        if (
            account["id"] in protected
            or account["system_role"] == "bank"
            or not configuration.master_is_active(conn, "accounts", account["id"])
        ):
            continue
        if conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (account["id"],)).fetchone():
            continue
        accounts.append((account["id"], account["code"] + " · " + account["name"]))
    taxes = []
    for tax in configuration.list_records(conn, "tax"):
        attributes = tax["attributes"]
        if attributes["scope"] not in ({"purchase", "both"} if direction == "spend" else {"sale", "both"}):
            continue
        mapped = str(
            attributes.get("input_account_id" if direction == "spend" else "output_account_id")
            or attributes.get("account_id")
            or ""
        )
        try:
            configuration.tax_account(conn, mapped, "asset" if direction == "spend" else "liability")
        except ac.ValidationError:
            continue
        taxes.append((tax["id"], tax["name"] + " · " + str(attributes["rate"]) + "%"))
    lines = data.get("lines") or [{}]
    if not isinstance(lines, list):
        lines = [{}]
    fields += '<div class="line-editor" data-line-editor><div data-rows>'
    for line in lines[:50]:
        if not isinstance(line, dict):
            line = {}
        fields += '<div class="line-row">'
        fields += ui.choose(
            "Akun lawan", "line_account_id", accounts, {"line_account_id": line.get("account_id", "")}
        )
        fields += ui.entry(
            "Deskripsi baris",
            "line_description",
            {"line_description": line.get("description", "")},
            required=False,
        )
        fields += ui.entry(
            "Nominal (IDR)",
            "line_amount",
            {"line_amount": line.get("amount", "")},
            type_="number",
            extra='min="0.01" step="0.01"',
        )
        fields += ui.choose(
            "Pajak konfigurasi (opsional)",
            "line_tax_id",
            taxes,
            {"line_tax_id": line.get("tax_id", "")},
            required=False,
        )
        fields += '<button type="button" class="button danger remove-line">Hapus baris</button></div>'
    fields += (
        '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
    )
    return ui.form(
        "Terima uang" if direction == "receive" else "Kirim uang",
        "Transaksi dibukukan pada jurnal lokal setelah validasi dan persetujuan yang berlaku.",
        csrf,
        ROOT + "/new",
        fields,
        data,
        "/bank/" + str(data["account_id"]) if data.get("account_id") else ROOT,
        "Posting transaksi",
        error,
    )


def _list(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    with transaction(conn):
        page = history.collect_page(bank_cash.records(conn, params), params)
    actions = ui.action_link(ui.url(ROOT + "/new", direction="spend"), "Kirim uang", actor) + ui.action_link(
        ui.url(ROOT + "/new", direction="receive"), "Terima uang", actor
    )
    html = v.page_heading(
        "KAS & BANK", "Transaksi uang", "Dokumen dan seluruh baris dipertahankan setelah dibalik.", actions
    )
    html += v.link(ROOT + "/tax-report", "Laporan pajak kas/bank", "button secondary")
    html += history.filters(
        ROOT,
        params,
        ui.choose(
            "Status",
            "status",
            [("all", "Semua"), ("posted", "Terposting"), ("void", "Dibalik")],
            params,
            "all",
        ),
    )
    rows = [
        [
            v.h(row["effective_date"]),
            v.link(ROOT + "/" + row["id"], row["number"]),
            v.h("Kirim uang" if row["direction"] == "spend" else "Terima uang"),
            ac.amount_display(row["subtotal_minor"]),
            ac.amount_display(row["tax_minor"]),
            ac.amount_display(row["total_minor"]),
            v.badge(row["status"]),
        ]
        for row in page.items
    ]
    html += ui.panel(
        "Hasil filter", ["Tanggal", "Nomor", "Jenis", "Sebelum pajak", "Pajak", "Total", "Status"], rows
    )
    html += history.pager(ROOT, params, page) + v.link(
        ui.url(ROOT + "/export.csv", **params), "Ekspor seluruh baris hasil filter", "button secondary"
    )
    html += '<p class="muted">CSV memuat setiap baris akun pada seluruh hasil filter. Jumlahkan line_total_minor; total dokumen yang diulang bukan nilai tambahan. Dokumen input sederhana sebelumnya tetap tersedia pada histori rekening.</p>'
    return ui.UIResult("Transaksi uang", html, "Kas & bank")


def _csv(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    params: dict[str, str],
    records: Iterable[dict[str, Any]],
    columns: list[tuple[str, str]],
) -> Iterator[bytes]:
    def rows() -> Iterator[list[str]]:
        yield [label for _, label in columns]
        for record in records:
            result = []
            for name, _ in columns:
                value = record.get(name)
                # Negative server-computed integer amounts are numeric data,
                # not user formulas. Untrusted textual cells remain escaped.
                if type(value) is int:
                    result.append(str(value))
                    continue
                text = "" if value is None else str(value)
                result.append("'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text)
            yield result

    return history.spool_csv(conn, actor, kind, params, rows())


def _tax_body(result: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    totals = result["totals"]
    html = '<section class="panel editor"><dl>'
    for key, label in [
        ("tax_input_minor", "Pajak masukan kas"),
        ("tax_output_minor", "Pajak keluaran kas"),
        ("net_minor", "Dasar baris berpajak"),
        ("total_minor", "Jumlah baris berpajak"),
    ]:
        html += "<dt>" + label + "</dt><dd>" + ac.amount_display(totals[key]) + "</dd>"
    html += "</dl></section>"
    cells = []
    for row in rows:
        cells.append(
            [
                v.h(row["date"]),
                v.link(row["_url"], row["number"]),
                str(row["line"]),
                v.h("Awal" if row["event"] == "original" else "Pembalik"),
                v.h("Kirim uang" if row["direction"] == "spend" else "Terima uang"),
                v.h(row["contact"]),
                v.h(row["tax_name"] + " · " + str(row["rate"]) + "%"),
                v.h(row["tax_account_code"] + " · " + row["tax_account_name"]),
                ac.amount_display(row["net_minor"]),
                ac.amount_display(row["tax_minor"]),
                ac.amount_display(row["total_minor"]),
            ]
        )
    html += ui.panel(
        "Peristiwa pajak kas",
        [
            "Tanggal",
            "Transaksi",
            "Baris",
            "Peristiwa",
            "Arah kas",
            "Kontak",
            "Pajak",
            "Akun pajak historis",
            "Dasar",
            "Pajak",
            "Jumlah",
        ],
        cells,
    )
    html += "".join('<p class="muted">' + v.h(note) + "</p>" for note in result["notes"])
    return html


def _tax_report(conn: sqlite3.Connection, params: dict[str, str]) -> ui.UIResult:
    with transaction(conn):
        result = report_catalog.cash_tax_report(conn, params, page_only=True)
        page = result["page"]
    path = ROOT + "/tax-report"
    html = v.page_heading(
        "KAS & BANK / LAPORAN",
        "Pajak kas/bank",
        "Pajak pada Kirim/Terima uang, terpisah dari laporan dokumen perdagangan.",
        v.link(ui.url(path + "/print", **params), "Cetak seluruh hasil filter", "button secondary")
        + v.link(
            ui.url(path + "/export.csv", **params), "Ekspor seluruh baris hasil filter", "button secondary"
        ),
    )
    html += history.filters(
        path,
        params,
        ui.choose(
            "Arah kas",
            "direction",
            [("", "Semua"), ("spend", "Kirim uang"), ("receive", "Terima uang")],
            params,
            required=False,
        ),
    )
    html += _tax_body(result, page.items) + history.pager(path, params, page)
    return ui.UIResult("Pajak kas/bank", html, "Kas & bank")


def _body(conn: sqlite3.Connection, record: dict[str, Any]) -> str:
    snapshot = record["snapshot"]
    html = '<section class="panel editor"><dl>'
    for label, value in [
        ("Tanggal", record["effective_date"]),
        ("Jenis", "Kirim uang" if record["direction"] == "spend" else "Terima uang"),
        ("Status", record["status"]),
        ("Rekening", snapshot["bank"]["code"] + " · " + snapshot["bank"]["name"]),
        ("Kontak", snapshot["contact"]["code"] + " · " + snapshot["contact"]["name"]),
        ("Referensi", record["reference"] or "—"),
        ("Tag", "; ".join(t["name"] for t in snapshot["tags"]) or "—"),
        ("Nominal baris", "Termasuk pajak" if snapshot["tax_mode"] == "inclusive" else "Sebelum pajak"),
    ]:
        html += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    html += "</dl></section>"
    rows = []
    for line in record["lines"]:
        detail = line["snapshot"]
        tax = detail.get("tax")
        rows.append(
            [
                str(line["position"] + 1),
                v.h(detail["account_code"] + " · " + detail["account_name"]),
                v.h(line["description"]),
                ac.amount_display(line["net_minor"]),
                v.h(tax["configuration"]["name"] if tax else "Tanpa pajak"),
                ac.amount_display(line["tax_minor"]),
                ac.amount_display(line["total_minor"]),
            ]
        )
    html += ui.panel(
        "Baris transaksi",
        ["No", "Akun lawan", "Deskripsi", "Sebelum pajak", "Pajak", "Nominal pajak", "Total"],
        rows,
    )
    html += (
        '<section class="panel editor"><dl><dt>Subtotal</dt><dd>'
        + ac.amount_display(record["subtotal_minor"])
        + "</dd><dt>Pajak</dt><dd>"
        + ac.amount_display(record["tax_minor"])
        + "</dd><dt>Total transaksi</dt><dd>"
        + ac.amount_display(record["total_minor"])
        + "</dd></dl></section>"
    )
    return html


def _detail(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> ui.UIResult:
    record = bank_cash.get(conn, identity)
    path = ROOT + "/" + identity
    actions = v.link(path + "/print", "Cetak", "button secondary") + v.link(
        ui.url(ROOT + "/export.csv", cash_id=identity), "Ekspor baris", "button secondary"
    )
    if record["status"] == "posted":
        actions += ui.action_link(path + "/reverse", "Posting pembalik", actor)
    html = v.page_heading("KAS & BANK / TRANSAKSI", record["number"], record["description"], actions) + _body(
        conn, record
    )
    html += (
        '<section class="panel editor"><p>Jurnal: '
        + (
            v.link("/documents/" + record["document_id"], record["journal_number"])
            if v.can_read("/documents/" + record["document_id"])
            else v.h(record["journal_number"]) + " · memerlukan izin baca buku utama untuk rincian"
        )
        + ".</p>"
    )
    if record["reversed_by"]:
        html += (
            "<p>Pembalik terposting: "
            + (
                v.link("/documents/" + record["reversed_by"], "Buka jurnal pembalik")
                if v.can_read("/documents/" + record["reversed_by"])
                else "Rincian tersedia sesuai izin buku utama"
            )
            + ". Baris dan identitas transaksi awal dipertahankan.</p>"
        )
    html += v.link("/bank/" + record["account_id"], "Kembali ke rekening") + "</section>"
    return ui.UIResult("Transaksi uang", html, "Kas & bank")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path == ROOT and method == "GET":
        return _list(conn, actor, params)
    if path == ROOT + "/export.csv" and method == "GET":
        return ui.UIResult(
            stream=_csv(
                conn,
                actor,
                "bank_cash_lines",
                params,
                bank_cash.export_records(conn, params),
                bank_cash.EXPORT_COLUMNS,
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-transaksi-uang.csv"')],
        )
    if path == ROOT + "/tax-report" and method == "GET":
        return _tax_report(conn, params)
    if path == ROOT + "/tax-report/export.csv" and method == "GET":
        return ui.UIResult(
            stream=_csv(
                conn,
                actor,
                "bank_cash_tax",
                params,
                bank_cash.tax_records(conn, params),
                bank_cash.TAX_EXPORT_COLUMNS,
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-pajak-kas.csv"')],
        )
    if path == ROOT + "/tax-report/print" and method == "GET":
        with transaction(conn):
            tax_report = report_catalog.cash_tax_report(conn, params)
        html = _print_page(
            "Pajak kas/bank", "<h1>Pajak kas/bank</h1>" + _tax_body(tax_report, tax_report["rows"])
        )
        return ui.UIResult(body=html.encode(), content_type="text/html; charset=utf-8")
    if path == ROOT + "/new":
        if method == "GET":
            data, result = ui._intent(conn, path, params, actor, ROOT + "/{id}")
            return result or _form(conn, csrf, data)
        try:
            entered = _entered(values)
            data = {name: value for name, value in entered.items() if name != "key"}
            identity = bank_cash.create(conn, actor, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            try:
                entered = _entered(values)
            except ac.ValidationError:
                entered = {**ui._clean(values), "key": values.get("key", "")}
            return _form(
                conn,
                csrf,
                entered,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Nomor atau relasi data tidak valid. Periksa form.",
            )
        return ui.UIResult(redirect=ROOT + "/" + identity)
    match = re.fullmatch(ROOT + r"/([^/]+)(?:/(reverse|print))?", path)
    if not match:
        return None
    identity, action = match.groups()
    record = bank_cash.get(conn, identity)
    if action == "print" and method == "GET":
        company = document_snapshots.identity_for(conn, "financial", record["document_id"])["company"]
        html = _print_page(
            record["number"],
            "<h1>"
            + v.h(record["number"])
            + "</h1><p>"
            + v.h(company.get("name", "Perusahaan"))
            + "</p><p>"
            + v.h(record["description"])
            + "</p>"
            + _body(conn, record),
        )
        return ui.UIResult(body=html.encode(), content_type="text/html; charset=utf-8")
    if action == "reverse":
        if method == "GET":
            data, result = ui._intent(conn, path, params, actor, ROOT + "/" + identity)
            if result:
                return result
            fields = ui.entry("Tanggal pembalik", "date", data, date.today().isoformat(), "date") + ui.entry(
                "Alasan", "reason", data
            )
            return ui.form(
                "Posting pembalik " + record["number"],
                "Batalkan rekonsiliasi lebih dahulu. Jurnal lama tetap dipertahankan.",
                csrf,
                path,
                fields,
                data,
                ROOT + "/" + identity,
                "Posting pembalik",
            )
        try:
            bank_cash.reverse(
                conn, actor, {**ui._clean(values), "cash_id": identity}, str(values.get("key", ""))
            )
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            fields = ui.entry("Tanggal pembalik", "date", values, type_="date") + ui.entry(
                "Alasan", "reason", values
            )
            return ui.form(
                "Posting pembalik " + record["number"],
                "Jurnal lama tidak diubah.",
                csrf,
                path,
                fields,
                values,
                ROOT + "/" + identity,
                "Posting pembalik",
                str(error) if isinstance(error, ac.ValidationError) else "Relasi pembalik tidak valid.",
            )
        return ui.UIResult(redirect=ROOT + "/" + identity)
    if not action and method == "GET":
        return _detail(conn, actor, identity)
    return None
