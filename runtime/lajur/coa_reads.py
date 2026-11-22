"""Company-local paged hierarchy and complete current-metadata print reads."""

# ruff: noqa: S608 — SQL structure comes from fixed account query/allowlists.
from __future__ import annotations

import re
import sqlite3
import tempfile
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import history
from . import master_workflows as mw
from . import views as v
from .db import now

FIELDS = {
    "id": "ID lokal",
    "code": "Kode",
    "name": "Nama",
    "kind": "Kategori",
    "account_status": "Status",
    "account_active": "Aktif (1/0)",
    "parent_id": "ID induk",
    "parent_code": "Kode induk",
    "parent_name": "Nama induk",
    "description": "Keterangan hierarki",
    "identity_description": "Keterangan identitas",
    "system_role": "Mapping",
    "created_at": "Dibuat UTC",
}
PRESETS = {
    "all": list(FIELDS),
    "summary": ["code", "name", "kind", "account_status", "parent_code", "description"],
    "identity": ["id", "code", "name", "kind", "account_status", "parent_id"],
}


def _number(params: dict[str, Any], key: str) -> int:
    raw = str(params.get(key, "1"))
    if not re.fullmatch(r"[1-9][0-9]{0,8}", raw):
        raise ac.ValidationError("Halaman navigasi akun wajib bilangan bulat positif.")
    return int(raw)


def tree_url(params: dict[str, Any], parent_id: str = "", **pages: int) -> str:
    query = {
        **history.account_navigation_params(params, "/accounts/tree"),
        "parent_id": parent_id,
        "tree_page": 1,
        "ancestor_page": 1,
        **pages,
    }
    return "/accounts/tree?" + urlencode(query)


def branch(conn: sqlite3.Connection, params: dict[str, Any]) -> history.Page:
    history.pagination(params)
    parent_id = str(params.get("parent_id") or "")
    if parent_id:
        mw.get_profile(conn, "account", parent_id)
    number = _number(params, "tree_page")
    matches, values, _ = history._query("accounts", params)
    matches = "SELECT id FROM (" + matches + ") matching_nodes"
    all_nodes, all_values, _ = history._query("accounts", {})
    parent_clause = "n.parent_id=?" if parent_id else "n.parent_id IS NULL"
    query = (
        "WITH RECURSIVE matches AS (" + matches + "), all_nodes AS (" + all_nodes + "), "
        "visible(id) AS (SELECT id FROM matches UNION SELECT a.parent_id FROM accounts a JOIN visible v ON a.id=v.id WHERE a.parent_id IS NOT NULL), "
        "child_counts AS (SELECT parent_id,COUNT(*) child_count FROM accounts GROUP BY parent_id) "
        "SELECT n.*,CASE WHEN n.id IN (SELECT id FROM matches) THEN 0 ELSE 1 END context_only,COALESCE(c.child_count,0) child_count "
        "FROM all_nodes n LEFT JOIN child_counts c ON c.parent_id=n.id WHERE "
        + parent_clause
        + " AND n.id IN (SELECT id FROM visible)"
    )
    bound = [*values, *all_values, *([parent_id] if parent_id else [])]
    sort = str(params.get("sort", "name"))
    key = {"name": "n.name", "code": "n.code", "category": "n.kind", "status": "n.account_active"}[sort]
    direction = str(params.get("direction", "asc")).upper()
    with mw._account_history_read(conn):
        total = int(conn.execute("SELECT COUNT(*) FROM (" + query + ") counted", bound).fetchone()[0])
        page = history.Page([], total, number, 25)
        if number > page.pages:
            raise ac.ValidationError("Halaman cabang akun melewati hasil. Kembali ke halaman pertama.")
        page.items = [
            dict(row)
            for row in conn.execute(
                query + " ORDER BY " + key + " " + direction + ",n.id " + direction + " LIMIT ? OFFSET ?",
                [*bound, 25, (number - 1) * 25],
            )
        ]
    return page


def ancestors(conn: sqlite3.Connection, identity: str, number: int) -> history.Page:
    number = _number({"ancestor_page": number}, "ancestor_page")
    mw.get_profile(conn, "account", identity)
    query = (
        "WITH RECURSIVE path(id,parent_id,depth,visited) AS ("
        "SELECT id,parent_id,0,'|'||id||'|' FROM accounts WHERE id=? UNION ALL "
        "SELECT a.id,a.parent_id,p.depth+1,p.visited||a.id||'|' FROM accounts a JOIN path p ON a.id=p.parent_id WHERE INSTR(p.visited,'|'||a.id||'|')=0) "
        "SELECT a.id,a.code,a.name,a.parent_id,CASE WHEN a.active=1 AND COALESCE(x.active,1)=1 THEN 1 ELSE 0 END active,p.depth "
        "FROM path p JOIN accounts a ON a.id=p.id LEFT JOIN master_extensions x ON x.entity_kind='accounts' AND x.entity_id=a.id"
    )
    with mw._account_history_read(conn):
        total = int(conn.execute("SELECT COUNT(*) FROM (" + query + ") counted", (identity,)).fetchone()[0])
        page = history.Page([], total, number, 25)
        if number > page.pages:
            raise ac.ValidationError("Halaman jalur induk melewati hasil.")
        page.items = [
            dict(row)
            for row in conn.execute(
                query + " ORDER BY p.depth DESC,a.id LIMIT ? OFFSET ?", (identity, 25, (number - 1) * 25)
            )
        ]
    return page


def _pager(params: dict[str, Any], page: history.Page, kind: str) -> str:
    parent_id = str(params.get("parent_id") or "")

    def target(number: int) -> str:
        return tree_url(
            params,
            parent_id,
            tree_page=_number(params, "tree_page") if kind == "ancestor_page" else number,
            ancestor_page=number if kind == "ancestor_page" else _number(params, "ancestor_page"),
        )

    result = (
        '<nav class="account-history-pager" aria-label="'
        + ("Halaman jalur akun" if kind == "ancestor_page" else "Halaman cabang akun")
        + '"><span>Halaman '
        + str(page.number)
        + " / "
        + str(page.pages)
        + " · "
        + str(page.total)
        + " akun</span>"
    )
    if page.number > 1:
        result += v.link(target(page.number - 1), "← Sebelumnya", "button secondary")
    if page.number < page.pages:
        result += v.link(target(page.number + 1), "Berikutnya →", "button secondary")
    return result + "</nav>"


def tree(conn: sqlite3.Connection, params: dict[str, Any]) -> str:
    with mw._account_history_read(conn):
        return _tree_body(conn, params)


def _tree_body(conn: sqlite3.Connection, params: dict[str, Any]) -> str:
    page = branch(conn, params)
    parent_id = str(params.get("parent_id") or "")
    ancestor_number = _number(params, "ancestor_page")
    flat = "/accounts?" + urlencode(history.account_params(params))
    result = v.page_heading(
        "AKUN / NAVIGASI",
        "Pohon akun",
        "Setiap halaman memuat paling banyak 25 akar atau anak langsung. Induk yang diperlukan tetap tampil sebagai konteks ketika keturunannya cocok dengan filter.",
        v.link(flat, "Cari seluruh akun", "button secondary"),
    )
    result += '<nav aria-label="Jalur akun">' + v.link(tree_url(params), "Semua akar")
    if parent_id:
        current = mw.get_profile(conn, "account", parent_id)
        path = ancestors(conn, parent_id, ancestor_number)
        for item in path.items:
            result += " / " + v.link(
                tree_url(params, item["id"]),
                item["code"] + " · " + item["name"] + (" · arsip" if not item["active"] else ""),
            )
        result += "</nav>" + _pager(params, path, "ancestor_page")
        result += (
            "<p>Cabang saat ini: "
            + v.h(current["base"]["code"] + " · " + current["base"]["name"])
            + (" · Arsip" if not current["active"] else " · Aktif")
            + "</p>"
        )
        result += v.link(
            tree_url(params, current["base"]["parent_id"] or ""), "↑ Induk langsung", "button secondary"
        )
    else:
        if ancestor_number != 1:
            raise ac.ValidationError("Akar tidak memiliki halaman jalur induk tambahan.")
        result += "</nav>"
    # Keep the selected parent while applying a new filter; page selectors reset.
    result += (
        '<form class="report-filters" method="get" action="/accounts/tree"><input type="hidden" name="parent_id" value="'
        + v.h(parent_id)
        + '"><input type="hidden" name="per_page" value="'
        + v.h(params.get("per_page", "25"))
        + '">'
    )
    result += v.input_field("Cari teks seluruh akun", "q", params.get("q", ""), required=False)
    result += v.input_field("Dibuat dari UTC", "start", params.get("start", ""), "date", required=False)
    result += v.input_field("Dibuat sampai UTC", "end", params.get("end", ""), "date", required=False)
    result += (
        v.account_filters(params)
        + '<button class="button primary" type="submit">Terapkan filter</button>'
        + v.link(tree_url({}), "Reset pohon", "button secondary")
        + "</form>"
    )
    rows = []
    for row in page.items:
        context = " · Induk konteks" if row["context_only"] else ""
        rows.append(
            [
                v.link(tree_url(params, row["id"]), row["code"] + " · " + row["name"]),
                v.h(ac.KINDS[row["kind"]]),
                v.badge(("Aktif" if row["account_active"] else "Arsip") + context),
                str(row["child_count"]),
                v.link(v.account_detail_url(row["id"], params, "/accounts/tree"), "Rincian akun"),
            ]
        )
    result += (
        '<section class="panel">'
        + v.table(["Akar / anak langsung", "Kategori", "Status", "Seluruh anak langsung", "Rincian"], rows)
        + _pager(params, page, "tree_page")
        + "</section>"
    )
    return result


def _cell(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if value is None:
        value = ""
    if key == "kind":
        value = ac.KINDS[value]
    if key == "account_status":
        value = "Aktif" if value == "active" else "Arsip"
    return v.h(value)


def printing(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[bytes]:
    preset = params.get("columns", "all")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ac.ValidationError("Pilihan kolom cetak akun tidak valid.")
    fields = PRESETS[preset]
    # Finish the entire read before returning a connection-free stream.
    spool = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")

    def write(value: str) -> None:
        spool.write(value.encode("utf-8"))

    try:
        with mw._account_history_read(conn):
            company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()[0]
            write(
                '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Metadata akun · Lajur</title><link rel="stylesheet" href="/static/coa-print.css"></head><body><main><h1>Daftar metadata akun saat ini</h1><p>'
                + v.h(company)
                + "</p><p>Seluruh hasil filter · dibaca UTC "
                + v.h(now())
                + ". Nilai saldo dan histori versi dikelola pada halaman tersendiri.</p><p>Kolom: "
                + v.h(", ".join(FIELDS[key] for key in fields))
                + "</p>"
            )
            filter_values = [
                ("Cari teks", params.get("q", "") or "—"),
                ("Dibuat dari UTC", params.get("start", "") or "—"),
                ("Dibuat sampai UTC", params.get("end", "") or "—"),
                ("Kategori", ac.KINDS.get(str(params.get("category", "")), "Semua")),
                (
                    "Status",
                    {"all": "Semua", "active": "Aktif", "archived": "Arsip"}.get(
                        str(params.get("archive", "all")), "Tidak valid"
                    ),
                ),
                (
                    "Urutan",
                    history.ACCOUNT_SORTS.get(str(params.get("sort", "name")), ("Tidak valid", ""))[0]
                    + " / "
                    + {"asc": "Naik", "desc": "Turun"}.get(
                        str(params.get("direction", "asc")), "Tidak valid"
                    ),
                ),
            ]
            write(
                "<dl>"
                + "".join(
                    "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>" for label, value in filter_values
                )
                + '</dl><div class="screen-only">'
                + v.link("/accounts?" + urlencode(history.account_params(params)), "← Kembali ke daftar akun")
                + '<p>Gunakan menu Cetak browser atau simpan PDF. Pada layar kecil, fokuskan tabel dengan Tab dan gunakan panah kiri/kanan.</p><form method="get" action="/accounts/print">'
            )
            for key, value in history.account_params(params).items():
                write('<input type="hidden" name="' + v.h(key) + '" value="' + v.h(value) + '">')
            write(
                v.select(
                    "Kolom cetak",
                    "columns",
                    [("all", "Semua metadata"), ("summary", "Ringkasan"), ("identity", "Identitas")],
                    preset,
                )
                + '<button type="submit">Tampilkan kolom</button></form></div><div class="print-table" role="region" aria-label="Tabel metadata akun" tabindex="0"><table><thead><tr>'
                + "".join('<th scope="col">' + v.h(FIELDS[key]) + "</th>" for key in fields)
                + "</tr></thead><tbody>"
            )
            count = 0
            for row in history.iter_records(conn, "accounts", params):
                write("<tr>" + "".join("<td>" + _cell(row, key) + "</td>" for key in fields) + "</tr>")
                count += 1
            write(
                '</tbody></table></div><p role="status">'
                + str(count)
                + " akun · metadata saat ini</p></main></body></html>"
            )
        spool.seek(0)
        return history.FileChunks(spool)
    except BaseException:
        spool.close()
        raise
