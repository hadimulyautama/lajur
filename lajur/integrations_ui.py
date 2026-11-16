"""Authenticated local contract lab; never offers credentials or Connect controls."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from . import accounting as ac
from . import integrations as domain
from . import operations_ui as ui
from . import views as v
from .security import require_role


def _lab(conn: sqlite3.Connection, actor: sqlite3.Row) -> ui.UIResult:
    rows = []
    for item in domain.capabilities():
        action = ui.action_link(
            "/integration-contracts/run?adapter=" + item["id"], "Uji fixture lokal", actor
        )
        rows.append(
            [
                v.h(item["name"]),
                v.h(item["state"]),
                "NOT CONFIGURED / OFF",
                "Belum lengkap",
                v.h(", ".join(item["operations"]) or "Tidak didukung"),
                v.h(item["notes"]),
                action,
            ]
        )
    html = v.page_heading("KONTRAK INTEGRASI", "Laboratorium adapter offline", domain.LABEL)
    html += '<div class="alert" role="note">Tidak ada koneksi atau pengiriman eksternal. Fixture bukan bukti kontrak lengkap, aktivasi atau integrasi live. Data tidak diposting menjadi invoice, stok atau journal. Tidak ada field token, URL tujuan, OAuth atau tombol Connect.</div>'
    html += ui.panel(
        "Kemampuan dan kontrak yang belum diketahui",
        ["Adapter", "Status kode", "Live", "Kontrak", "Operasi subset", "Batas", "Tindakan lokal"],
        rows,
    )
    html += ui.panel(
        "Histori fixture tenant aktif",
        ["Kasus", "Adapter", "Status", "Hasil", "Dicatat UTC"],
        [
            [
                v.link("/integration-contracts/" + x["id"], x["source_key"]),
                v.h(x["adapter"]),
                v.h(x["state"]),
                v.h(x["detail_code"]),
                v.h(x["created_at"]),
            ]
            for x in domain.list_runs(conn, actor)
        ],
    )
    return ui.UIResult("Kontrak integrasi offline", html, "Kontrak integrasi")


def _form(csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    fields = ui.choose(
        "Adapter fixture sintetis",
        "adapter",
        [(x["id"], x["name"] + " — " + x["state"]) for x in domain.capabilities()],
        data,
        "slack",
    )
    fields += "<p>Menjalankan fixture bawaan saja, tanpa unggahan payload/credential bisnis. Hasil berupa proyeksi kontrak nonposting; Marketplace/Ecsys menghasilkan penolakan kontrak belum diketahui. Verifikasi HMAC memakai public test key dan tidak sah untuk endpoint live.</p>"
    return ui.form(
        "Uji kontrak offline",
        domain.LABEL,
        csrf,
        "/integration-contracts/run",
        fields,
        data,
        "/integration-contracts",
        "Validasi fixture lokal",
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
    """Caller authenticates active company membership and validates CSRF before dispatch."""
    if path != "/integration-contracts" and not path.startswith("/integration-contracts/"):
        return None
    if method == "POST":
        require_role(user)
    if path == "/integration-contracts" and method == "GET":
        return _lab(conn, user)
    if path == "/integration-contracts/run":
        if method == "GET":
            data, replay = ui._intent(conn, path, params, user, "/integration-contracts/{id}")
            return replay or _form(csrf, data)
        try:
            identity = domain.run_fixture(conn, user, ui._clean(values), str(values.get("key", "")))
        except ac.ValidationError as error:
            return _form(csrf, values, str(error))
        return ui.UIResult(redirect="/integration-contracts/" + identity)
    detail = re.fullmatch(r"/integration-contracts/([^/]+)", path)
    if detail and method == "GET":
        run = domain.get_run(conn, user, detail[1])
        html = v.page_heading("FIXTURE OFFLINE", run["source_key"], domain.LABEL)
        html += (
            '<section class="panel editor"><h2>'
            + v.h(run["state"] + " / " + run["detail_code"])
            + "</h2><p>external_sent=false; invoice/stok/journal tidak berubah. Response ini simulasi lokal, bukan respons provider.</p><pre>"
            + v.h(json.dumps(run["result"], ensure_ascii=False, indent=2))
            + "</pre><p>SHA256 hasil: "
            + v.h(run["result_sha256"])
            + "</p>"
            + v.link("/integration-contracts", "Kembali", "button secondary")
            + "</section>"
        )
        return ui.UIResult("Hasil kontrak offline", html, "Kontrak integrasi")
    raise LookupError()
