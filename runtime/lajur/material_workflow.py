"""Versioned nonposting request states; stock issues consume submitted snapshots."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import require_role


def ensure_enabled(conn: sqlite3.Connection) -> None:
    from .business_policy import settings

    if not settings(conn, "inventory")["values"]["material_enabled"]:
        raise ac.ValidationError("Modul material nonaktif. Histori dan koreksi pengembalian tetap tersedia.")


def history(conn: sqlite3.Connection, request_id: str) -> list[dict[str, Any]]:
    events = []
    for row in conn.execute(
        "SELECT * FROM material_request_events WHERE request_id=? ORDER BY revision", (request_id,)
    ):
        event = dict(row)
        event["snapshot"] = json.loads(event["snapshot_json"])
        event["lines"] = [
            dict(r) | {"product": json.loads(r["product_snapshot_json"])}
            for r in conn.execute(
                "SELECT * FROM material_request_event_lines WHERE event_id=? ORDER BY sequence",
                (event["id"],),
            )
        ]
        event["tags"] = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM material_request_event_tags WHERE event_id=? ORDER BY tag_id", (event["id"],)
            )
        ]
        events.append(event)
    return events


def overlay(conn: sqlite3.Connection, request: dict[str, Any]) -> None:
    events = history(conn, request["id"])
    request.update(
        events=events,
        revision=events[-1]["revision"] if events else 0,
        workflow_state=events[-1]["state"] if events else "submitted",
    )
    if events:
        event = events[-1]
        request.update({k: event["snapshot"][k] for k in ["name", "description", "warehouse"]})
        request["warehouse_id"] = event["warehouse_id"]
        by_id = {line["id"]: line for line in request["lines"]}
        lines = []
        for saved in event["lines"]:
            if saved["line_id"] not in by_id:
                raise ac.ValidationError(
                    "Relasi versi permintaan material tidak lengkap; pengeluaran ditutup."
                )
            item = dict(by_id[saved["line_id"]])
            item.update({k: saved["product"][k] for k in ["name", "sku", "unit"]})
            item["quantity_milli"] = saved["quantity_milli"]
            item["remaining_milli"] = item["quantity_milli"] - item["fulfilled_milli"]
            if item["remaining_milli"] < 0:
                raise ac.ValidationError("Pemenuhan melampaui snapshot material; perlu pemeriksaan.")
            lines.append(item)
        request["lines"] = lines
        request["tags"] = event["tags"]
    remaining = sum(x["remaining_milli"] for x in request["lines"])
    fulfilled = sum(x["fulfilled_milli"] for x in request["lines"])
    request["status"] = (
        request["workflow_state"]
        if request["workflow_state"] != "submitted"
        else "fulfilled"
        if not remaining
        else "partial"
        if fulfilled
        else "open"
    )


def _capture(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    request: dict[str, Any],
    action: str,
    state: str,
    effective: str,
    reason: str,
) -> str:
    identity = uid()
    header = {k: request[k] for k in ["name", "effective_date", "description", "warehouse"]}
    header["reason"] = reason
    conn.execute(
        "INSERT INTO material_request_events VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            identity,
            request["id"],
            request["revision"] + 1,
            action,
            state,
            effective,
            request["warehouse_id"],
            json.dumps(header, sort_keys=True),
            actor["id"],
            now(),
        ),
    )
    for sequence, line in enumerate(request["lines"], 1):
        snapshot = {k: line[k] for k in ["product_id", "name", "sku", "unit"]}
        conn.execute(
            "INSERT INTO material_request_event_lines VALUES(?,?,?,?,?)",
            (identity, line["id"], line["quantity_milli"], json.dumps(snapshot, sort_keys=True), sequence),
        )
    for tag in request["tags"]:
        conn.execute(
            "INSERT INTO material_request_event_tags VALUES(?,?,?)",
            (identity, tag["tag_id"], tag["name_snapshot"]),
        )
    audit(
        conn,
        actor["id"],
        "material.request." + action,
        "material_request",
        request["id"],
        {
            "event_id": identity,
            "revision": request["revision"] + 1,
            "state": state,
            "reason": reason,
            "posting": False,
        },
    )
    return identity


def record_initial(conn: sqlite3.Connection, actor: sqlite3.Row, request_id: str) -> None:
    from .business_policy import settings
    from .inventory import get_material_request

    request = get_material_request(conn, request_id)
    draft = settings(conn, "inventory")["values"]["material_requests_draft"]
    _capture(
        conn,
        actor,
        request,
        "create",
        "draft" if draft else "submitted",
        request["effective_date"],
        "Permintaan baru",
    )


def latest_date(conn: sqlite3.Connection, request: dict[str, Any]) -> str:
    dates = [request["effective_date"], *[e["effective_date"] for e in request["events"]]]
    ids = {x["operation_id"] for x in request["issues"]}
    for identity in list(ids):
        ids.update(
            r[0]
            for r in conn.execute(
                "SELECT operation_id FROM inventory_material_returns WHERE issue_operation_id=?", (identity,)
            )
        )
    for identity in ids:
        dates += [
            r[0]
            for r in conn.execute(
                "SELECT effective_date FROM inventory_operations WHERE id=? OR reversal_of=?",
                (identity, identity),
            )
        ]
    return max(dates)


def _validate_current(conn: sqlite3.Connection, request: dict[str, Any]) -> None:
    from . import inventory as inv

    inv._warehouse(conn, request["warehouse_id"])
    for line in request["lines"]:
        inv._profile(conn, line["product_id"])
    inv._tags(conn, [t["tag_id"] for t in request["tags"]])


def change(
    conn: sqlite3.Connection, actor: sqlite3.Row, request_id: str, action: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    allowed = {"revision", "date", "reason"} | (
        {"name", "warehouse_id", "description", "lines", "tag_ids"} if action == "edit" else set()
    )
    if action not in {"edit", "submit", "cancel"} or not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Aksi/field material tidak didukung; perusahaan mengikuti sesi aktif.")
    payload = {"request_id": request_id, "action": action, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "material.workflow", key, payload):
            return previous
        from . import inventory as inv

        if action != "cancel":
            ensure_enabled(conn)
        request = inv.get_material_request(conn, request_id)
        revision = str(data.get("revision", ""))
        if not re.fullmatch(r"0|[1-9][0-9]{0,8}", revision) or int(revision) != request["revision"]:
            raise ac.ValidationError("Versi permintaan berubah. Muat ulang draf sebelum menyimpan.")
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < latest_date(conn, request):
            raise ac.ValidationError("Tanggal aksi tidak boleh sebelum histori permintaan/stok terkait.")
        reason = ac.text(
            data.get("reason") or ("Pengajuan material" if action == "submit" else ""), "Alasan", 1000
        )
        state = request["workflow_state"]
        if action == "cancel":
            if state == "cancelled" or any(line["fulfilled_milli"] for line in request["lines"]):
                raise ac.ValidationError(
                    "Batalkan hanya permintaan aktif tanpa pemenuhan bersih; kembalikan/balikkan material dahulu."
                )
            state = "cancelled"
        elif state != "draft" or request["issues"]:
            raise ac.ValidationError("Hanya draf yang belum pernah dikeluarkan dapat diubah/diajukan.")
        elif action == "submit":
            _validate_current(conn, request)
            state = "submitted"
        else:
            before = _signature(request)
            warehouse = inv._warehouse(conn, str(data.get("warehouse_id", "")))
            request["warehouse_id"], request["warehouse"] = warehouse["id"], warehouse["name"]
            request["name"] = ac.text(data.get("name"), "Nama permintaan")
            request["description"] = ac.text(data.get("description", ""), "Keterangan", 1000, False)
            raw = data.get("lines")
            if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
                raise ac.ValidationError("Permintaan memerlukan1–100rincian.")
            seen, lines = set(), []
            for value in raw:
                if (
                    not isinstance(value, dict)
                    or set(value) - {"product_id", "quantity", "unit_name"}
                    or (value.get("unit_name") is not None and not isinstance(value["unit_name"], str))
                ):
                    raise ac.ValidationError("Rincian material tidak valid.")
                product = str(value.get("product_id", ""))
                inv._profile(conn, product)
                if product in seen:
                    raise ac.ValidationError("Produk dalam permintaan harus unik.")
                seen.add(product)
                quantity = inv.quantity_in_base(conn, product, value.get("quantity"), value.get("unit_name"))
                line = conn.execute(
                    "SELECT id FROM inventory_material_request_lines WHERE request_id=? AND product_id=?",
                    (request_id, product),
                ).fetchone()
                identity = line[0] if line else uid()
                if not line:
                    conn.execute(
                        "INSERT INTO inventory_material_request_lines VALUES(?,?,?,?)",
                        (identity, request_id, product, quantity),
                    )
                row = conn.execute(
                    "SELECT id product_id,name,sku,unit FROM products WHERE id=?", (product,)
                ).fetchone()
                lines.append({**dict(row), "id": identity, "quantity_milli": quantity})
            request["lines"] = lines
            request["tags"] = [
                {"tag_id": identity, "name_snapshot": name}
                for identity, name in inv._tags(conn, data.get("tag_ids"))
            ]
            if before == _signature(request):
                raise ac.ValidationError("Tidak ada perubahan draf.")
        event = _capture(conn, actor, request, action, state, effective, reason)
        ac.remember(conn, actor, "material.workflow", key, payload, event)
        return event


def _signature(request: dict[str, Any]) -> tuple[Any, ...]:
    return (
        request["name"],
        request["warehouse_id"],
        request["description"],
        [(x["product_id"], x["quantity_milli"]) for x in request["lines"]],
        sorted(t["tag_id"] for t in request["tags"]),
    )


def fulfillment_rows(conn: sqlite3.Connection, end: str) -> list[dict[str, Any]]:
    """Request version and net fulfillment at the same effective-date boundary."""
    end = ac.iso_date(end)
    rows = []
    for request in conn.execute(
        "SELECT r.*,w.name warehouse FROM inventory_material_requests r JOIN inventory_warehouses w ON w.id=r.warehouse_id WHERE r.effective_date<=? ORDER BY r.effective_date,r.id",
        (end,),
    ):
        eligible = [e for e in history(conn, request["id"]) if e["effective_date"] <= end]
        event = eligible[-1] if eligible else None
        common = {
            "request_id": request["id"],
            "request": event["snapshot"]["name"] if event else request["name"],
            "warehouse_id": event["warehouse_id"] if event else request["warehouse_id"],
            "warehouse": event["snapshot"]["warehouse"] if event else request["warehouse"],
            "workflow_state": event["state"] if event else "submitted",
            "revision": event["revision"] if event else 0,
        }
        if event:
            lines = [
                {**line["product"], "id": line["line_id"], "quantity_milli": line["quantity_milli"]}
                for line in event["lines"]
            ]
        else:
            lines = [
                dict(line)
                for line in conn.execute(
                    "SELECT l.*,p.name,p.sku,p.unit FROM inventory_material_request_lines l JOIN products p ON p.id=l.product_id WHERE l.request_id=? ORDER BY l.id",
                    (request["id"],),
                )
            ]
        for line in lines:
            issued = conn.execute(
                "SELECT COALESCE(SUM(CASE WHEN EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=o.id AND v.effective_date<=? AND v.state='posted') THEN 0 ELSE l.quantity_milli END),0) FROM inventory_material_issue_lines l JOIN inventory_operations o ON o.id=l.operation_id WHERE l.request_line_id=? AND o.effective_date<=? AND o.state='posted'",
                (end, line["id"], end),
            ).fetchone()[0]
            returned = conn.execute(
                "SELECT COALESCE(SUM(CASE WHEN EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=o.id AND v.effective_date<=? AND v.state='posted') THEN 0 ELSE r.quantity_milli END),0) FROM inventory_material_return_lines r JOIN inventory_material_issue_lines i ON i.id=r.issue_line_id JOIN inventory_operations o ON o.id=r.operation_id WHERE i.request_line_id=? AND o.effective_date<=? AND o.state='posted'",
                (end, line["id"], end),
            ).fetchone()[0]
            net = issued - returned
            remaining = line["quantity_milli"] - net
            rows.append(
                {
                    **common,
                    **line,
                    "issued_milli": net,
                    "remaining_milli": remaining,
                    "active_remaining_milli": remaining if common["workflow_state"] == "submitted" else 0,
                }
            )
    return rows
