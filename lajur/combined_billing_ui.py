"""Company-authorized consolidated billing; source invoices retain all postings."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import billing_documents, business_policy, combined_billing, history, trade
from . import operations_ui as ui
from . import views as v
from .security import require_role

WARNING = "Tambahan Lajur • dokumen konsolidasi nonposting. Invoice asal, jurnal, pajak dan pendapatan tidak dibuat ulang. Pembayaran tetap dialokasikan ke invoice asal; perubahan saldo memerlukan muat ulang form."


def _selected(conn: sqlite3.Connection, params: dict[str, str]) -> list[dict[str, Any]]:
    identities = params.get("selected", "").split(",") if params.get("selected") else []
    if len(identities) > 50 or len(set(identities)) != len(identities):
        raise ac.ValidationError("Maksimal 50 pilihan invoice unik.")
    rows = []
    for identity in identities:
        row = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted' AND side=? AND contact_id=?",
            (identity, params.get("side", "sale"), params.get("contact_id", "")),
        ).fetchone()
        if not row or trade.open_amount(conn, identity) <= 0:
            raise ac.ValidationError("Pilihan invoice tidak aktif atau bukan kontak/sisi perusahaan ini.")
        rows.append(dict(row))
    return rows


def _new(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    csrf: str,
    params: dict[str, str],
    data: dict[str, Any],
    error: str = "",
) -> ui.UIResult:
    require_role(actor)
    side = params.get("side", "sale")
    if side not in {"sale", "purchase"}:
        raise ac.ValidationError("Sisi konsolidasi tidak valid.")
    selected = _selected(conn, params)
    selected_ids = [row["id"] for row in selected]
    title = "Buat tagihan gabungan"
    html = v.page_heading("TAMBAHAN LAJUR / KONSOLIDASI", title, WARNING)
    contacts = ui.options(conn, "contacts", "WHERE kind=?", ("customer" if side == "sale" else "vendor",))
    html += (
        '<form class="panel editor" method="get"><input type="hidden" name="intent" value="'
        + v.h(data.get("key", params.get("intent", "")))
        + '"><div class="form-grid">'
        + ui.choose("Sisi", "side", [("sale", "Penjualan"), ("purchase", "Pembelian")], params, "sale")
        + ui.choose("Kontak", "contact_id", contacts, params)
        + '</div><button class="button secondary">Pilih kontak / mulai pilihan baru</button></form>'
    )
    if params.get("contact_id"):
        search = history.filters(
            "/billing-groups/new",
            params,
            '<input type="hidden" name="side" value="'
            + side
            + '"><input type="hidden" name="contact_id" value="'
            + v.h(params["contact_id"])
            + '"><input type="hidden" name="selected" value="'
            + v.h(params.get("selected", ""))
            + '"><input type="hidden" name="intent" value="'
            + v.h(params.get("intent", ""))
            + '">',
        )
        html += search
        page = history.page_records(conn, "combined_candidates", params)
        rows = []
        for invoice in page.items:
            balance = trade.open_amount(conn, invoice["id"])
            chosen = invoice["id"] in selected_ids
            choices = (
                [identity for identity in selected_ids if identity != invoice["id"]]
                if chosen
                else [*selected_ids, invoice["id"]]
            )
            action = (
                v.link(
                    "/billing-groups/new?" + urlencode({**params, "selected": ",".join(choices)}),
                    "Lepaskan pilihan" if chosen else "Pilih invoice",
                )
                if chosen or balance > 0
                else "Tidak ada sisa"
            )
            rows.append(
                [
                    v.link("/trade/" + invoice["id"], invoice["number"]),
                    v.h(invoice["effective_date"]),
                    ac.amount_display(invoice["total_minor"]),
                    ac.amount_display(balance),
                    action,
                ]
            )
        html += ui.panel(
            "1. Pilih invoice asal — pilihan tetap tersedia saat berganti halaman",
            ["Invoice", "Tanggal", "Total asal", "Sisa seluruh dokumen terposting", "Pilihan"],
            rows,
        )
        html += history.pager("/billing-groups/new", params, page)
    fields = (
        "<p>2. "
        + str(len(selected))
        + " invoice dipilih. Tanggal konsolidasi minimal tanggal invoice paling akhir; maksimum 50 invoice per dokumen gabungan.</p>"
    )
    fields += v.table(
        ["Invoice terpilih", "Total asal"],
        [[v.h(row["number"]), ac.amount_display(row["total_minor"])] for row in selected],
    )
    for row in selected:
        fields += '<input type="hidden" name="line_invoice_id" value="' + v.h(row["id"]) + '">'
    fields += (
        '<input type="hidden" name="side" value="'
        + side
        + '"><div class="form-grid">'
        + ui.entry("Tanggal konsolidasi", "date", data, date.today().isoformat(), "date")
        + ui.entry(
            "Jatuh tempo konsolidasi",
            "due_date",
            data,
            (date.today() + timedelta(days=30)).isoformat(),
            "date",
        )
        + ui.entry("Keterangan", "description", data, "Tagihan gabungan")
        + "</div>"
    )
    html += ui.notice(
        error, focus_error=True, focus_kind="combined", error_id="combined-form-error" if error else ""
    )
    semantics = ' aria-label="Konfirmasi konsolidasi" aria-describedby="combined-form-error"' if error else ""
    html += (
        '<form class="panel editor combined-editor" method="post" action="/billing-groups/new"'
        + semantics
        + "><h2>3. Konfirmasi snapshot</h2><p>Konsolidasi tidak memposting jurnal baru.</p>"
        + v.hidden(csrf, str(data.get("key", "")))
        + fields
        + '<div class="form-actions">'
        + v.link("/billing-groups?side=" + side, "Batal", "button secondary")
        + '<button class="button primary" type="submit">Simpan konsolidasi</button></div></form>'
    )
    return ui.UIResult(
        title, html, "Tagihan gabungan", status="422 Unprocessable Entity" if error else "200 OK"
    )


def _detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, params: dict[str, str]
) -> ui.UIResult:
    item = combined_billing.get_group(conn, identity, params.get("as_of"))
    actions = v.link(
        ui.url("/billing-groups/" + identity + "/print", as_of=params.get("as_of")),
        "Cetak konsolidasi",
        "button secondary",
    )
    actions += v.link(
        ui.url("/billing-groups/" + identity + "/export.csv", as_of=params.get("as_of")),
        "CSV konsolidasi",
        "button secondary",
    )
    if item["status"] == "open":
        actions += ui.action_link("/billing-groups/" + identity + "/pay", "Alokasikan pembayaran", actor)
    if not conn.execute("SELECT 1 FROM billing_group_voids WHERE group_id=?", (identity,)).fetchone():
        actions += ui.action_link("/billing-groups/" + identity + "/void", "Batalkan konsolidasi saja", actor)
    html = v.page_heading("KONSOLIDASI / NONPOSTING", item["number"], WARNING, actions)
    html += (
        '<section class="panel editor"><dl><dt>Kontak saat dibuat</dt><dd>'
        + v.h(item["snapshot"]["contact"]["name"])
        + "</dd><dt>Status</dt><dd>"
        + v.h(item["status"])
        + "</dd><dt>Total sisa saat dibuat</dt><dd>"
        + ac.amount_display(item["original_open_minor"])
        + "</dd><dt>Sisa invoice asal</dt><dd>"
        + ac.amount_display(item["open_minor"])
        + "</dd><dt>Saldo kredit invoice asal</dt><dd>"
        + ac.amount_display(item["credit_minor"])
        + "</dd></dl><p>"
        + v.h(
            "Posisi per tanggal " + item["as_of"] + ". Saldo dan status pembayaran mengikuti tanggal ini."
            if params.get("as_of")
            else "Saldo kini mencakup seluruh dokumen yang sudah terposting. Untuk posisi per tanggal gunakan filter as-of."
        )
        + '</p><form method="get">'
        + ui.entry("Posisi per tanggal (opsional)", "as_of", params, type_="date", required=False)
        + '<button class="button secondary">Tampilkan posisi per tanggal</button></form></section>'
    )
    html += ui.panel(
        "Invoice asal — nomor dan jurnal tetap utuh",
        ["Invoice", "Tanggal", "Jatuh tempo asal", "Total asal", "Sisa saat dibuat", "Sisa pada tampilan"],
        [
            [
                v.link("/trade/" + row["invoice_id"], row["snapshot"]["number"]),
                v.h(row["snapshot"]["effective_date"]),
                v.h(row["snapshot"]["due_date"]),
                ac.amount_display(row["original_total_minor"]),
                ac.amount_display(row["original_open_minor"]),
                ac.amount_display(row["balance_minor"]),
            ]
            for row in item["invoices"]
        ],
    )
    html += ui.panel(
        "Pembayaran melalui konsolidasi",
        ["Pembayaran", "Tanggal", "Nominal", "Status pada posisi tampilan"],
        [
            [
                v.link("/trade/" + row["id"], row["number"]),
                v.h(row["effective_date"]),
                ac.amount_display(row["total_minor"]),
                v.h(row["status"]),
            ]
            for row in item["receipts"]
        ],
    )
    return ui.UIResult(item["number"], html, "Tagihan gabungan")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path != "/billing-groups" and not path.startswith("/billing-groups/"):
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    if path == "/billing-groups/export.csv" and method == "GET":
        return billing_documents.export(conn, actor, "billing-groups", params)
    export_match = re.fullmatch(r"/billing-groups/([^/]+)/export\.csv", path)
    if export_match and method == "GET":
        return billing_documents.export(conn, actor, "billing-groups", params, export_match[1])
    if path == "/billing-groups" and method == "GET":
        side = params.get("side", "sale")
        page = history.page_records(conn, "billing_groups", params)
        html = v.page_heading(
            "TAMBAHAN LAJUR",
            "Tagihan gabungan",
            WARNING,
            ui.action_link("/billing-groups/new?side=" + side, "+ Buat konsolidasi", actor),
        )
        html += (
            '<div class="tabs">'
            + v.link("/billing-groups?side=sale", "Penjualan")
            + v.link("/billing-groups?side=purchase", "Pembelian")
            + "</div>"
        )
        html += v.link(
            ui.url("/billing-groups/export.csv", **params),
            "Ekspor semua hasil filter (CSV)",
            "button secondary",
        )
        html += history.filters(path, params, '<input type="hidden" name="side" value="' + v.h(side) + '">')
        html += ui.panel(
            "Konsolidasi perusahaan aktif",
            ["Nomor", "Tanggal", "Jatuh tempo", "Keterangan"],
            [
                [
                    v.link(path + "/" + row["id"], row["number"]),
                    v.h(row["effective_date"]),
                    v.h(row["due_date"]),
                    v.h(row["description"]),
                ]
                for row in page.items
            ],
        ) + history.pager(path, params, page)
        return ui.UIResult("Tagihan gabungan", html, "Tagihan gabungan")
    if path == "/billing-groups/new":
        if method == "GET":
            data, previous = ui._intent(conn, path, params, actor, "/billing-groups/{id}")
            return previous or _new(conn, actor, csrf, params, data)
        require_role(actor)
        columns = values.get("_columns", {})
        data = {key: values.get(key, "") for key in ("side", "date", "due_date", "description")}
        data["invoice_ids"] = columns.get("line_invoice_id", []) if isinstance(columns, dict) else []
        try:
            identity = combined_billing.create_group(conn, actor, data, str(values.get("key", "")))
        except ac.ValidationError as exc:
            chosen = data["invoice_ids"]
            contact = (
                conn.execute("SELECT contact_id FROM trade_documents WHERE id=?", (chosen[0],)).fetchone()
                if chosen
                else None
            )
            return _new(
                conn,
                actor,
                csrf,
                {
                    "side": str(data["side"]),
                    "selected": ",".join(chosen),
                    "contact_id": str(contact[0]) if contact else "",
                },
                values,
                str(exc),
            )
        return ui.UIResult(redirect="/billing-groups/" + identity)
    match = re.fullmatch(r"/billing-groups/([^/]+)(?:/(pay|void|print))?", path)
    if not match:
        raise LookupError()
    identity, action = match.groups()
    if not action and method == "GET":
        return _detail(conn, actor, identity, params)
    if action == "print" and method == "GET":
        item = combined_billing.get_group(conn, identity, params.get("as_of"))
        basis = (
            "Posisi per tanggal " + item["as_of"]
            if params.get("as_of")
            else "Seluruh dokumen terposting termasuk tanggal masa depan"
        )
        body = (
            '<!doctype html><html lang="id"><meta charset="utf-8"><title>'
            + v.h(item["number"])
            + '</title><link rel="stylesheet" href="/static/billing-print.css"><body class="billing-print"><main><span class="eyebrow">KONSOLIDASI NONPOSTING — BUKAN INVOICE BARU</span><h1>'
            + v.h(item["number"])
            + "</h1><p>"
            + v.h(item["snapshot"]["company"]["name"])
            + " · "
            + v.h(item["snapshot"]["contact"]["name"])
            + "</p><p>Status "
            + v.h(item["status"])
            + " · "
            + v.h(WARNING)
            + "</p><p>"
            + v.h(basis)
            + "</p>"
            + "<p>Tanggal "
            + v.h(item["effective_date"])
            + " · Jatuh tempo konsolidasi "
            + v.h(item["due_date"])
            + "</p><p>"
            + v.h(item["description"])
            + "</p>"
            + v.table(
                [
                    "Invoice asal",
                    "Tanggal",
                    "Jatuh tempo asal",
                    "Total asal",
                    "Sisa saat konsolidasi",
                    "Saldo pada posisi tampilan",
                ],
                [
                    [
                        v.h(row["snapshot"]["number"]),
                        v.h(row["snapshot"]["effective_date"]),
                        v.h(row["snapshot"]["due_date"]),
                        ac.amount_display(row["original_total_minor"]),
                        ac.amount_display(row["original_open_minor"]),
                        ac.amount_display(row["balance_minor"]),
                    ]
                    for row in item["invoices"]
                ],
            )
            + "<p>Total sisa invoice asal: "
            + ac.amount_display(item["open_minor"])
            + " · Kredit invoice asal: "
            + ac.amount_display(item["credit_minor"])
            + "</p><p>Informasi ini tidak mengganti invoice pajak atau jurnal sumber. Saldo pembayaran dapat berubah; setiap pembayaran tetap memakai nomor invoice asal.</p>"
            + "</main></body></html>"
        )
        return ui.UIResult(body=body.encode(), content_type="text/html; charset=utf-8")
    if action not in {"pay", "void"}:
        raise LookupError()
    require_role(actor)
    item = combined_billing.get_group(conn, identity)
    data, error = dict(values), ""
    if method == "GET":
        data, previous = ui._intent(conn, path, params, actor, "/billing-groups/" + identity)
        if previous:
            return previous
    elif method == "POST":
        try:
            if action == "pay":
                allocations = [
                    {
                        "invoice_id": row["invoice_id"],
                        "amount": str(values.get("alloc_" + row["invoice_id"], "0")),
                    }
                    for row in item["invoices"]
                    if ac.money(values.get("alloc_" + row["invoice_id"], "0"), positive=False)
                ]
                combined_billing.pay_group(
                    conn,
                    actor,
                    identity,
                    {
                        "date": values.get("date"),
                        "description": values.get("description"),
                        "allocations": allocations,
                        "expected_balance_hash": values.get("expected_balance_hash"),
                        **(
                            {"bank_account_id": values["bank_account_id"]}
                            if "bank_account_id" in values
                            else {}
                        ),
                    },
                    str(values.get("key", "")),
                )
            else:
                combined_billing.void_group(
                    conn,
                    actor,
                    identity,
                    {"date": values.get("date"), "reason": values.get("reason")},
                    str(values.get("key", "")),
                )
            return ui.UIResult(redirect="/billing-groups/" + identity)
        except ac.ValidationError as exc:
            error = str(exc)
    fields = (
        "<p>"
        + v.h(WARNING)
        + '</p><div class="form-grid">'
        + ui.entry("Tanggal", "date", data, max(date.today().isoformat(), item["effective_date"]), "date")
    )
    if action == "void":
        fields += ui.entry("Alasan pembatalan konsolidasi", "reason", data)
    else:
        fields += ui.entry("Keterangan pembayaran", "description", data, "Pembayaran " + item["number"])
        fields += ui.choose(
            "Rekening kas / bank",
            "bank_account_id",
            ui._bank_options(conn),
            data,
            ac.system_account(conn, "bank"),
        )
        fields += (
            '<input type="hidden" name="expected_balance_hash" value="'
            + v.h(values.get("expected_balance_hash", item["balance_hash"]))
            + '">'
        )
        for row in item["invoices"]:
            fields += ui.entry(
                row["snapshot"]["number"] + " · sisa " + ac.amount_display(row["open_minor"]),
                "alloc_" + row["invoice_id"],
                data,
                ui.dec(row["open_minor"]),
                "number",
                extra='min="0" step="0.01"',
            )
    return ui.form(
        "Alokasikan pembayaran" if action == "pay" else "Batalkan konsolidasi saja",
        item["number"],
        csrf,
        path,
        fields + "</div>",
        data,
        "/billing-groups/" + identity,
        "Catat pembayaran ke invoice asal" if action == "pay" else "Batalkan tanpa mengubah invoice asal",
        error,
    )
