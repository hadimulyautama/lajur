"""Scoped JSON selection and typed company settings for transaction lookup."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import business_policy
from . import product_search as search
from . import views as v
from .configuration_ui import UIResult
from .security import AccessDenied, require_role
from .ui_permissions import can_write

CONFIG = "/configuration/product-lookup"
PREFIX = "/product-lookup/"


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    data: dict[str, Any],
) -> UIResult | None:
    if path != CONFIG and not path.startswith(PREFIX):
        return None
    business_policy._reader(actor)
    business_policy._no_tenant(params)
    if path.startswith(PREFIX):
        scope = path[len(PREFIX) :]
        if scope not in search.SCOPES:
            raise LookupError()
        if method != "GET":
            return UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET")])
        require_role(actor)
        if not can_write(search.SCOPES[scope][1], {"kind": "invoice"}):
            raise AccessDenied("Pencarian produk memerlukan izin menulis transaksi pada perusahaan aktif.")
        encoded = json.dumps(search.search(conn, scope, params), ensure_ascii=False).encode()
        return UIResult(
            body=encoded,
            content_type="application/json; charset=utf-8",
            headers=[("Cache-Control", "private, no-store")],
        )
    if params.keys() - {"saved"}:
        raise ac.ValidationError("Filter pengaturan pencarian tidak didukung.")
    error = ""
    if method == "POST":
        require_role(actor, "admin")
        if not can_write(CONFIG):
            raise AccessDenied("Izin konfigurasi perusahaan diperlukan.")
        business_policy._no_tenant(data)
        if set(data) - {"column", "pattern", "revision", "key", "csrf", "csrfmiddlewaretoken"}:
            raise ac.ValidationError("Field pengaturan pencarian tidak dikenal.")
        try:
            search.save_settings(
                conn,
                actor,
                {
                    "revision": data.get("revision"),
                    "values": {"column": data.get("column"), "pattern": data.get("pattern")},
                },
                str(data.get("key", "")),
            )
            return UIResult(redirect=CONFIG + "?saved=1")
        except ac.ValidationError as exc:
            error = str(exc)
    elif method != "GET":
        return UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
    current = search.settings(conn)
    editable = actor["role"] == "owner" and can_write(CONFIG)
    values = data if error else current["values"]
    body = v.page_heading(
        "PENGATURAN / PRODUK",
        "Pencarian produk pada transaksi",
        "Simple lokal: Unicode NFKC, casefold dan trim; spasi di dalam teks dipertahankan. Pencarian tidak memilih hasil pertama atau memposting transaksi.",
    )
    body += "<p>Default lokal: Nama dan kode · Mengandung. Pilihan manual dan Scan Barcode/SKU tetap terpisah. Advance/Full text belum diterapkan; ini bukan klaim analyzer atau default sumber sama.</p>"
    if error:
        body += '<div class="alert error" role="alert">' + v.h(error) + "</div>"
    if editable:
        body += (
            '<form class="panel editor" method="post" action="'
            + CONFIG
            + '">'
            + v.hidden(csrf, str(data.get("key") or ""))
        )
        body += (
            '<input type="hidden" name="revision" value="'
            + v.h(data.get("revision", current["revision"]))
            + '"><div class="form-grid">'
        )
        body += v.select(
            "Cari berdasarkan kolom", "column", list(search.COLUMNS.items()), str(values.get("column", ""))
        )
        body += v.select(
            "Pola Simple", "pattern", list(search.PATTERNS.items()), str(values.get("pattern", ""))
        )
        body += (
            '</div><div class="form-actions">'
            + v.link("/configuration/policies/product", "Batal", "button secondary")
            + '<button class="button primary" type="submit">Simpan pencarian</button></div></form>'
        )
    else:
        body += (
            '<section class="panel editor"><p>'
            + v.h(search.COLUMNS[current["values"]["column"]])
            + " · "
            + v.h(search.PATTERNS[current["values"]["pattern"]])
            + "</p><p>Peran ini hanya dapat membaca konfigurasi.</p></section>"
        )
    versions = conn.execute(
        "SELECT revision,created_at,snapshot_json FROM company_policy_versions WHERE section=? ORDER BY revision DESC",
        (search.SECTION,),
    )
    rows = [[str(row["revision"]), v.h(row["created_at"]), v.h(row["snapshot_json"])] for row in versions]
    body += (
        '<section class="panel editor"><h2>Riwayat konfigurasi</h2>'
        + v.table(["Revisi", "Waktu UTC", "Snapshot"], rows)
        + "</section>"
    )
    return UIResult(
        title="Pencarian produk",
        content=body,
        current="Pengaturan",
        status="422 Unprocessable Entity" if error else "200 OK",
    )
