"""Bounded company-local history queries and complete disk-spooled CSV exports."""

# Structural SQL fragments below come only from fixed allowlists. User search,
# dates, IDs, limits and offsets are always bound parameters.
# ruff: noqa: S608

from __future__ import annotations

import csv
import hashlib
import io
import re
import sqlite3
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from .db import audit, transaction

SIZES = (25, 50, 100)
ACCOUNT_SORTS = {
    "name": ("Nama", "m.name"),
    "code": ("Kode", "m.code"),
    "category": ("Kategori", "m.kind"),
    "status": ("Status", "account_active"),
}
ACCOUNT_FILTER_KEYS = {"q", "start", "end", "page", "per_page", "category", "archive", "sort", "direction"}
ACCOUNT_LIST_COLUMNS = {
    "code": "Kode",
    "name": "Akun",
    "kind": "Kategori",
    "system_role": "Mapping",
    "account_status": "Status",
    "id": "ID lokal",
    "account_active": "Aktif (1/0)",
    "parent_id": "ID induk",
    "parent_code": "Kode induk",
    "parent_name": "Nama induk",
    "description": "Keterangan hierarki",
    "identity_description": "Keterangan identitas",
    "created_at": "Dibuat UTC",
}
DEFAULT_ACCOUNT_COLUMNS = ("code", "name", "kind", "system_role", "account_status")
ACCOUNT_COLUMN_KEYS = {"list_columns", *("col_" + key for key in ACCOUNT_LIST_COLUMNS)}
ACCOUNT_FILTER_KEYS |= ACCOUNT_COLUMN_KEYS


def account_columns(params: dict[str, Any]) -> tuple[str, ...]:
    """LOCAL list-only projection. CSV/print use their independent contracts."""
    supplied = {key for key in params if key == "list_columns" or key.startswith("col_")}
    if not supplied:
        return DEFAULT_ACCOUNT_COLUMNS
    if supplied - ACCOUNT_COLUMN_KEYS or params.get("list_columns") != "selected":
        raise ac.ValidationError("Pilihan kolom daftar akun tidak valid. Reset filter akun untuk mengulang.")
    if any(not isinstance(params[key], str) or params[key] != "1" for key in supplied - {"list_columns"}):
        raise ac.ValidationError("Pilihan kolom daftar akun wajib bernilai 1.")
    selected = tuple(key for key in ACCOUNT_LIST_COLUMNS if "col_" + key in supplied)
    if not selected:
        raise ac.ValidationError("Pilih minimal satu kolom metadata daftar akun.")
    return selected


def account_params(params: dict[str, Any]) -> dict[str, Any]:
    """Carry only list controls into local account navigation links."""
    account_columns(params)
    return {key: value for key, value in params.items() if key in ACCOUNT_FILTER_KEYS}


def account_navigation_params(params: dict[str, Any], origin: str) -> dict[str, Any]:
    result = account_params(params)
    if origin == "/accounts/tree":
        result.update(
            {key: params[key] for key in ("parent_id", "tree_page", "ancestor_page") if key in params}
        )
    return result


class FileChunks:
    def __init__(self, file: Any):
        self.file = file

    def __iter__(self) -> FileChunks:
        return self

    def __next__(self) -> bytes:
        block: bytes = self.file.read(65536) if not self.file.closed else b""
        if not block:
            self.close()
            raise StopIteration
        return block

    def close(self) -> None:
        self.file.close()

    def __del__(self) -> None:
        self.close()


@dataclass
class Page:
    items: list[dict[str, Any]]
    total: int
    number: int
    size: int

    @property
    def pages(self) -> int:
        return max(1, (self.total + self.size - 1) // self.size)


def pagination(params: dict[str, Any]) -> tuple[int, int]:
    page, size = str(params.get("page") or "1"), str(params.get("per_page") or "50")
    if not re.fullmatch(r"[1-9][0-9]{0,8}", page) or size not in {str(item) for item in SIZES}:
        raise ac.ValidationError("Halaman harus bilangan positif; ukuran halaman 25, 50, atau 100.")
    return int(page), int(size)


def collect_page(records: Iterable[dict[str, Any]], params: dict[str, Any]) -> Page:
    number, size = pagination(params)
    offset, total, items = (number - 1) * size, 0, []
    for item in records:
        if offset <= total < offset + size:
            items.append(item)
        total += 1
    page = Page(items, total, number, size)
    if number > page.pages:
        raise ac.ValidationError("Halaman melewati hasil filter. Kembali ke halaman pertama.")
    return page


def pager(path: str, params: dict[str, Any], page: Page) -> str:
    from . import views as v

    first, last = (
        ((page.number - 1) * page.size + 1, min(page.number * page.size, page.total))
        if page.total
        else (0, 0)
    )
    content = (
        '<div class="panel-heading"><span role="status">Baris '
        + str(first)
        + "–"
        + str(last)
        + " dari "
        + str(page.total)
        + '</span><nav aria-label="Halaman histori">'
    )

    def target(number: int) -> str:
        return path + "?" + urlencode({**params, "page": number, "per_page": page.size})

    if page.number > 1:
        content += v.link(target(1), "Awal", "button secondary") + v.link(
            target(page.number - 1), "← Sebelumnya", "button secondary"
        )
    content += "<span>Halaman " + str(page.number) + " / " + str(page.pages) + "</span>"
    if page.number < page.pages:
        content += v.link(target(page.number + 1), "Berikutnya →", "button secondary") + v.link(
            target(page.pages), "Akhir", "button secondary"
        )
    return content + "</nav></div>"


def filters(path: str, params: dict[str, Any], extra: str = "", dates: bool = True) -> str:
    from . import views as v

    content = '<form class="report-filters" method="get" action="' + v.h(path) + '">'
    content += v.input_field("Cari teks", "q", params.get("q", ""), required=False)
    if dates:
        content += v.input_field(
            "Dari", "start", params.get("start", ""), "date", required=False
        ) + v.input_field("Sampai", "end", params.get("end", ""), "date", required=False)
    content += v.select(
        "Baris per halaman",
        "per_page",
        [(str(size), str(size)) for size in SIZES],
        str(params.get("per_page") or 50),
    )
    return (
        content
        + extra
        + '<button class="button primary" type="submit">Terapkan filter</button>'
        + v.link(path, "Reset filter", "button secondary")
        + "</form>"
    )


def _criteria(params: dict[str, Any], text_expression: str, date_expression: str) -> tuple[str, list[Any]]:
    if any(key in params for key in {"company_id", "tenant_id", "database", "db_path"}):
        raise ac.ValidationError("Perusahaan mengikuti sesi dan keanggotaan aktif.")
    start = ac.iso_date(params["start"]) if params.get("start") else "0001-01-01"
    end = ac.iso_date(params["end"]) if params.get("end") else "9999-12-31"
    if start > end:
        raise ac.ValidationError("Awal periode harus sebelum akhir periode.")
    query = ac.text(params.get("q", ""), "Pencarian", 300, False).lower()
    escaped = query.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"{date_expression}>=? AND {date_expression}<=? AND LOWER({text_expression}) LIKE ? ESCAPE '!'", [
        start,
        end,
        "%" + escaped + "%",
    ]


def _query(kind: str, params: dict[str, Any]) -> tuple[str, list[Any], str]:
    if kind == "approval_requests":
        criteria, values = _criteria(
            params,
            "r.id||' '||COALESCE(s.payload_json,'')||' '||COALESCE(u.name,'')",
            "SUBSTR(r.created_at,1,10)",
        )
        query = """SELECT r.*,u.name requester,s.payload_json review_payload,p.revision policy_revision
        FROM approval_requests r LEFT JOIN approval_review_snapshots s ON s.request_id=r.id
        JOIN users u ON u.id=r.requester_id JOIN approval_policy_versions p ON p.id=r.policy_id WHERE """
        if params.get("_owner"):
            return query + criteria, values, "r.created_at DESC,r.id DESC"
        return (
            query
            + "(r.requester_id=? OR "
            + " OR ".join("json_extract(r.rule_json,'$.steps[" + str(index) + "]')=?" for index in range(5))
            + ") AND "
            + criteria,
            [params["_actor"], *[params["_role"]] * 5, *values],
            "r.created_at DESC,r.id DESC",
        )
    if kind == "budget_versions":
        return (
            "SELECT * FROM budget_versions WHERE period=?",
            [str(params.get("period", ""))],
            "revision DESC",
        )
    if kind == "material_requests":
        criteria, values = _criteria(
            params,
            "COALESCE(json_extract(e.snapshot_json,'$.name'),r.name)||' '||COALESCE(json_extract(e.snapshot_json,'$.description'),r.description)",
            "r.effective_date",
        )
        state = params.get("state", "")
        if state:
            if state not in {"draft", "submitted", "cancelled"}:
                raise ac.ValidationError("Status workflow material tidak valid.")
            criteria += " AND COALESCE(e.state,'submitted')=?"
            values.append(state)
        if params.get("warehouse_id"):
            criteria += " AND COALESCE(e.warehouse_id,r.warehouse_id)=?"
            values.append(params["warehouse_id"])
        return (
            "SELECT r.id,r.effective_date,COALESCE(json_extract(e.snapshot_json,'$.name'),r.name) name,COALESCE(e.state,'submitted') workflow_state,COALESCE(e.revision,0) revision FROM inventory_material_requests r LEFT JOIN material_request_events e ON e.request_id=r.id AND e.revision=(SELECT MAX(m.revision) FROM material_request_events m WHERE m.request_id=r.id) WHERE "
            + criteria,
            values,
            "r.effective_date DESC,r.created_at DESC,r.id DESC",
        )
    if kind == "progress_contracts":
        criteria, values = _criteria(params, "number||' '||description", "effective_date")
        return (
            "SELECT p.*,COALESCE((SELECT a.new_net_minor FROM contract_amendments a WHERE a.contract_id=p.id ORDER BY a.revision DESC LIMIT 1),p.net_minor) current_net_minor,COALESCE((SELECT MAX(a.revision) FROM contract_amendments a WHERE a.contract_id=p.id),0) revision FROM progress_contracts p WHERE "
            + criteria,
            values,
            "effective_date DESC,created_at DESC,id DESC",
        )
    if kind in {"billing_groups", "combined_candidates"}:
        side = params.get("side", "sale")
        if side not in {"sale", "purchase"}:
            raise ac.ValidationError("Pilih sisi penjualan atau pembelian.")
        criteria, values = _criteria(params, "number||' '||description", "effective_date")
        if kind == "billing_groups":
            return (
                "SELECT * FROM billing_groups WHERE side=? AND " + criteria,
                [side, *values],
                "effective_date DESC,created_at DESC,id DESC",
            )
        contact = params.get("contact_id", "")
        return (
            "SELECT * FROM trade_documents WHERE kind='invoice' AND status='posted' AND side=? AND contact_id=? AND "
            + criteria,
            [side, contact, *values],
            "effective_date DESC,created_at DESC,id DESC",
        )
    if kind == "contact_trade":
        if params.get("side") not in {"sale", "purchase"}:
            raise ac.ValidationError("Pilih sisi histori kontak yang valid.")
        if not conn_contact_id(params.get("contact_id")):
            raise ac.ValidationError("Kontak wajib dipilih.")
        where, values = _criteria(
            params, "d.number || ' ' || d.description || ' ' || c.name", "d.effective_date"
        )
        return (
            "SELECT d.*,c.name contact FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE "
            + where
            + " AND d.contact_id=? AND d.side=?",
            [*values, params["contact_id"], params["side"]],
            "d.effective_date DESC,d.created_at DESC,d.id DESC",
        )
    if kind == "documents":
        if params.get("kind") == "expense":
            from .expenses import payment_sql

            paid, status = payment_sql()
            where, values = _criteria(
                params,
                "d.number || ' ' || d.description || ' ' || COALESCE(c.name,'') || ' ' || COALESCE(ep.snapshot_json,'')",
                "d.effective_date",
            )
            where += " AND d.kind='expense'"
            selected = params.get("expense_status", "")
            if selected:
                if selected not in {"paid", "partial", "unpaid", "void"}:
                    raise ac.ValidationError("Status pembayaran biaya tidak valid.")
                where += " AND (" + status + ")=?"
                values.append(selected)
            if params.get("contact_id"):
                where += " AND d.contact_id=?"
                values.append(params["contact_id"])
            return (
                "SELECT d.*,c.name contact,ep.mode expense_mode,("
                + paid
                + ") expense_paid_minor,("
                + status
                + ") expense_payment_status FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id LEFT JOIN expense_profiles ep ON ep.document_id=d.id WHERE "
                + where,
                values,
                "d.effective_date DESC,d.created_at DESC,d.id DESC",
            )
        where, values = _criteria(
            params, "d.number || ' ' || d.description || ' ' || COALESCE(c.name,'')", "d.effective_date"
        )
        if params.get("kind"):
            if params["kind"] not in {"invoice", "payment", "expense", "manual", "reversal", "opening"}:
                raise ac.ValidationError("Jenis dokumen tidak valid.")
            where += " AND d.kind=?"
            values.append(params["kind"])
        if params.get("contact_id"):
            where += " AND d.contact_id=?"
            values.append(params["contact_id"])
        return (
            "SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE "
            + where,
            values,
            "d.effective_date DESC,d.created_at DESC,d.id DESC",
        )
    if kind == "audit":
        where, values = _criteria(
            params,
            "e.action || ' ' || e.entity_type || ' ' || e.entity_id || ' ' || e.payload_json || ' ' || COALESCE(u.name,'')",
            "SUBSTR(e.created_at,1,10)",
        )
        return (
            "SELECT e.*,u.name actor FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE " + where,
            values,
            "e.sequence DESC",
        )
    if kind not in {"accounts", "contacts", "products", "racks", "groups"}:
        raise ac.ValidationError("Histori master tidak tersedia.")
    table = {"racks": "inventory_racks", "groups": "contact_groups"}.get(kind, kind)
    singular = {
        "accounts": "account",
        "contacts": "contact",
        "products": "product",
        "racks": "rack",
        "groups": "group",
    }[kind]
    code = "sku" if kind == "products" else "code"
    if kind == "accounts":
        account_columns(params)
        category = params.get("category", "")
        archive = params.get("archive", "all")
        sort = params.get("sort", "name")
        direction = params.get("direction", "asc")
        if not isinstance(category, str) or (category and category not in ac.KINDS):
            raise ac.ValidationError("Kategori akun tidak valid.")
        if not isinstance(archive, str) or archive not in {"all", "active", "archived"}:
            raise ac.ValidationError("Status akun wajib semua, aktif, atau arsip.")
        if not isinstance(sort, str) or sort not in ACCOUNT_SORTS:
            raise ac.ValidationError("Urutan akun tidak valid.")
        if not isinstance(direction, str) or direction not in {"asc", "desc"}:
            raise ac.ValidationError("Arah urutan akun tidak valid.")
        description = "COALESCE(json_extract(p.payload_json,'$.description'),'')"
        identity_description = "COALESCE(json_extract(x.metadata_json,'$.description'),'')"
        active = "(m.active=1 AND COALESCE(x.active,1)=1)"
        where, values = _criteria(
            params,
            "m.id || ' ' || m.code || ' ' || m.name || ' ' || "
            + description
            + " || ' ' || "
            + identity_description,
            "SUBSTR(m.created_at,1,10)",
        )
        if category:
            where += " AND m.kind=?"
            values.append(category)
        if archive != "all":
            where += " AND " + (active if archive == "active" else "NOT " + active)
        return (
            "SELECT m.*,CASE WHEN "
            + active
            + " THEN 1 ELSE 0 END account_active,"
            + "CASE WHEN "
            + active
            + " THEN 'active' ELSE 'archived' END account_status,"
            + "parent.code parent_code,parent.name parent_name,"
            + description
            + " description,"
            + identity_description
            + " identity_description FROM accounts m "
            + "LEFT JOIN master_workflow_profiles p ON p.entity_id=m.id AND p.entity_kind='account' "
            + "LEFT JOIN master_extensions x ON x.entity_id=m.id AND x.entity_kind='accounts' "
            + "LEFT JOIN accounts parent ON parent.id=m.parent_id WHERE "
            + where,
            values,
            ACCOUNT_SORTS[sort][1] + " " + direction.upper() + ",m.id " + direction.upper(),
        )
    where, values = _criteria(
        params,
        f"m.{code} || ' ' || m.name || ' ' || COALESCE(p.payload_json,'')",
        "SUBSTR(m.created_at,1,10)",
    )
    extension = ""
    if kind == "contacts":
        archive = params.get("archive", "all")
        if archive not in {"all", "active", "archived"}:
            raise ac.ValidationError("Filter arsip kontak tidak valid.")
        extension = " LEFT JOIN master_extensions x ON x.entity_id=m.id AND x.entity_kind='contacts'"
        if archive != "all":
            where += " AND COALESCE(x.active,1)=?"
            values.append(1 if archive == "active" else 0)
        if params.get("group_id"):
            if not conn_contact_id(params["group_id"]):
                raise ac.ValidationError("ID grup kontak tidak valid.")
            where += " AND EXISTS(SELECT 1 FROM json_each(COALESCE(json_extract(p.payload_json,'$.group_ids'),'[]')) WHERE value=?)"
            values.append(params["group_id"])
    return (
        f"SELECT m.* FROM {table} m LEFT JOIN master_workflow_profiles p ON p.entity_id=m.id AND p.entity_kind=?"
        + extension
        + " WHERE "
        + where,
        [singular, *values],
        "m.name,m.id",
    )


def conn_contact_id(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and len(value) <= 100


def iter_records(conn: sqlite3.Connection, kind: str, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    query, values, order = _query(kind, params)
    yield from iter_sql(conn, query, values, order)


def iter_sql(conn: sqlite3.Connection, query: str, values: list[Any], order: str) -> Iterator[dict[str, Any]]:
    offset = 0
    while True:
        rows = conn.execute(
            query + " ORDER BY " + order + " LIMIT ? OFFSET ?", [*values, 500, offset]
        ).fetchall()
        if not rows:
            return
        for row in rows:
            yield dict(row)
        offset += len(rows)


def page_records(conn: sqlite3.Connection, kind: str, params: dict[str, Any]) -> Page:
    number, size = pagination(params)
    query, values, order = _query(kind, params)
    with transaction(conn):
        total = int(conn.execute("SELECT COUNT(*) FROM (" + query + ") counted", values).fetchone()[0])
        page = Page([], total, number, size)
        if number > page.pages:
            raise ac.ValidationError("Halaman melewati hasil filter. Kembali ke halaman pertama.")
        page.items = [
            dict(row)
            for row in conn.execute(
                query + " ORDER BY " + order + " LIMIT ? OFFSET ?", [*values, size, (number - 1) * size]
            )
        ]
    return page


def csv_stream(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    params: dict[str, Any],
    records: Iterable[dict[str, Any]],
    columns: list[tuple[str, str]],
) -> Iterator[bytes]:
    def cell(value: Any) -> str:
        raw = str(value) if value is not None else ""
        return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw

    def rows() -> Iterator[list[str]]:
        yield [label for _, label in columns]
        for record in records:
            yield [cell(record.get(key)) for key, _ in columns]

    return spool_csv(conn, actor, kind, params, rows())


def spool_csv(
    conn: sqlite3.Connection, actor: sqlite3.Row, kind: str, params: dict[str, Any], rows: Iterable[list[str]]
) -> Iterator[bytes]:
    """Finish one snapshot read before returning a connection-free byte stream."""
    spool = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")
    text = io.TextIOWrapper(spool, encoding="utf-8-sig", newline="", write_through=True)
    writer = csv.writer(text)
    count = 0
    try:
        with transaction(conn):
            for row in rows:
                writer.writerow(row)
                count += 1
        text.flush()
        text.detach()
        spool.seek(0)
        digest = hashlib.sha256()
        while block := spool.read(65536):
            digest.update(block)
        audit(
            conn,
            actor["id"],
            "history.exported",
            "history",
            kind,
            {
                "filters": {key: value for key, value in params.items() if key not in {"page", "per_page"}},
                "row_count": max(0, count - 1),
                "sha256": digest.hexdigest(),
            },
        )
        spool.seek(0)
    except BaseException:
        spool.close()
        raise

    return FileChunks(spool)
