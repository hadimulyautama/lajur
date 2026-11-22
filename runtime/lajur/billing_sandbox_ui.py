"""Local-only fake billing previews; no real invoice, subscription or tax document."""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import billing_sandbox as domain
from . import operations_ui as ui
from . import views as v
from .security import require_role

STATUSES = {
    "simulation_not_effective": "Simulasi belum efektif",
    "simulation_void": "Simulasi dibatalkan",
    "simulation_zero_not_chargeable": "Pratinjau nol — tidak ditagih",
    "simulation_unpaid": "Simulasi belum dibayar",
    "simulation_partial": "Simulasi dibayar sebagian",
    "simulation_paid": "Simulasi lunas — bukan bukti bayar",
}


def _warning() -> str:
    return (
        '<div class="alert" role="note"><strong>'
        + v.h(domain.LABEL)
        + "</strong><p>"
        + v.h(domain.POLICY)
        + "</p><p>Langganan/charge eksternal OFF. Tidak mengubah fitur, role, limit atau hak akses; tidak memposting journal. Semua angka dan pembayaran adalah data uji lokal.</p></div>"
    )


def _admin_link(actor: sqlite3.Row, path: str, label: str) -> str:
    return ui.action_link(path, label, actor) if actor["role"] == "owner" else ""


def _index(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    settings = domain.config(conn, actor)
    html = (
        v.page_heading(
            "SANDBOX BILLING",
            "Pratinjau biaya lokal",
            "Bukan billing Kledo atau langganan SaaS nyata.",
            _admin_link(actor, "/billing-sandbox/config", "Konfigurasi simulasi")
            + " "
            + _admin_link(actor, "/billing-sandbox/new", "+ Pratinjau bulanan"),
        )
        + _warning()
    )
    html += ui.panel(
        "Konfigurasi lokal saat ini",
        ["Label simulasi", "Nominal per bulan", "Pratinjau", "Langganan/charge nyata", "Versi"],
        [
            [
                v.h(settings["plan_label"]),
                ac.amount_display(settings["monthly_minor"]),
                "Aktif lokal" if settings["preview_enabled"] else "OFF",
                "OFF / tidak dikonfigurasi",
                str(settings["revision"]),
            ]
        ],
    )
    end = params.get("as_of") or date.today().isoformat()
    html += (
        '<form class="panel filter-bar" method="get" action="/billing-sandbox">'
        + ui.entry("Status simulasi sampai tanggal", "as_of", {"as_of": end}, type_="date")
        + '<button class="button secondary">Terapkan</button></form>'
    )
    html += ui.panel(
        "Histori pseudo-invoice — SIMULASI TIDAK SAH",
        ["Tanggal", "Nomor lokal", "Keterangan", "Periode", "Tanggal bayar simulasi", "Total uji", "Status"],
        [
            [
                v.h(x["invoice_date"]),
                v.link("/billing-sandbox/" + x["id"], x["number"]),
                v.h(x["description"]),
                v.h(x["period_month"]),
                v.h(x["pay_date"] or "—"),
                ac.amount_display(x["total_minor"]),
                v.h(STATUSES[x["status"]]),
            ]
            for x in domain.list_previews(conn, actor, end)
        ],
    )
    html += ui.panel(
        "Versi konfigurasi immutable",
        ["Versi", "Label", "Nominal uji", "Mulai", "Dicatat UTC"],
        [
            [
                str(x["revision"]),
                v.h(x["plan_label"]),
                ac.amount_display(x["monthly_minor"]),
                v.h(x["start_month"]),
                v.h(x["created_at"]),
            ]
            for x in domain.versions(conn, actor)
        ],
    )
    return ui.UIResult("Billing sandbox", html, "Billing sandbox")


def _config_form(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, data: dict[str, Any], error: str = ""
) -> ui.UIResult:
    current = domain.config(conn, actor)
    values = {**current, "monthly_amount": ui.dec(current["monthly_minor"]), **data}
    fields = (
        _warning()
        + '<input type="hidden" name="revision" value="'
        + v.h(values["revision"])
        + '"><div class="form-grid">'
        + ui.entry("Label sandbox (bukan paket nyata)", "plan_label", values)
        + ui.entry(
            "Nominal bulanan sintetis (IDR)",
            "monthly_amount",
            values,
            type_="number",
            extra='min="0" step="0.01"',
        )
        + ui.entry(
            "Tanggal preview tiap bulan (1–28)",
            "billing_day",
            values,
            type_="number",
            extra='min="1" max="28" step="1"',
        )
        + ui.entry(
            "Hari jatuh tempo simulasi (0–60)",
            "due_days",
            values,
            type_="number",
            extra='min="0" max="60" step="1"',
        )
        + ui.entry("Mulai periode", "start_month", values, type_="month")
        + ui.choose(
            "Pratinjau lokal saja",
            "preview_enabled",
            [("0", "OFF — default"), ("1", "Aktif untuk kalkulasi simulasi")],
            {
                **values,
                "preview_enabled": str(int(bool(values["preview_enabled"])))
                if not isinstance(values["preview_enabled"], str)
                else values["preview_enabled"],
            },
        )
        + "</div><p>Menyimpan versi baru tidak mengubah preview lama atau hak akses. Nominal default nol, tanpa charge maupun pajak.</p>"
    )
    return ui.form(
        "Konfigurasi sandbox billing",
        "Semua pilihan hanya untuk data uji perusahaan aktif.",
        csrf,
        "/billing-sandbox/config",
        fields,
        values,
        "/billing-sandbox",
        "Simpan versi sandbox",
        error,
    )


def _new_form(csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    fields = (
        _warning()
        + '<div class="form-grid">'
        + ui.entry("Periode kalender", "month", data, date.today().isoformat()[:7], "month")
        + ui.entry("Keterangan simulasi (opsional)", "description", data, required=False)
        + "</div><p>Nominal memakai versi konfigurasi saat ini; satu preview per periode/versi. Tidak ada prorata, pajak, transaksi atau subscription baru.</p>"
    )
    return ui.form(
        "Pratinjau bulanan lokal",
        "Pseudo-invoice SIMULASI TIDAK SAH.",
        csrf,
        "/billing-sandbox/new",
        fields,
        data,
        "/billing-sandbox",
        "Buat preview sintetis",
        error,
    )


def _detail(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> ui.UIResult:
    preview = domain.get_preview(conn, actor, identity)
    actions = v.link(
        "/billing-sandbox/" + identity + "/download", "Unduh teks SIMULASI TIDAK SAH", "button secondary"
    )
    if preview["status"] not in {"simulation_void", "simulation_not_effective"}:
        if preview["open_minor"]:
            actions += _admin_link(actor, "/billing-sandbox/" + identity + "/pay", "Simulasikan pembayaran")
        if any(not x["reversal_date"] for x in preview["payments"]):
            actions += _admin_link(
                actor, "/billing-sandbox/" + identity + "/reverse", "Balikkan simulasi bayar"
            )
        else:
            actions += _admin_link(actor, "/billing-sandbox/" + identity + "/void", "Batalkan preview")
    html = (
        v.page_heading("PSEUDO-INVOICE LOKAL", preview["number"], STATUSES[preview["status"]], actions)
        + _warning()
    )
    html += ui.panel(
        "Snapshot versi " + str(preview["config_revision"]),
        [
            "Label sandbox",
            "Tanggal",
            "Periode",
            "Jatuh tempo simulasi",
            "Nominal uji",
            "Dibayar simulasi",
            "Sisa uji",
        ],
        [
            [
                v.h(preview["plan_label"]),
                v.h(preview["invoice_date"]),
                v.h(preview["period_start"] + " — " + preview["period_end"]),
                v.h(preview["due_date"]),
                ac.amount_display(preview["total_minor"]),
                ac.amount_display(preview["paid_minor"]),
                ac.amount_display(preview["open_minor"]),
            ]
        ],
    )
    html += (
        '<section class="panel editor"><h2>Keterangan</h2><p>'
        + v.h(preview["description"])
        + "</p></section>"
    )
    html += ui.panel(
        "Histori pembayaran SIMULASI",
        ["Tanggal", "Nominal", "Keterangan", "Tanggal pembalik", "Alasan pembalik"],
        [
            [
                v.h(x["effective_date"]),
                ac.amount_display(x["amount_minor"]),
                v.h(x["description"]),
                v.h(x["reversal_date"] or "—"),
                v.h(x["reversal_reason"] or "—"),
            ]
            for x in preview["payments"]
        ],
    )
    if preview["void"]:
        html += (
            '<section class="panel"><p>Pembatalan simulasi: '
            + v.h(preview["void"]["effective_date"] + " · " + preview["void"]["reason"])
            + "</p></section>"
        )
    return ui.UIResult(preview["number"], html, "Billing sandbox")


def _action_form(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    csrf: str,
    identity: str,
    verb: str,
    data: dict[str, Any],
    error: str = "",
) -> ui.UIResult:
    preview = domain.get_preview(conn, actor, identity)
    fields = (
        _warning()
        + '<div class="form-grid">'
        + ui.entry(
            "Tanggal peristiwa simulasi",
            "date",
            data,
            max(date.today().isoformat(), preview["invoice_date"]),
            "date",
        )
    )
    if verb == "pay":
        fields += ui.entry(
            "Nominal pembayaran simulasi (IDR)",
            "amount",
            data,
            ui.dec(preview["open_minor"]),
            "number",
            extra='min="0.01" step="0.01"',
        ) + ui.entry("Keterangan (opsional)", "description", data, required=False)
    else:
        if verb == "reverse":
            fields += ui.choose(
                "Pembayaran sintetis",
                "payment_id",
                [
                    (x["id"], x["effective_date"] + " · " + ac.amount_display(x["amount_minor"]))
                    for x in preview["payments"]
                    if not x["reversal_date"]
                ],
                data,
            )
        fields += ui.entry("Alasan simulasi", "reason", data)
    fields += "</div>"
    return ui.form(
        {
            "pay": "Simulasikan pembayaran",
            "reverse": "Balikkan simulasi pembayaran",
            "void": "Batalkan preview",
        }[verb],
        preview["number"],
        csrf,
        "/billing-sandbox/" + identity + "/" + verb,
        fields,
        data,
        "/billing-sandbox/" + identity,
        "Catat peristiwa lokal",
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
    """Parent must enforce active company membership, permission and CSRF first."""
    if path != "/billing-sandbox" and not path.startswith("/billing-sandbox/"):
        return None
    if method == "POST":
        require_role(user, "admin")
    if path == "/billing-sandbox" and method == "GET":
        return _index(conn, user, params)
    if path in {"/billing-sandbox/config", "/billing-sandbox/new"}:
        configure = path.endswith("config")
        require_role(user, "admin")
        if method == "GET":
            data, replay = ui._intent(
                conn, path, params, user, "/billing-sandbox" if configure else "/billing-sandbox/{id}"
            )
            return replay or (_config_form(conn, user, csrf, data) if configure else _new_form(csrf, data))
        try:
            identity = (domain.configure_plan if configure else domain.create_preview)(
                conn, user, ui._clean(values), str(values.get("key", ""))
            )
        except ac.ValidationError as error:
            return (
                _config_form(conn, user, csrf, values, str(error))
                if configure
                else _new_form(csrf, values, str(error))
            )
        return ui.UIResult(redirect="/billing-sandbox" if configure else "/billing-sandbox/" + identity)
    action = re.fullmatch(r"/billing-sandbox/([^/]+)/(pay|reverse|void)", path)
    if action:
        require_role(user, "admin")
        identity, verb = action.groups()
        if method == "GET":
            data, replay = ui._intent(conn, path, params, user, "/billing-sandbox/" + identity)
            return replay or _action_form(conn, user, csrf, identity, verb, data)
        try:
            {"pay": domain.simulate_payment, "reverse": domain.reverse_payment, "void": domain.void_preview}[
                verb
            ](conn, user, ui._clean(values) | {"preview_id": identity}, str(values.get("key", "")))
        except ac.ValidationError as error:
            return _action_form(conn, user, csrf, identity, verb, values, str(error))
        return ui.UIResult(redirect="/billing-sandbox/" + identity)
    download = re.fullmatch(r"/billing-sandbox/([^/]+)/download", path)
    if download and method == "GET":
        metadata, content = domain.download_preview(conn, user, download[1])
        return ui.UIResult(
            body=content,
            content_type=metadata["content_type"],
            headers=[
                ("Content-Disposition", metadata["content_disposition"]),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
    detail = re.fullmatch(r"/billing-sandbox/([^/]+)", path)
    if detail and method == "GET":
        return _detail(conn, user, detail[1])
    raise LookupError()
