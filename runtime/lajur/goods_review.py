"""Stable source identities for human approval, captured inside the rollback probe."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import goods_contracts


def snapshot(conn: sqlite3.Connection, path: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    pieces = path.strip("/").split("/")
    if len(pieces) != 3 or pieces[0] not in {"goods-stages", "goods-executions"}:
        return None
    stage = conn.execute(
        "SELECT s.* FROM goods_stages s WHERE s.id=?"
        if pieces[0] == "goods-stages"
        else "SELECT s.* FROM goods_stages s JOIN goods_stage_executions e ON e.stage_id=s.id WHERE e.id=?",
        (pieces[1],),
    ).fetchone()
    if not stage:
        return None
    contract = goods_contracts.get(conn, stage["contract_id"])
    result = {
        "number": contract["number"],
        "order_number": contract["source"]["number"],
        "contact_name": contract["source"]["contact_name"],
        "description": stage["description"],
        "kind": stage["kind"],
        "planned_minor": stage["amount_minor"],
        "due_date": stage["due_date"],
        "allocations": [],
    }
    if pieces[0] == "goods-stages" and pieces[2] == "issue":
        keys = fields.get("key", [])
        if isinstance(keys, list) and len(keys) == 1:
            row = conn.execute(
                "SELECT result_id FROM idempotency_keys WHERE key=? AND action='goods.issue'", (keys[0],)
            ).fetchone()
            if row:
                result["allocations"] = [
                    {
                        "delivery_number": item["delivery_number"],
                        "sku": item["snapshot"]["product"]["sku"],
                        "name": item["snapshot"]["product"]["name"],
                        "unit": item["snapshot"]["product"]["unit"],
                        "input_quantity": item["input_quantity"],
                        "input_unit": item["input_unit"],
                        "quantity_milli": item["quantity_milli"],
                        "net_minor": item["net_minor"],
                        "tax_minor": item["tax_minor"],
                    }
                    for item in _allocations(conn, row[0])
                ]
    return result


def _allocations(conn: sqlite3.Connection, execution_id: str) -> list[dict[str, Any]]:
    import json

    return [
        {**dict(x), "snapshot": json.loads(x["snapshot_json"])}
        for x in conn.execute(
            "SELECT a.*,i.input_quantity,i.input_unit,c.snapshot_json,d.number delivery_number FROM goods_delivery_allocations a JOIN goods_allocation_inputs i ON i.allocation_id=a.id JOIN goods_contract_lines c ON c.id=a.contract_line_id JOIN trade_lines l ON l.id=a.delivery_line_id JOIN trade_documents d ON d.id=l.trade_document_id WHERE a.execution_id=? ORDER BY a.rowid",
            (execution_id,),
        )
    ]
