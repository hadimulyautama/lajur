"""Synthetic provider workspace. No live controls, credentials, network or legal stamps."""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import banking
from . import operations_ui as ui
from . import providers as domain
from . import views as v
from .security import require_role


def _warning() -> str:
    return (
        '<div class="alert info" role="note"><strong>'
        + v.h(domain.SIMULATION_LABEL)
        + "</strong><p>Aktivasi live terkunci. Kasus ini tidak memanggil provider, memindahkan uang, atau melunasi invoice. Preview e-meterai: <strong>SIMULASI TIDAK SAH</strong>.</p></div>"
    )


def _index(conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, params: dict[str, str]) -> ui.UIResult:
    start, end = (
        params.get("start", date.today().isoformat()[:7] + "-01"),
        params.get("end", date.today().isoformat()),
    )
    events = domain.list_events(conn, start=start, end=end)
    html = (
        v.page_heading(
            "LABORATORIUM LOKAL",
            "Simulasi provider",
            "Peristiwa sintetis dengan histori tetap dan pemisahan journal mock.",
            ui.action_link("/providers/new", "+ Kasus pembayaran", actor)
            + " "
            + ui.action_link("/providers/stamp", "+ Preview meterai tidak sah", actor),
        )
        + _warning()
    )
    html += (
        '<form class="panel filter-bar" method="get" action="/providers">'
        + ui.entry("Dari tanggal kasus", "start", {"start": start}, type_="date")
        + ui.entry("Sampai / status per akhir", "end", {"end": end}, type_="date")
        + '<button class="button secondary">Terapkan</button></form>'
    )
    html += ui.panel(
        "Kasus simulasi",
        ["ID kasus", "Adapter", "Jenis", "Tanggal", "Status per akhir", "Nominal simulasi"],
        [
            [
                v.link("/providers/" + x["id"], x["source_id"]),
                v.h(domain.PROVIDERS[x["provider"]]),
                v.h(x["kind"]),
                v.h(x["effective_date"]),
                v.h(x["status"]),
                ac.amount_display(x["amount_minor"]),
            ]
            for x in events
        ],
    )
    rows = []
    for setting in domain.settings(conn):
        control = ""
        if actor["role"] == "owner":
            control = (
                '<form method="post" action="/providers/configure">'
                + v.hidden(csrf)
                + '<input type="hidden" name="provider" value="'
                + v.h(setting["provider"])
                + '">'
                + ui.choose(
                    "Adapter simulasi",
                    "enabled",
                    [("1", "Aktif"), ("0", "Nonaktif")],
                    {"enabled": str(setting["simulation_enabled"])},
                )
                + '<button class="button secondary">Simpan simulasi</button></form>'
            )
        rows.append(
            [
                v.h(setting["name"]),
                "Aktif" if setting["simulation_enabled"] else "Nonaktif",
                "<strong>OFF — terkunci</strong>",
                str(setting["revision"]),
                control,
            ]
        )
    html += ui.panel(
        "Konfigurasi lokal", ["Adapter", "Simulasi", "Layanan live", "Versi", "Pengaturan pemilik"], rows
    )
    return ui.UIResult("Simulasi provider", html, "Provider simulasi")


def _payment_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    invoices = [
        (x["id"], x["number"])
        for x in conn.execute(
            "SELECT id,number FROM trade_documents WHERE side='sale' AND kind='invoice' AND status='posted' ORDER BY effective_date DESC"
        )
    ]
    fields = (
        _warning()
        + '<div class="form-grid">'
        + ui.choose(
            "Adapter simulasi",
            "provider",
            [
                ("gateway", domain.PROVIDERS["gateway"]),
                ("payment_connect", domain.PROVIDERS["payment_connect"]),
            ],
            data,
            "gateway",
        )
        + ui.entry("Tanggal kasus", "date", data, date.today().isoformat(), "date")
        + ui.entry("Nominal sintetis (IDR)", "amount", data, type_="number", extra='min="0.01" step="0.01"')
        + ui.choose(
            "Status awal simulasi",
            "status",
            [("pending", "Pending"), ("paid", "Paid — simulasi saja"), ("failed", "Failed")],
            data,
            "pending",
        )
        + ui.entry("ID sumber kasus (opsional)", "source_id", data, required=False)
        + ui.entry("Referensi lokal", "reference", data, required=False)
        + ui.choose(
            "Referensi invoice lokal (tidak dilunasi)", "trade_document_id", invoices, data, required=False
        )
        + "</div>"
    )
    return ui.form(
        "Kasus pembayaran sintetis",
        "Tidak ada aktivitas provider atau pembayaran nyata.",
        csrf,
        "/providers/new",
        fields,
        data,
        "/providers",
        "Buat kasus simulasi",
        error,
    )


def _stamp_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    ledgers = [
        (x["id"], x["number"])
        for x in conn.execute("SELECT id,number FROM documents ORDER BY effective_date DESC")
    ]
    trades = [
        (x["id"], x["number"])
        for x in conn.execute("SELECT id,number FROM trade_documents ORDER BY effective_date DESC")
    ]
    fields = (
        _warning()
        + '<p>Pilih tepat satu referensi dokumen. Keluaran hanya berkas teks bertanda SIMULASI TIDAK SAH, tanpa meterai, tanda tangan atau segel resmi.</p><div class="form-grid">'
        + ui.choose("Dokumen ledger (opsional)", "document_id", ledgers, data, required=False)
        + ui.choose("Dokumen perdagangan (opsional)", "trade_document_id", trades, data, required=False)
        + ui.entry("Tanggal preview simulasi", "date", data, date.today().isoformat(), "date")
        + ui.entry("ID sumber kasus (opsional)", "source_id", data, required=False)
        + ui.entry("Referensi lokal", "reference", data, required=False)
        + "</div>"
    )
    return ui.form(
        "Preview meterai — SIMULASI TIDAK SAH",
        "Bukan penerbitan e-meterai resmi.",
        csrf,
        "/providers/stamp",
        fields,
        data,
        "/providers",
        "Buat preview teks tidak sah",
        error,
    )


def _detail(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> ui.UIResult:
    event = domain.get_event(conn, identity)
    actions = ""
    if event["kind"] == "payment" and event["status"] == "pending":
        actions += ui.action_link("/providers/" + identity + "/transition", "Ubah status simulasi", actor)
    if event["kind"] == "payment" and event["status"] == "paid":
        actions += ui.action_link("/providers/" + identity + "/settle", "Simulasi settlement", actor)
    if (
        event["kind"] == "settlement"
        and event["status"] == "settled"
        and (not event["settlement"]["post_mock"] or actor["role"] == "owner")
    ):
        actions += ui.action_link("/providers/" + identity + "/reverse", "Balikkan simulasi", actor)
    if event["kind"] == "stamp":
        actions += v.link(
            "/providers/" + identity + "/preview", "Unduh teks SIMULASI TIDAK SAH", "button secondary"
        )
    html = (
        v.page_heading("SIMULASI PROVIDER", event["source_id"], domain.PROVIDERS[event["provider"]], actions)
        + _warning()
    )
    html += ui.panel(
        "Peristiwa tetap",
        ["Tanggal", "Jenis", "Status simulasi", "Bruto", "Fee", "Neto", "Referensi"],
        [
            [
                v.h(event["effective_date"]),
                v.h(event["kind"]),
                v.h(event["status"]),
                ac.amount_display(event["amount_minor"]),
                ac.amount_display(event["fee_minor"]),
                ac.amount_display(event["net_minor"]),
                v.h(event["reference"]),
            ]
        ],
    )
    settlement = event["settlement"]
    if settlement:
        html += (
            '<section class="panel editor"><h2>Jurnal simulasi</h2><p>'
            + (
                v.link("/documents/" + settlement["ledger_document_id"], "Buka jurnal sintetis")
                if settlement["ledger_document_id"]
                else "Tidak diposting; tidak ada perubahan ledger."
            )
            + "</p><p>Kasus ini tidak melunasi invoice lokal.</p></section>"
        )
    if event["kind"] == "stamp":
        html += (
            '<section class="panel editor"><h2>SIMULASI TIDAK SAH</h2><p>Referensi dokumen: '
            + v.h(event["payload"]["document_number"])
            + "</p><p>Tidak ada penerbitan resmi, akibat hukum, atau segel kriptografis.</p></section>"
        )
    html += ui.panel(
        "Histori transisi",
        ["Efektif", "Dari", "Ke", "Keterangan", "Dicatat UTC"],
        [
            [
                v.h(x["effective_date"]),
                v.h(x["previous_status"]),
                v.h(x["next_status"]),
                v.h(x["description"]),
                v.h(x["created_at"]),
            ]
            for x in event["transitions"]
        ],
    )
    if event["reversal"]:
        html += (
            '<section class="panel editor"><h2>Pembalik</h2><p>'
            + v.link("/providers/" + event["reversal"]["event_id"], "Buka histori pembalik simulasi")
            + " — "
            + v.h(event["reversal"]["effective_date"])
            + "</p></section>"
        )
    return ui.UIResult(event["source_id"], html, "Provider simulasi")


def _action_form(
    conn: sqlite3.Connection,
    csrf: str,
    actor: sqlite3.Row,
    identity: str,
    verb: str,
    data: dict[str, Any],
    error: str = "",
) -> ui.UIResult:
    event = domain.get_event(conn, identity)
    fields = (
        _warning()
        + '<div class="form-grid">'
        + ui.entry("Tanggal simulasi", "date", data, date.today().isoformat(), "date")
    )
    if verb == "transition":
        fields += ui.choose(
            "Status simulasi berikutnya",
            "status",
            [("paid", "Paid — simulasi"), ("failed", "Failed"), ("cancelled", "Cancelled")],
            data,
        ) + ui.entry("Keterangan", "description", data, required=False)
    elif verb == "settle":
        options = [
            x
            for x in domain.list_events(conn, event["provider"])
            if x["kind"] == "payment" and x["status"] == "paid"
        ]
        selected = data.get("event_ids") or [identity]
        if isinstance(selected, str):
            selected = [selected]
        fields += (
            '<label>Kasus paid sintetis yang digabung<select name="event_ids" multiple required size="6">'
            + "".join(
                '<option value="'
                + v.h(x["id"])
                + '"'
                + (" selected" if x["id"] in selected else "")
                + ">"
                + v.h(x["source_id"] + " · " + ac.amount_display(x["amount_minor"]))
                + "</option>"
                for x in options
            )
            + "</select></label>"
            + ui.entry("Fee simulasi (IDR)", "fee", data, "0.00", "number", extra='min="0" step="0.01"')
        )
        if actor["role"] == "owner":
            fields += ui.choose(
                "Buat journal mock (data uji saja)",
                "post_mock",
                [("0", "Tidak — default nonposting"), ("1", "Ya — Dr bank/fee, Cr suspense simulasi")],
                data,
                "0",
            ) + ui.choose(
                "Akun bank untuk journal mock",
                "bank_account_id",
                [(x["id"], x["code"] + " · " + x["name"]) for x in banking.accounts(conn)],
                data,
                required=False,
            )
        fields += ui.entry("ID sumber kasus (opsional)", "source_id", data, required=False) + ui.entry(
            "Referensi lokal", "reference", data, required=False
        )
    else:
        fields += ui.entry("Alasan pembalik simulasi", "reason", data) + ui.entry(
            "ID sumber kasus pembalik (opsional)", "source_id", data, required=False
        )
    fields += "</div>"
    return ui.form(
        {"transition": "Transisi simulasi", "settle": "Settlement simulasi", "reverse": "Pembalik simulasi"}[
            verb
        ],
        event["source_id"],
        csrf,
        "/providers/" + identity + "/" + verb,
        fields,
        data,
        "/providers/" + identity,
        "Simpan simulasi lokal",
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
    """Caller must enforce authentication, active company membership and CSRF first."""
    if path != "/providers" and not path.startswith("/providers/"):
        return None
    if method == "POST":
        require_role(user)
    if path == "/providers" and method == "GET":
        return _index(conn, user, csrf, params)
    if path == "/providers/configure" and method == "POST":
        domain.configure_provider(conn, user, ui._clean(values), str(values.get("key", "")))
        return ui.UIResult(redirect="/providers")
    if path in {"/providers/new", "/providers/stamp"}:
        stamp = path.endswith("stamp")
        if method == "GET":
            data, replay = ui._intent(conn, path, params, user, "/providers/{id}")
            return replay or (_stamp_form(conn, csrf, data) if stamp else _payment_form(conn, csrf, data))
        try:
            result = (domain.simulate_stamp if stamp else domain.simulate_payment)(
                conn, user, ui._clean(values), str(values.get("key", ""))
            )
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            error = str(exc) if isinstance(exc, ac.ValidationError) else "Relasi kasus sintetis tidak valid."
            return (
                _stamp_form(conn, csrf, values, error) if stamp else _payment_form(conn, csrf, values, error)
            )
        return ui.UIResult(redirect="/providers/" + result)
    preview = re.fullmatch(r"/providers/([^/]+)/preview", path)
    if preview and method == "GET":
        metadata, content = domain.stamp_preview(conn, user, preview[1])
        return ui.UIResult(
            body=content,
            content_type=metadata["content_type"],
            headers=[
                ("Content-Disposition", metadata["content_disposition"]),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
    action = re.fullmatch(r"/providers/([^/]+)/(transition|settle|reverse)", path)
    if action:
        identity, verb = action.groups()
        if method == "GET":
            data, replay = ui._intent(conn, path, params, user, "/providers/" + identity)
            return replay or _action_form(conn, csrf, user, identity, verb, data)
        data = ui._clean(values) | {"event_id": identity}
        if verb == "settle" and "event_ids" in values.get("_columns", {}):
            data["event_ids"] = values["_columns"]["event_ids"]
        try:
            result = {
                "transition": domain.transition_payment,
                "settle": domain.simulate_settlement,
                "reverse": domain.reverse_settlement,
            }[verb](conn, user, data, str(values.get("key", "")))
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            return _action_form(
                conn,
                csrf,
                user,
                identity,
                verb,
                data,
                str(exc) if isinstance(exc, ac.ValidationError) else "Relasi simulasi tidak valid.",
            )
        return ui.UIResult(redirect="/providers/" + result)
    detail = re.fullmatch(r"/providers/([^/]+)", path)
    if detail and method == "GET":
        return _detail(conn, user, detail[1])
    raise LookupError()
