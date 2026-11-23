"""Server-rendered local shipping, claims/pay-later costs and stock quotas."""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration
from . import enhancements as domain
from . import operations_ui as ui
from . import views as v
from .security import require_role
from .ui_permissions import can_write

STATUSES = {
    "pending": "Menunggu persetujuan",
    "approved": "Disetujui / belum dibayar",
    "partial": "Dibayar sebagian",
    "paid": "Lunas",
    "rejected": "Ditolak",
    "void": "Dibatalkan dengan pembalik",
    "not_yet_submitted": "Belum efektif",
}


def _shipping_form(
    conn: sqlite3.Connection, csrf: str, target: str, data: dict[str, Any], error: str = ""
) -> ui.UIResult:
    current = domain.get_shipping(conn, target)
    values = {**current, **data}
    fields = (
        '<div class="form-grid">'
        + ui.choose(
            "Ekspedisi",
            "expedition_id",
            [(x["id"], x["name"]) for x in configuration.list_records(conn, "shipping")],
            values,
            required=False,
        )
        + ui.entry("Tanggal pengiriman", "dispatch_date", values, current["dispatch_date"], "date")
        + ui.entry("Nomor resi / referensi", "tracking_reference", values, required=False)
        + ui.entry("Region pengiriman", "region", values, required=False)
        + ui.entry("Sales terkait", "sales_person", values, required=False)
        + "</div>"
        + f'<input type="hidden" name="revision" value="{v.h(values.get("revision", 0))}">'
    )
    fields += '<p class="muted">Metadata berversi, tidak mengubah nilai journal. Riwayat nama ekspedisi disimpan saat perubahan; tidak ada pesan/resi yang dikirim ke layanan eksternal.</p>'
    return ui.form(
        "Pengiriman " + current["number"],
        "Lengkapi konteks pengiriman lokal.",
        csrf,
        "/shipping/" + target,
        fields,
        values,
        "/trade/" + target,
        "Simpan metadata pengiriman",
        error,
    )


def _claims_page(conn: sqlite3.Connection, actor: sqlite3.Row) -> ui.UIResult:
    actions = (
        ui.action_link("/claims/new", "+ Ajukan klaim", actor)
        + " "
        + ui.action_link("/claims/new?kind=deferred", "+ Biaya bayar nanti", actor)
    )
    html = v.page_heading(
        "BIAYA / KEWAJIBAN",
        "Klaim & biaya terutang",
        "Pengajuan klaim tidak memposting beban sampai disetujui pemilik. Biaya bayar nanti langsung mengakui beban dan utang.",
        actions,
    )
    rows = domain.list_claims(conn)
    html += ui.panel(
        "Dokumen biaya",
        ["Nomor", "Jenis", "Tanggal", "Penerima", "Status", "Nominal", "Sisa"],
        [
            [
                v.link("/claims/" + x["id"], x["number"]),
                v.h("Klaim" if x["kind"] == "claim" else "Biaya terutang"),
                v.h(x["claim_date"]),
                v.h(x["contact"]),
                v.badge(STATUSES[x["status"]], "mint" if x["status"] == "paid" else "amber"),
                ac.amount_display(x["amount_minor"]),
                ac.amount_display(x["open_minor"]),
            ]
            for x in rows
        ],
    )
    return ui.UIResult("Klaim & biaya terutang", html, "Klaim & biaya")


def _claim_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    fields = (
        '<div class="form-grid">'
        + ui.choose(
            "Jenis biaya",
            "kind",
            [("claim", "Klaim — persetujuan pemilik"), ("deferred", "Biaya bayar nanti — langsung diakui")],
            data,
            "claim",
        )
        + ui.choose("Penerima / pegawai", "contact_id", ui.options(conn, "contacts"), data)
        + ui.entry("Tanggal biaya / pengajuan", "date", data, date.today().isoformat(), "date")
        + ui.entry("Jatuh tempo", "due_date", data, date.today().isoformat(), "date")
        + ui.entry("Keterangan", "description", data)
        + "</div>"
    )
    columns = data.get("_columns", {})
    existing = data.get("lines") or []
    rows = []
    count = max(3, len(existing), len(columns.get("line_amount", [])))
    if count > 50:
        count = 50
    for index in range(count):
        defaults = existing[index] if index < len(existing) else {}
        values = {
            name: (
                columns.get("line_" + name, [""] * count)[index]
                if index < len(columns.get("line_" + name, []))
                else defaults.get(name, "")
            )
            for name in ["account_id", "amount", "description"]
        }
        rows.append(
            [
                ui.choose(
                    "Akun beban " + str(index + 1),
                    "line_account_id",
                    v.account_options(conn, "expense"),
                    {"line_account_id": values["account_id"]},
                    required=index == 0,
                ),
                ui.entry(
                    "Nominal " + str(index + 1) + " (IDR)",
                    "line_amount",
                    {"line_amount": values["amount"]},
                    type_="number",
                    required=index == 0,
                    extra='min="0.01" step="0.01"',
                ),
                ui.entry(
                    "Keterangan baris " + str(index + 1),
                    "line_description",
                    {"line_description": values["description"]},
                    required=False,
                ),
            ]
        )
    fields += (
        v.table(["Akun beban", "Nominal IDR", "Keterangan"], rows)
        + '<p class="muted">Baris kosong diabaikan. Pengajuan tersimpan immutable; koreksi memakai penolakan/pembalik dan dokumen baru.</p>'
    )
    return ui.form(
        "Klaim / biaya baru",
        "Pisahkan pengakuan beban dari pembayaran bank.",
        csrf,
        "/claims/new",
        fields,
        data,
        "/claims",
        "Simpan dokumen biaya",
        error,
    )


def _claim_detail(conn: sqlite3.Connection, actor: sqlite3.Row, claim_id: str) -> ui.UIResult:
    claim = domain.claim_position(conn, claim_id)
    html = v.page_heading(
        "BIAYA / DETAIL",
        claim["number"],
        claim["description"],
        v.link("/claims", "← Daftar biaya", "button secondary"),
    )
    html += (
        '<section class="panel editor"><h2>'
        + ac.amount_display(claim["amount_minor"])
        + "</h2>"
        + v.badge(STATUSES[claim["status"]], "mint" if claim["status"] == "paid" else "amber")
        + "<p>"
        + v.h(claim["contact"])
        + " · "
        + v.h(claim["claim_date"])
        + " · Jatuh tempo "
        + v.h(claim["due_date"])
        + "</p><p>Dibayar "
        + ac.amount_display(claim["paid_minor"])
        + " · Utang tersisa "
        + ac.amount_display(claim["open_minor"])
        + '</p><div class="form-actions">'
    )
    if (
        actor["role"] == "owner"
        and claim["status"] == "pending"
        and can_write("/claims/" + claim_id + "/approve")
    ):
        html += v.link("/claims/" + claim_id + "/approve", "Setujui & akui beban", "button primary") + v.link(
            "/claims/" + claim_id + "/reject", "Tolak pengajuan", "button secondary"
        )
    if (
        actor["role"] != "viewer"
        and claim["status"] in {"approved", "partial"}
        and can_write("/claims/" + claim_id + "/pay")
    ):
        html += v.link("/claims/" + claim_id + "/pay", "Bayar dari bank", "button primary")
    if (
        actor["role"] == "owner"
        and claim["approval"]
        and claim["status"] not in {"pending", "rejected", "void"}
        and not claim["paid_minor"]
        and can_write("/claims/" + claim_id + "/reverse")
    ):
        html += v.link("/claims/" + claim_id + "/reverse", "Balikkan pengakuan", "button danger")
    html += "</div></section>"
    if claim["approval"]:
        from .expenses_ui import detail as expense_detail

        html += expense_detail(conn, claim["approval"]["document_id"])
    html += ui.panel(
        "Rincian beban",
        ["Akun", "Deskripsi", "Nominal"],
        [
            [
                v.h(x["code"] + " · " + x["account_name"]),
                v.h(x["description"]),
                ac.amount_display(x["amount_minor"]),
            ]
            for x in claim["lines"]
        ],
    )
    if claim["approval"]:
        html += ui.panel(
            "Pengakuan beban",
            ["Tanggal", "Journal"],
            [
                [
                    v.h(claim["approval"]["effective_date"]),
                    v.link("/documents/" + claim["approval"]["document_id"], "Buka journal pengakuan"),
                ]
            ],
        )
    payment_rows = []
    reversed_sources = {x["source_document_id"] for x in claim["reversals"]}
    for payment in claim["payments"]:
        action = (
            v.link(
                "/claims/" + claim_id + "/reverse?payment_id=" + payment["id"],
                "Balikkan pembayaran",
                "button secondary",
            )
            if actor["role"] != "viewer"
            and payment["document_id"] not in reversed_sources
            and can_write("/claims/" + claim_id + "/reverse", {"payment_id": payment["id"]})
            else v.h("Dibalik")
            if payment["document_id"] in reversed_sources
            else ""
        )
        payment_rows.append(
            [
                v.h(payment["effective_date"]),
                v.link("/documents/" + payment["document_id"], payment["number"]),
                ac.amount_display(payment["amount_minor"]),
                action,
            ]
        )
    html += ui.panel("Pembayaran", ["Tanggal", "Journal", "Nominal", "Tindakan"], payment_rows)
    html += ui.panel(
        "Pembalik",
        ["Tanggal", "Journal", "Alasan"],
        [
            [
                v.h(x["effective_date"]),
                v.link("/documents/" + x["document_id"], x["number"]),
                v.h(x["reason"]),
            ]
            for x in claim["reversals"]
        ],
    )
    if claim["rejection"]:
        html += (
            '<section class="panel editor"><h2>Alasan penolakan</h2><p>'
            + v.h(claim["rejection"]["reason"])
            + "</p></section>"
        )
    events = [
        dict(x)
        for x in conn.execute(
            "SELECT e.*,u.name actor FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE e.entity_type='expense_claim' AND e.entity_id=? ORDER BY e.sequence",
            (claim_id,),
        )
    ]
    html += ui.panel(
        "Riwayat",
        ["Waktu UTC", "Pelaku", "Aksi"],
        [[v.h(x["created_at"]), v.h(x["actor"] or "Sistem"), v.h(x["action"])] for x in events],
    )
    return ui.UIResult(claim["number"], html, "Klaim & biaya")


def _claim_action_form(
    conn: sqlite3.Connection, csrf: str, claim_id: str, action: str, data: dict[str, Any], error: str = ""
) -> ui.UIResult:
    claim = domain.claim_position(conn, claim_id)
    fields = '<div class="form-grid">' + ui.entry(
        "Tanggal efektif",
        "date",
        data,
        max(date.today().isoformat(), domain._last_claim_date(conn, claim_id)),
        "date",
    )
    if action == "pay":
        fields += ui.choose(
            "Rekening bank",
            "bank_account_id",
            [(x["id"], x["code"] + " · " + x["name"]) for x in domain.banking.accounts(conn)],
            data,
            ac.system_account(conn, "bank"),
        ) + ui.entry(
            "Nominal dibayar (IDR)",
            "amount",
            data,
            ui.dec(claim["open_minor"]),
            "number",
            extra='min="0.01" step="0.01"',
        )
    if action in {"reject", "reverse"}:
        fields += ui.entry("Alasan", "reason", data)
    if data.get("payment_id"):
        fields += f'<input type="hidden" name="payment_id" value="{v.h(data["payment_id"])}">'
    fields += (
        '</div><p class="muted">'
        + v.h(
            "Pengakuan memposting debit akun beban dan kredit utang khusus. Pembayaran hanya mengurangi utang; tidak membebankan ulang biaya."
            if action == "approve"
            else "Semua alokasi dan journal asal tetap tersimpan. Periode terkunci serta pasangan rekonsiliasi aktif dilindungi."
        )
        + "</p>"
    )
    labels = {
        "approve": "Setujui & akui beban",
        "pay": "Posting pembayaran",
        "reject": "Tolak pengajuan",
        "reverse": "Posting journal pembalik",
    }
    return ui.form(
        labels[action] + " " + claim["number"],
        "Periksa tanggal dan nominal sebelum menyimpan.",
        csrf,
        "/claims/" + claim_id + "/" + action,
        fields,
        data,
        "/claims/" + claim_id,
        labels[action],
        error,
    )


def _quotas_page(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    end = ac.iso_date(params.get("end") or date.today().isoformat())
    html = v.page_heading(
        "INVENTORI / BATAS TERUKUR",
        "Kuota stok gudang",
        "Minimum/maksimum lokal per produk-gudang; tidak mereservasi atau mengubah jumlah stok.",
        ui.action_link("/quotas/new", "+ Atur kuota", actor),
    )
    html += (
        '<form class="report-filters" method="get">'
        + ui.entry("Posisi per tanggal", "end", {"end": end}, type_="date")
        + '<button class="button primary" type="submit">Tampilkan</button></form>'
    )
    rows = domain.quota_positions(conn, end)
    html += ui.panel(
        "Pemantauan kuota",
        ["Produk", "Gudang", "Minimum", "Maksimum", "Stok", "Status", "Versi", "Tindakan"],
        [
            [
                v.h(x["sku"] + " · " + x["name"]),
                v.h(x["warehouse"]),
                ui.quantity(x["minimum_milli"]),
                ui.quantity(x["maximum_milli"]) if x["maximum_milli"] is not None else "Tanpa maksimum",
                ui.quantity(x["quantity_milli"]),
                v.badge(x["quota_status"], "mint" if x["quota_status"] == "within_quota" else "amber"),
                v.h(str(x["revision"]) + " · " + x["effective_date"]),
                ui.action_link(
                    "/quotas/new?product_id=" + x["product_id"] + "&warehouse_id=" + x["warehouse_id"],
                    "Ubah kuota",
                    actor,
                ),
            ]
            for x in rows
        ],
    )
    return ui.UIResult("Kuota stok gudang", html, "Kuota stok")


def _quota_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    old = conn.execute(
        "SELECT * FROM warehouse_quotas WHERE product_id=? AND warehouse_id=?",
        (data.get("product_id"), data.get("warehouse_id")),
    ).fetchone()
    defaults = {
        "minimum": ui.dec(old["minimum_milli"], 1000) if old else "0",
        "maximum": ui.dec(old["maximum_milli"], 1000) if old and old["maximum_milli"] is not None else "",
        "revision": old["revision"] if old else 0,
        **data,
    }
    product_options = [
        (x["id"], x["sku"] + " · " + x["name"])
        for x in conn.execute(
            "SELECT p.id,p.sku,p.name FROM products p JOIN inventory_items i ON i.product_id=p.id ORDER BY p.name"
        )
    ]
    fields = (
        '<div class="form-grid">'
        + ui.choose(
            "Produk inventori",
            "product_id",
            product_options,
            defaults,
        )
        + ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), defaults)
        + ui.entry("Minimum (satuan dasar)", "minimum", defaults, "0", "number", extra='min="0" step="0.001"')
        + ui.entry(
            "Maksimum (opsional)",
            "maximum",
            defaults,
            type_="number",
            required=False,
            extra='min="0" step="0.001"',
        )
        + ui.entry("Berlaku efektif", "date", defaults, date.today().isoformat(), "date")
        + "</div>"
        + f'<input type="hidden" name="revision" value="{v.h(defaults["revision"])}"><p class="muted">Perubahan membuat versi baru dan tidak mengubah mutasi stok. Untuk mengubah pasangan yang sudah ada, gunakan tautan Ubah kuota pada daftar.</p>'
    )
    return ui.form(
        "Atur kuota produk-gudang",
        "Pilih batas minimum dan maksimum yang benar-benar ingin dipantau.",
        csrf,
        "/quotas/new",
        fields,
        defaults,
        "/quotas",
        "Simpan versi kuota",
        error,
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    """Parent must authenticate, authorize tenant and verify CSRF before dispatch."""
    if not path.startswith(("/shipping/", "/claims", "/quotas")):
        return None
    if method == "POST":
        require_role(user)
    shipping = re.fullmatch(r"/shipping/([^/]+)", path)
    if shipping:
        target = shipping[1]
        if method == "GET":
            data, result = ui._intent(conn, path, params, user, "/trade/" + target)
            return result or _shipping_form(conn, csrf, target, data)
        data = ui._clean(values) | {"trade_document_id": target}
        try:
            domain.set_shipping(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _shipping_form(
                conn,
                csrf,
                target,
                values,
                str(error)
                if isinstance(error, ac.ValidationError)
                else "Relasi metadata pengiriman tidak valid.",
            )
        return ui.UIResult(redirect="/trade/" + target)
    if path == "/claims" and method == "GET":
        return _claims_page(conn, user)
    if path == "/claims/new":
        if method == "GET":
            data, result = ui._intent(conn, path, params, user, "/claims/{id}")
            return result or _claim_form(conn, csrf, data)
        data = ui._clean(values)
        columns = values.get("_columns", {})
        if columns:
            names = ["line_account_id", "line_amount", "line_description"]
            lengths = {len(columns.get(name, [])) for name in names}
            if len(lengths) != 1:
                raise ac.ValidationError("Kolom baris biaya tidak lengkap.")
            data["lines"] = [
                {"account_id": account, "amount": amount, "description": description}
                for account, amount, description in zip(
                    *(columns.get(name, []) for name in names), strict=True
                )
                if account or amount or description
            ]
        try:
            result_id = (
                domain.create_deferred_expense if data.get("kind") == "deferred" else domain.submit_claim
            )(conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _claim_form(
                conn,
                csrf,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "Relasi biaya tidak valid.",
            )
        return ui.UIResult(redirect="/claims/" + result_id)
    action = re.fullmatch(r"/claims/([^/]+)/(approve|pay|reject|reverse)", path)
    if action:
        claim_id, verb = action.groups()
        if verb in {"approve", "reject"}:
            require_role(user, "admin")
        if method == "GET":
            data, result = ui._intent(conn, path, params, user, "/claims/" + claim_id)
            return result or _claim_action_form(conn, csrf, claim_id, verb, data)
        data = ui._clean(values) | {"claim_id": claim_id}
        try:
            {
                "approve": domain.approve_claim,
                "pay": domain.pay_claim,
                "reject": domain.reject_claim,
                "reverse": domain.reverse_claim,
            }[verb](conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _claim_action_form(
                conn,
                csrf,
                claim_id,
                verb,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "Relasi posting biaya tidak valid.",
            )
        return ui.UIResult(redirect="/claims/" + claim_id)
    detail = re.fullmatch(r"/claims/([^/]+)", path)
    if detail and method == "GET":
        return _claim_detail(conn, user, detail[1])
    if path == "/quotas" and method == "GET":
        return _quotas_page(conn, user, params)
    if path == "/quotas/new":
        if method == "GET":
            data, result = ui._intent(conn, path, params, user, "/quotas")
            return result or _quota_form(conn, csrf, data)
        try:
            domain.set_quota(conn, user, ui._clean(values), str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as error:
            return _quota_form(
                conn,
                csrf,
                values,
                str(error) if isinstance(error, ac.ValidationError) else "Relasi kuota tidak valid.",
            )
        return ui.UIResult(redirect="/quotas")
    raise LookupError()
