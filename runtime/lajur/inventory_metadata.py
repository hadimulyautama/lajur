"""Immutable adjustment metadata; assignment uses trusted company membership."""

# Dynamic SQL uses fixed structural clauses and bound values.
# ruff: noqa: S608
from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from . import accounting as ac
from . import business_policy
from .db import now

FIELDS = {"reference", "tag_ids", "responsible_user_id", "performed_by_user_id"}


@dataclass(frozen=True)
class PeopleAuthority:
    connection_id: int
    options: Callable[[], list[tuple[str, str]]]
    resolve: Callable[[str], str | None]


_people: ContextVar[PeopleAuthority | None] = ContextVar("inventory_people", default=None)


@contextmanager
def people_scope(
    conn: sqlite3.Connection,
    options: Callable[[], list[tuple[str, str]]],
    resolve: Callable[[str], str | None],
) -> Iterator[None]:
    token = _people.set(PeopleAuthority(id(conn), options, resolve))
    try:
        yield
    finally:
        _people.reset(token)


def people_options(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    authority = _people.get()
    return authority.options() if authority and authority.connection_id == id(conn) else []


def _person(conn: sqlite3.Connection, raw: Any) -> tuple[str | None, str]:
    identity = ac.text(raw or "", "Anggota penugasan", 100, False)
    if not identity:
        return None, ""
    try:
        identity = str(UUID(identity))
    except ValueError:
        raise ac.ValidationError("ID anggota penugasan tidak valid.") from None
    authority = _people.get()
    if not authority or authority.connection_id != id(conn):
        raise ac.ValidationError("Penugasan membutuhkan konteks membership perusahaan tepercaya.")
    name = authority.resolve(identity)
    if name is None:
        raise ac.ValidationError("Anggota penugasan tidak aktif pada perusahaan ini.")
    return identity, ac.text(name, "Nama anggota", 200)


def prepare(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    from .inventory import _tags

    if not conn.in_transaction:
        raise ac.ValidationError("Metadata penyesuaian harus diperiksa di dalam transaksi perusahaan.")
    business_policy._no_tenant(data)
    policy = business_policy.settings(conn, "inventory")
    tags = _tags(conn, data.get("tag_ids"))
    if policy["values"]["require_adjustment_tag"] and not tags:
        raise ac.ValidationError("Tag wajib diisi untuk penyesuaian stok perusahaan ini.")
    product = conn.execute(
        "SELECT sku,name,unit FROM products WHERE id=?", (str(data.get("product_id", "")),)
    ).fetchone()
    warehouse = conn.execute(
        "SELECT name FROM inventory_warehouses WHERE id=?", (str(data.get("warehouse_id", "")),)
    ).fetchone()
    if not product or not warehouse:
        raise ac.ValidationError("Produk/gudang penyesuaian tidak ditemukan pada perusahaan ini.")
    responsible, responsible_name = _person(conn, data.get("responsible_user_id"))
    performed, performed_name = _person(conn, data.get("performed_by_user_id"))
    return {
        "product_snapshot_json": json.dumps(dict(product), ensure_ascii=False, sort_keys=True),
        "warehouse_name": warehouse[0],
        "reference": ac.text(data.get("reference") or "", "Referensi", 500, False),
        "responsible_user_id": responsible,
        "responsible_name": responsible_name,
        "performed_by_user_id": performed,
        "performed_by_name": performed_name,
        "tags": tags,
        "policy_revision": policy["revision"],
    }


def record(conn: sqlite3.Connection, operation_id: str, snapshot: dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO inventory_adjustment_metadata VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            operation_id,
            snapshot["reference"],
            snapshot["responsible_user_id"],
            snapshot["responsible_name"],
            snapshot["performed_by_user_id"],
            snapshot["performed_by_name"],
            snapshot["policy_revision"],
            snapshot["product_snapshot_json"],
            snapshot["warehouse_name"],
            now(),
        ),
    )
    for tag_id, name in snapshot["tags"]:
        conn.execute("INSERT INTO inventory_adjustment_tags VALUES(?,?,?)", (operation_id, tag_id, name))


def get(conn: sqlite3.Connection, operation_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM inventory_adjustment_metadata WHERE operation_id=?", (operation_id,)
    ).fetchone()
    if not row:
        return None
    return {
        **dict(row),
        "tags": [
            dict(x)
            for x in conn.execute(
                "SELECT tag_id,name_snapshot FROM inventory_adjustment_tags WHERE operation_id=? ORDER BY tag_id",
                (operation_id,),
            )
        ],
    }


def correction_values(conn: sqlite3.Connection, operation_id: str, data: dict[str, Any]) -> dict[str, Any]:
    old = get(conn, operation_id) or {}
    defaults = {name: old.get(name, "") for name in FIELDS - {"tag_ids"}}
    defaults["tag_ids"] = [x["tag_id"] for x in old.get("tags", [])]
    return {name: data.get(name, defaults[name]) for name in FIELDS}


def records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    from . import history

    where, values = history._criteria(
        params,
        "o.description||' '||p.sku||' '||p.name||' '||COALESCE(a.reference,'')||' '||COALESCE(a.product_snapshot_json,'')||' '||COALESCE(a.responsible_name,'')||' '||COALESCE(a.performed_by_name,'')",
        "o.effective_date",
    )
    if params.get("warehouse_id"):
        where += " AND m.warehouse_id=?"
        values.append(params["warehouse_id"])
    if params.get("tag_id"):
        where += (
            " AND EXISTS(SELECT 1 FROM inventory_adjustment_tags t WHERE t.operation_id=o.id AND t.tag_id=?)"
        )
        values.append(params["tag_id"])
    status = params.get("status", "")
    if status not in {"", "active", "reversed"}:
        raise ac.ValidationError("Pilih status penyesuaian yang valid.")
    if status:
        where += " AND r.id IS " + ("NULL" if status == "active" else "NOT NULL")
    # SQL fragments only from fixed choices/_criteria; values are always bound.
    query = (
        """SELECT o.*,p.sku,p.name product_name,m.warehouse_id,w.name warehouse,
      m.direction,m.quantity_milli,m.value_minor,r.id reversed_id
      FROM inventory_operations o JOIN inventory_movements m ON m.operation_id=o.id
      JOIN products p ON p.id=m.product_id JOIN inventory_warehouses w ON w.id=m.warehouse_id
      LEFT JOIN inventory_adjustment_metadata a ON a.operation_id=o.id
      LEFT JOIN inventory_operations r ON r.reversal_of=o.id AND r.effective_date<=?
      WHERE o.kind='adjustment' AND o.state='posted' AND """
        + where
        + " ORDER BY o.effective_date DESC,o.created_at DESC,o.id DESC"
    )
    for raw in conn.execute(query, [params.get("end") or "9999-12-31", *values]):
        item = dict(raw)
        snapshot = get(conn, item["id"])
        product = json.loads(snapshot["product_snapshot_json"]) if snapshot else {}
        yield {
            **item,
            "sku": product.get("sku", item["sku"]),
            "product_name": product.get("name", item["product_name"]),
            "warehouse": snapshot["warehouse_name"] if snapshot else item["warehouse"],
            "metadata_state": "snapshot" if snapshot else "legacy_no_snapshot",
            "reference": snapshot["reference"] if snapshot else "",
            "tag_ids": ",".join(x["tag_id"] for x in snapshot["tags"]) if snapshot else "",
            "tags": ", ".join(x["name_snapshot"] for x in snapshot["tags"]) if snapshot else "",
            "responsible_name": snapshot["responsible_name"] if snapshot else "",
            "performed_by_name": snapshot["performed_by_name"] if snapshot else "",
            "status": "reversed" if item["reversed_id"] else "active",
        }
