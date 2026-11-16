"""Bounded company-local asset reads; no lifecycle, costing or journal mutation."""

# ruff: noqa: S608 -- SQL structure comes only from fixed local allowlists.
from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from . import accounting as ac
from . import fixed_assets as assets
from . import history

FILTERS = {
    "q",
    "status",
    "method",
    "account_id",
    "start",
    "end",
    "sort",
    "direction",
    "page",
    "per_page",
    "saved",
}
SORTS = {
    "name": "a.name",
    "acquisition_date": "a.acquisition_date",
    "method": "a.method",
    "status": "p.status",
    "cost": "cost_minor",
    "accumulated": "accumulated_minor",
    "book": "book_value_minor",
}
CSV_LABELS = {
    "acquisition_date": "original_acquisition_date",
    "cost_minor": "current_cost_minor",
    "accumulated_minor": "current_accumulated_minor",
    "book_value_minor": "current_book_value_minor",
}
COLUMNS = [
    (key, CSV_LABELS.get(key, key))
    for key in (
        "id",
        "name",
        "acquisition_date",
        "method",
        "status",
        "original_cost_minor",
        "cost_minor",
        "accumulated_minor",
        "book_value_minor",
        "residual_minor",
        "life_months",
        "posted_months",
        "remaining_months",
        "start_month",
        "next_month",
        "prior_accumulated_minor",
        "prior_through_month",
        "asset_account_id",
        "accumulated_account_id",
        "expense_account_id",
        "registration_document_id",
        "last_event_date",
    )
]
HISTORY_COLUMNS = [
    (key, key)
    for key in (
        "id",
        "asset_id",
        "effective_date",
        "event_type",
        "amount_minor",
        "period_month",
        "document_id",
        "document_number",
        "description",
        "created_at",
        "detail_available",
    )
]
_BASE = """SELECT a.id,a.name,a.acquisition_date,a.cost_minor original_cost_minor,a.residual_minor,a.method,p.*,
 a.cost_minor+COALESCE(e.upgrades,0)+COALESCE(c.corrections,0) cost_minor,
 p.prior_accumulated_minor+COALESCE(e.depreciation,0) accumulated_minor,
 CASE WHEN p.status='active' THEN a.cost_minor+COALESCE(e.upgrades,0)+COALESCE(c.corrections,0)-p.prior_accumulated_minor-COALESCE(e.depreciation,0) ELSE 0 END book_value_minor,
 p.life_months-p.posted_months remaining_months
 FROM assets a JOIN asset_profiles p ON p.asset_id=a.id
 LEFT JOIN (SELECT asset_id,SUM(CASE WHEN event_type='upgrade' THEN amount_minor ELSE 0 END) upgrades,SUM(CASE WHEN event_type='depreciation' THEN amount_minor ELSE 0 END) depreciation FROM asset_events GROUP BY asset_id) e ON e.asset_id=a.id
 LEFT JOIN (SELECT asset_id,SUM(amount_minor) corrections FROM asset_corrections WHERE kind='cost_correction' GROUP BY asset_id) c ON c.asset_id=a.id"""
_HISTORY = """SELECT e.id,e.asset_id,e.effective_date,e.event_type,e.amount_minor,e.document_id,doc.number document_number,d.period_month,COALESCE(d.description,'') description,COALESCE(d.created_at,'') created_at,CASE WHEN d.event_id IS NULL THEN 0 ELSE 1 END detail_available,0 stream_order,e.rowid row_order
 FROM asset_events e LEFT JOIN asset_lifecycle_details d ON d.event_id=e.id LEFT JOIN documents doc ON doc.id=e.document_id
 UNION ALL SELECT c.id,c.asset_id,c.effective_date,c.kind event_type,c.amount_minor,c.document_id,doc.number document_number,NULL period_month,c.reason description,c.created_at,1 detail_available,1 stream_order,c.rowid row_order
 FROM asset_corrections c LEFT JOIN documents doc ON doc.id=c.document_id"""
HISTORY_ORDER = "effective_date,created_at,stream_order,row_order,id"


@contextmanager
def read_snapshot(conn: sqlite3.Connection) -> Iterator[None]:
    owned = not conn.in_transaction
    if owned:
        conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        if owned:
            conn.rollback()
        raise
    else:
        if owned:
            conn.commit()


def pagination(params: dict[str, Any], *, events: bool = False) -> tuple[int, int]:
    prefix = "history_" if events else ""
    number, size = str(params.get(prefix + "page", "1")), str(params.get(prefix + "per_page", "25"))
    if not re.fullmatch(r"[1-9][0-9]{0,8}", number) or size not in {"25", "50", "100"}:
        raise ac.ValidationError("Halaman harus positif; ukuran halaman aset 25, 50 atau 100.")
    return int(number), int(size)


def query(conn: sqlite3.Connection, params: dict[str, Any]) -> tuple[str, list[Any], str]:
    if "archive" in params:
        raise ac.ValidationError("Arsip administratif aset belum tersedia; status aktif/dilepas terpisah.")
    if set(params) - FILTERS or any(not isinstance(value, str) for value in params.values()):
        raise ac.ValidationError("Filter aset tidak didukung; perusahaan mengikuti sesi aktif.")
    pagination(params)
    q, status, method, account = (params.get(k, "") for k in ("q", "status", "method", "account_id"))
    sort, direction = params.get("sort", "name"), params.get("direction", "asc")
    if (
        len(q) > 200
        or len(account) > 100
        or status not in {"", "all", "active", "disposed"}
        or method not in {"", *assets.METHODS}
        or sort not in SORTS
        or direction not in {"asc", "desc"}
    ):
        raise ac.ValidationError("Pencarian, status, metode atau urutan aset tidak valid.")
    where, values = ["1=1"], []
    if q:
        where.append("LOWER(a.name || ' ' || a.id) LIKE LOWER(?) ESCAPE '\\'")
        values.append("%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    if status and status != "all":
        where.append("p.status=?")
        values.append(status)
    if method:
        where.append("a.method=?")
        values.append(method)
    if account:
        ac.account_for_reporting(conn, account)
        where.append("p.asset_account_id=?")
        values.append(account)
    start, end = params.get("start", ""), params.get("end", "")
    if start:
        where.append("a.acquisition_date>=?")
        values.append(ac.iso_date(start))
    if end:
        where.append("a.acquisition_date<=?")
        values.append(ac.iso_date(end))
    if start and end and start > end:
        raise ac.ValidationError("Tanggal perolehan awal harus sebelum akhir.")
    return (
        _BASE + " WHERE " + " AND ".join(where),
        values,
        SORTS[sort] + " " + direction.upper() + ",a.id " + direction.upper(),
    )


def _page(
    conn: sqlite3.Connection, sql: str, values: list[Any], order: str, number: int, size: int
) -> history.Page:
    with read_snapshot(conn):
        total = int(conn.execute("SELECT COUNT(*) FROM (" + sql + ") counted", values).fetchone()[0])
        page = history.Page([], total, number, size)
        if number > page.pages:
            raise ac.ValidationError("Halaman melewati hasil aset; kembali ke halaman pertama.")
        page.items = [
            dict(row)
            for row in conn.execute(
                sql + " ORDER BY " + order + " LIMIT ? OFFSET ?", [*values, size, (number - 1) * size]
            )
        ]
        return page


def page(conn: sqlite3.Connection, params: dict[str, Any]) -> history.Page:
    sql, values, order = query(conn, params)
    return _page(conn, sql, values, order, *pagination(params))


def records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    sql, values, order = query(conn, params)
    yield from history.iter_sql(conn, sql, values, order)


def account_options(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    return [
        (row[0], row[1] + " · " + row[2])
        for row in conn.execute(
            "SELECT DISTINCT a.id,a.code,a.name FROM asset_profiles p JOIN accounts a ON a.id=p.asset_account_id ORDER BY a.code,a.id"
        )
    ]


def _history_query(conn: sqlite3.Connection, identity: str) -> tuple[str, list[Any]]:
    if not conn.execute(
        "SELECT a.id FROM assets a JOIN asset_profiles p ON p.asset_id=a.id WHERE a.id=?", (identity,)
    ).fetchone():
        raise ac.ValidationError("Aset tidak ditemukan.")
    return "SELECT * FROM (" + _HISTORY + ") lifecycle WHERE asset_id=?", [identity]


def event_page(conn: sqlite3.Connection, identity: str, params: dict[str, Any]) -> history.Page:
    sql, values = _history_query(conn, identity)
    return _page(conn, sql, values, HISTORY_ORDER, *pagination(params, events=True))


def events(conn: sqlite3.Connection, identity: str) -> Iterator[dict[str, Any]]:
    sql, values = _history_query(conn, identity)
    yield from history.iter_sql(conn, sql, values, HISTORY_ORDER)
