"""Authenticated full-history exports and live local profit dashboard."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import business_policy, configuration, history, product_search
from . import operations_ui as ui
from . import views as v
from .db import now, transaction
from .periods import performance_trial_balance
from .security import AccessDenied


def profit_snapshot(conn: sqlite3.Connection, params: dict[str, str]) -> dict[str, Any]:
    if any(key in params for key in {"company_id", "tenant_id", "database", "db_path"}):
        raise ac.ValidationError("Perusahaan mengikuti sesi yang diotorisasi.")
    end = ac.iso_date(params.get("end") or date.today().isoformat())
    start = ac.iso_date(params.get("start") or end[:7] + "-01")
    if start > end:
        raise ac.ValidationError("Awal periode harus sebelum akhir periode.")
    with transaction(conn):
        rows = performance_trial_balance(conn, start, end)
        company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()[0]
        revenue = sum(row["credit"] - row["debit"] for row in rows if row["kind"] == "revenue")
        expense = sum(row["debit"] - row["credit"] for row in rows if row["kind"] == "expense")
        revision = conn.execute("SELECT COALESCE(MAX(sequence),0) FROM audit_events").fetchone()[0]
    entries = [
        {
            "code": row["code"],
            "name": row["name"],
            "kind": ac.KINDS[row["kind"]],
            "amount_minor": str(
                row["credit"] - row["debit"] if row["kind"] == "revenue" else row["debit"] - row["credit"]
            ),
            "amount_display": ac.amount_display(
                row["credit"] - row["debit"] if row["kind"] == "revenue" else row["debit"] - row["credit"]
            ),
            "url": "/reports?"
            + urlencode({"report": "ledger", "account": row["id"], "start": start, "end": end}),
        }
        for row in rows
        if row["kind"] in {"revenue", "expense"}
    ]
    totals = {"revenue": revenue, "expense": expense, "profit": revenue - expense}
    return {
        "company": company,
        "context": product_search.company_tag(conn),
        "start": start,
        "end": end,
        "updated_utc": now(),
        "revision": str(revision),
        "totals_minor": {key: str(value) for key, value in totals.items()},
        "formatted": {key: ac.amount_display(value) for key, value in totals.items()},
        "rows": entries,
        "policy": "Jurnal terposting lokal; pembalik disertakan, jurnal penutupan dikecualikan dari kinerja periode. Bukan live connection ke Kledo.",
    }


def _live(conn: sqlite3.Connection, params: dict[str, str]) -> ui.UIResult:
    snapshot = profit_snapshot(conn, params)
    filters = {"start": snapshot["start"], "end": snapshot["end"]}
    content = v.page_heading(
        "LAPORAN / LIVE LOKAL",
        "Laba rugi · dashboard langsung",
        snapshot["company"],
        v.link(
            "/reports?" + urlencode({"report": "profit", **filters}), "Laporan & cetak", "button secondary"
        ),
    )
    content += (
        '<form method="get" class="report-filters" action="/live-profit">'
        + v.input_field("Dari", "start", snapshot["start"], "date")
        + v.input_field("Sampai", "end", snapshot["end"], "date")
        + '<button class="button primary" type="submit">Terapkan periode</button></form>'
    )
    content += (
        '<section data-live-profit data-context="'
        + v.h(snapshot["context"])
        + '" data-endpoint="'
        + v.h("/live-profit/data?" + urlencode({**filters, "context": snapshot["context"]}))
        + '"><div class="form-actions"><button class="button secondary" type="button" data-live-refresh>Perbarui sekarang</button><button class="button secondary" type="button" data-live-pause aria-pressed="false">Jeda otomatis</button><span role="status" aria-live="polite" data-live-status>Diperbarui UTC '
        + v.h(snapshot["updated_utc"])
        + ' · otomatis setiap 30 detik</span></div><div class="metrics">'
    )
    for key, label in [("revenue", "Pendapatan"), ("expense", "Beban"), ("profit", "Laba / rugi bersih")]:
        content += (
            '<article class="metric"><span>'
            + label
            + '</span><strong data-live-total="'
            + key
            + '">'
            + v.h(snapshot["formatted"][key])
            + "</strong><small>Periode terpilih · IDR</small></article>"
        )
    content += '</div><section class="panel"><h2>Rincian akun periode</h2><div class="table-wrap" tabindex="0" role="region" aria-label="Rincian akun periode, dapat digeser horizontal"><table><caption>Jurnal kinerja yang dihitung dari perusahaan aktif</caption><thead><tr><th scope="col">Kode</th><th scope="col">Akun</th><th scope="col">Kelompok</th><th scope="col">Nominal</th></tr></thead><tbody data-live-rows>'
    for row in snapshot["rows"]:
        content += (
            "<tr><td>"
            + v.h(row["code"])
            + "</td><td>"
            + v.link(row["url"], row["name"])
            + "</td><td>"
            + v.h(row["kind"])
            + "</td><td>"
            + v.h(row["amount_display"])
            + "</td></tr>"
        )
    content += (
        "</tbody></table></div></section><p>"
        + v.h(snapshot["policy"])
        + '</p><noscript>JavaScript tidak aktif. Gunakan refresh browser untuk memperbarui; seluruh angka tetap dihitung server.</noscript></section><script src="/static/live-profit.js" defer></script>'
    )
    return ui.UIResult("Laba rugi langsung", content, "Laba rugi langsung")


def _contact_trade_actions(
    conn: sqlite3.Connection, user: sqlite3.Row, contact: sqlite3.Row, selected_side: str | None = None
) -> str:
    if not configuration.master_is_active(conn, "contacts", contact["id"]):
        return '<p class="alert info">Kontak arsip: transaksi baru dinonaktifkan. Histori tetap dapat dibaca.</p>'
    side = {"customer": "sale", "vendor": "purchase"}.get(contact["kind"])
    if not side or selected_side and selected_side != side or user["role"] == "viewer":
        return ""
    base = {"side": side, "contact_id": contact["id"]}

    def allowed(target: str) -> bool:
        return v.can_read(target) and v.can_write(target)

    links = []
    invoice = ui.url("/trade/new", **base, kind="invoice")
    if allowed(invoice):
        if business_policy.settings(conn, side)["values"]["invoice_from_delivery"]:
            deliveries = ui.url("/trade", **base, kind="delivery")
            if v.can_read(deliveries):
                links.append(v.link(deliveries, "Pilih pengiriman untuk tagihan", "button secondary"))
        else:
            links.append(
                v.link(
                    invoice,
                    "Tagihan pelanggan baru" if side == "sale" else "Tagihan vendor baru",
                    "button secondary",
                )
            )
    advance = ui.url("/trade/advance", **base)
    if allowed(advance):
        links.append(
            v.link(
                advance,
                "Terima uang muka pelanggan" if side == "sale" else "Bayar uang muka vendor",
                "button secondary",
            )
        )
    payment = ui.url("/trade/payment", **base)
    empty = ""
    if allowed(payment):
        trade = ui.module("trade")
        has_open = any(
            trade.open_amount(conn, row[0]) > 0
            for row in conn.execute(
                "SELECT id FROM trade_documents WHERE side=? AND contact_id=? AND kind='invoice' AND status='posted' ORDER BY effective_date,id",
                (side, contact["id"]),
            )
        )
        if has_open:
            links.append(
                v.link(
                    payment,
                    "Terima pembayaran tagihan" if side == "sale" else "Bayar tagihan vendor",
                    "button secondary",
                )
            )
        else:
            empty = '<p class="muted">Belum ada tagihan terbuka untuk pembayaran pada kontak ini.</p>'
    if not links and not empty:
        return ""
    return (
        '<section class="panel editor"><h2>Transaksi terkait kontak</h2><p>Form dimulai dengan kontak yang dipilih. Tidak ada transaksi diposting dari halaman histori. Uang muka tidak mengakui pendapatan atau beban baru; alokasinya mengikuti dokumen asal.</p><div class="actions">'
        + "".join(links)
        + "</div>"
        + empty
        + '<p class="muted">Saldo awal, pinjaman dan utang/piutang manual tidak dibuat sebagai tagihan pendapatan baru dari halaman ini.</p></section>'
    )


def _contact_trade_rows(
    conn: sqlite3.Connection, source: Iterator[dict[str, Any]]
) -> Iterator[dict[str, Any]]:
    trade = ui.module("trade")
    for record in source:
        yield {
            **record,
            "open_minor_current": trade.open_amount(conn, record["id"])
            if record["kind"] == "invoice"
            else None,
        }


def _contact_history(
    conn: sqlite3.Connection, user: sqlite3.Row, match: re.Match[str], params: dict[str, str]
) -> ui.UIResult:
    contact = conn.execute("SELECT id,name,kind FROM contacts WHERE id=?", (match[1],)).fetchone()
    if not contact:
        raise LookupError()
    base = "/history/contacts/" + contact["id"]
    if not match[2]:
        content = v.page_heading(
            "KONTAK / HISTORI",
            contact["name"],
            "Pilih sumber histori. Setiap sumber memeriksa izin modul yang bersangkutan.",
        )
        links = [
            v.link(target, label, "button secondary")
            for filters, label in [
                ({"source": "trade", "side": "sale"}, "Dokumen penjualan"),
                ({"source": "trade", "side": "purchase"}, "Dokumen pembelian"),
                ({"source": "ledger"}, "Dokumen buku utama"),
            ]
            if v.can_read(target := base + "/documents?" + urlencode(filters))
        ]
        content += (
            '<section class="panel editor">'
            + "".join(links)
            + (
                ""
                if links
                else "<p>Histori keuangan memerlukan izin modul penjualan, pembelian atau buku utama.</p>"
            )
            + "</section>"
        )
        content += _contact_trade_actions(conn, user, contact)
        content += v.link("/master/contacts/" + contact["id"], "← Profil kontak", "button secondary")
        return ui.UIResult("Histori kontak", content, "Kontak")
    if params.get("source") not in {"trade", "ledger"}:
        raise ac.ValidationError("Pilih sumber histori yang valid.")
    filters = {**params, "contact_id": contact["id"]}
    kind = "contact_trade" if params["source"] == "trade" else "documents"
    if match[3]:
        columns = [
            ("id", "id"),
            ("number", "number"),
            ("effective_date", "date"),
            ("kind", "kind"),
            ("description", "description"),
            ("status", "status"),
            ("total_minor", "total_minor"),
        ]
        records = history.iter_records(conn, kind, filters)
        if kind == "contact_trade":
            columns.append(("open_minor_current", "open_minor_current"))
            records = _contact_trade_rows(conn, records)
        return ui.UIResult(
            stream=history.csv_stream(conn, user, kind, filters, records, columns),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-contact-history.csv"')],
        )
    page = history.page_records(conn, kind, filters)
    prefix = "/trade/" if kind == "contact_trade" else "/documents/"
    content = v.page_heading(
        "KONTAK / HISTORI KEUANGAN",
        contact["name"],
        "Data perusahaan aktif, termasuk seluruh periode yang sesuai filter.",
    )
    hidden = (
        '<input type="hidden" name="source" value="'
        + v.h(params["source"])
        + '"><input type="hidden" name="side" value="'
        + v.h(params.get("side", ""))
        + '">'
    )
    content += history.filters(base + "/documents", params, hidden)
    content += v.link(base, "← Sumber histori kontak", "button secondary")
    content += _contact_trade_actions(
        conn, user, contact, params.get("side") if kind == "contact_trade" else None
    )
    rows = list(_contact_trade_rows(conn, iter(page.items))) if kind == "contact_trade" else page.items
    headings = ["Dokumen", "Tanggal", "Jenis", "Status", "Nominal sumber"]
    if kind == "contact_trade":
        headings += ["Sisa tagihan saat ini", "Pembayaran"]
        content += '<p class="muted">Tanggal memfilter dokumen sumber. Sisa tagihan memakai alokasi aktif saat ini, bukan saldo as-of tanggal filter.</p>'
    content += v.table(
        headings,
        [
            [
                v.link(prefix + item["id"], item["number"]),
                v.h(item["effective_date"]),
                v.h(item["kind"]),
                v.h(item["status"]),
                ac.amount_display(item["total_minor"]),
            ]
            + (
                [
                    ac.amount_display(item["open_minor_current"])
                    if item["open_minor_current"] is not None
                    else "—",
                    ui.action_link(
                        "/trade/" + item["id"] + "/payment",
                        "Terima pembayaran" if item["side"] == "sale" else "Bayar tagihan",
                        user,
                    )
                    if item["kind"] == "invoice"
                    and item["status"] == "posted"
                    and item["open_minor_current"] > 0
                    and configuration.master_is_active(conn, "contacts", contact["id"])
                    and v.can_read("/trade/" + item["id"] + "/payment")
                    else "—",
                ]
                if kind == "contact_trade"
                else []
            )
            for item in rows
        ],
    )
    content += history.pager(base + "/documents", params, page) + v.link(
        base + "/documents/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary"
    )
    return ui.UIResult("Histori keuangan kontak", content, "Kontak")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    del csrf, values
    match = re.fullmatch(
        r"/(documents|audit|accounts|contacts|products|master/racks|master/groups)/export\.csv", path
    )
    contact_history = re.fullmatch(r"/history/contacts/([^/]+)(?:/(documents)(?:/(export\.csv))?)?", path)
    if not match and not contact_history and path not in {"/live-profit", "/live-profit/data"}:
        return None
    if not user or not user["active"] or user["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Sesi dan keanggotaan aktif diperlukan.")
    if method != "GET":
        return ui.UIResult(
            status="405 Method Not Allowed",
            content="<p>Histori dan dashboard hanya dibaca melalui GET.</p>",
            headers=[("Allow", "GET")],
        )
    if contact_history:
        return _contact_history(conn, user, contact_history, params)
    if match:
        kind = match[1].removeprefix("master/")
        columns = (
            [
                ("id", "id"),
                ("number", "number"),
                ("effective_date", "date"),
                ("kind", "kind"),
                ("contact", "contact"),
                ("description", "description"),
                ("status", "status"),
                ("total_minor", "total_minor"),
            ]
            if kind == "documents"
            else [
                ("sequence", "sequence"),
                ("created_at", "recorded_utc"),
                ("actor", "actor"),
                ("action", "action"),
                ("entity_type", "entity_type"),
                ("entity_id", "entity_id"),
                ("payload_json", "payload_json"),
            ]
            if kind == "audit"
            else [
                ("id", "id"),
                ("sku" if kind == "products" else "code", "code"),
                ("name", "name"),
                ("created_at", "created_utc"),
            ]
        )
        records = history.iter_records(conn, kind, params)
        if kind == "accounts":
            columns += [
                ("kind", "type"),
                ("account_active", "active"),
                ("account_status", "status"),
                ("parent_id", "parent_id"),
                ("parent_code", "parent_code"),
                ("parent_name", "parent_name"),
                ("description", "description"),
                ("identity_description", "identity_description"),
                ("system_role", "system_role"),
            ]
        if kind == "contacts":
            from . import contact_export

            columns += contact_export.COLUMNS
            records = contact_export.records(conn, records)
        if kind == "documents" and params.get("kind") == "expense":
            from .expenses import profile

            columns += [
                (key, key)
                for key in [
                    "expense_payment_status",
                    "expense_paid_minor",
                    "net_minor",
                    "tax_minor",
                    "withholding_minor",
                    "payment_mode",
                    "claim_id",
                    "bank_account_id",
                    "expense_snapshot_json",
                    "expense_lines_json",
                    "expense_proofs_json",
                ]
            ]

            def expense_records() -> Iterator[dict[str, Any]]:
                for record in history.iter_records(conn, kind, params):
                    item = profile(conn, record["id"])
                    if item:
                        from .expense_proofs import proofs

                        record.update(
                            {
                                name: item[name]
                                for name in [
                                    "net_minor",
                                    "tax_minor",
                                    "withholding_minor",
                                    "claim_id",
                                    "bank_account_id",
                                ]
                            }
                        )
                        record.update(
                            payment_mode=item["mode"],
                            expense_snapshot_json=json.dumps(
                                item["snapshot"], ensure_ascii=False, sort_keys=True
                            ),
                            expense_lines_json=json.dumps(item["lines"], ensure_ascii=False, sort_keys=True),
                            expense_proofs_json=json.dumps(
                                proofs(conn, record["id"]), ensure_ascii=False, sort_keys=True
                            ),
                        )
                    else:
                        record["payment_mode"] = "legacy_direct_unknown_fields"
                    yield record

            records = expense_records()
        stream = history.csv_stream(conn, user, kind, params, records, columns)
        return ui.UIResult(
            stream=stream,
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-history-' + kind + '.csv"')],
        )
    if path.endswith("/data"):
        if any(key in params for key in {"company_id", "tenant_id", "database", "db_path"}):
            raise ac.ValidationError("Perusahaan mengikuti sesi yang diotorisasi.")
        if params.get("context") != product_search.company_tag(conn):
            raise AccessDenied("Perusahaan aktif telah berubah. Muat ulang halaman.")
        snapshot = profit_snapshot(conn, params)
    else:
        snapshot = None
    if snapshot is not None:
        return ui.UIResult(
            body=json.dumps(snapshot, ensure_ascii=False).encode(),
            content_type="application/json; charset=utf-8",
        )
    return _live(conn, params)
