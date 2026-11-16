"""Versioned advisory production priority; never a stock reservation or replay."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from collections.abc import Iterator
from typing import Any

from . import accounting as ac
from . import business_policy, history
from .db import audit, now, transaction, uid
from .security import require_role

MODES = {"oldest_created": "Dibuat lebih dulu", "manual": "Urutan manual"}


def policy(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM production_priority_versions ORDER BY revision DESC LIMIT 1").fetchone()
    return dict(row) if row else {"id": "", "revision": 0, "mode": "oldest_created"}


def _manual(conn: sqlite3.Connection, current: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            """SELECT p.*,p.rowid creation_order,w.name warehouse,b.name formula,i.position FROM inventory_production_plans p
        JOIN inventory_warehouses w ON w.id=p.warehouse_id JOIN inventory_boms b ON b.id=p.bom_id
        LEFT JOIN production_priority_items i ON i.plan_id=p.id AND i.version_id=?
        WHERE p.operation_id IS NULL
        ORDER BY CASE WHEN i.position IS NULL THEN 1 ELSE 0 END,i.position,p.created_at,p.rowid,p.id""",
            (current["id"],),
        )
    ]


def active_plans(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    current = policy(conn)
    rows = _manual(conn, current)
    if current["mode"] == "oldest_created":
        rows.sort(key=lambda row: (row["created_at"], row["creation_order"], row["id"]))
    return rows


def active_hash(conn: sqlite3.Connection) -> str:
    ids = sorted(
        row[0] for row in conn.execute("SELECT id FROM inventory_production_plans WHERE operation_id IS NULL")
    )
    return hashlib.sha256("\n".join(ids).encode()).hexdigest()


def filtered_plans(conn: sqlite3.Connection, params: dict[str, Any]) -> list[dict[str, Any]]:
    """One filter/order for display and export; positions survive filters."""
    business_policy._no_tenant(params)
    text = ac.text(params.get("q", ""), "Pencarian", 300, False).lower()
    start = ac.iso_date(params["start"]) if params.get("start") else "0001-01-01"
    end = ac.iso_date(params["end"]) if params.get("end") else "9999-12-31"
    status = params.get("status", "")
    warehouse = params.get("warehouse_id", "")
    if start > end or status not in {"", "active", "completed"}:
        raise ac.ValidationError("Periode atau status rencana tidak valid.")
    if (
        warehouse
        and not conn.execute("SELECT 1 FROM inventory_warehouses WHERE id=?", (warehouse,)).fetchone()
    ):
        raise ac.ValidationError("Gudang tidak ditemukan pada perusahaan aktif.")
    current = policy(conn)
    records = [{**row, "priority_position": str(index + 1)} for index, row in enumerate(active_plans(conn))]
    records += [
        {**dict(row), "priority_position": ""}
        for row in conn.execute(
            "SELECT p.*,b.name formula,w.name warehouse FROM inventory_production_plans p JOIN inventory_boms b ON b.id=p.bom_id JOIN inventory_warehouses w ON w.id=p.warehouse_id WHERE p.operation_id IS NOT NULL ORDER BY p.planned_date DESC,p.created_at DESC,p.id DESC"
        )
    ]
    return [
        {
            **row,
            "priority_policy": MODES[current["mode"]],
            "priority_revision": current["revision"],
            "plan_status": "Selesai" if row["operation_id"] else "Direncanakan",
            "quantity": f"{row['quantity_milli'] // 1000}.{row['quantity_milli'] % 1000:03d}",
        }
        for row in records
        if start <= row["planned_date"] <= end
        and (not warehouse or row["warehouse_id"] == warehouse)
        and (not status or bool(row["operation_id"]) == (status == "completed"))
        and text in (row["name"] + " " + row["formula"] + " " + row["warehouse"]).lower()
    ]


def iter_plans(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    # Deferred until the exporter opens its consistent company snapshot.
    yield from filtered_plans(conn, params)


def page(conn: sqlite3.Connection, params: dict[str, Any]) -> history.Page:
    with transaction(conn):
        return history.collect_page(filtered_plans(conn, params), params)


def save(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    if set(data) - {"mode", "plan_id", "position", "expected_revision", "expected_active_hash", "reason"}:
        raise ac.ValidationError("Field prioritas tidak dikenal; perusahaan mengikuti sesi aktif.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "production.priority", key, data):
            return previous
        current = policy(conn)
        revision = str(data.get("expected_revision", ""))
        if not re.fullmatch(r"0|[1-9][0-9]{0,8}", revision) or int(revision) != current["revision"]:
            raise ac.ValidationError("Prioritas berubah; muat ulang sebelum menyimpan revisi.")
        if data.get("expected_active_hash") != active_hash(conn):
            raise ac.ValidationError("Daftar rencana aktif berubah; muat ulang sebelum mengatur prioritas.")
        mode = str(data.get("mode", ""))
        if mode not in MODES:
            raise ac.ValidationError("Pilih prioritas berdasarkan waktu dibuat atau urutan manual.")
        rows = _manual(conn, current)
        ids = [row["id"] for row in rows]
        plan = str(data.get("plan_id") or "")
        position = str(data.get("position") or "")
        if plan or position:
            if (
                mode != "manual"
                or plan not in ids
                or not re.fullmatch(r"[1-9][0-9]{0,8}", position)
                or int(position) > len(ids)
            ):
                raise ac.ValidationError(
                    "Untuk memindahkan, pilih rencana aktif dan posisi1–jumlah rencana dalam mode manual."
                )
            ids.remove(plan)
            ids.insert(int(position) - 1, plan)
        reason = ac.text(data.get("reason"), "Alasan revisi", 1000)
        version = uid()
        conn.execute(
            "INSERT INTO production_priority_versions VALUES(?,?,?,?,?,?)",
            (version, current["revision"] + 1, mode, reason, actor["id"], now()),
        )
        for index, plan_id in enumerate(ids):
            conn.execute("INSERT INTO production_priority_items VALUES(?,?,?)", (version, plan_id, index + 1))
        audit(
            conn,
            actor["id"],
            "production.priority",
            "production_priority",
            version,
            {"revision": current["revision"] + 1, "mode": mode, "ordered_ids": ids, "reason": reason},
        )
        ac.remember(conn, actor, "production.priority", key, data, version)
        return version
