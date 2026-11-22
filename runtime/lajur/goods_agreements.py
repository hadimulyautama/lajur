"""Immutable agreement topology and effective caps; original rounding bases stay intact."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from .goods_allocation import _cumulative


def root(conn: sqlite3.Connection, identity: str) -> str:
    if not conn.execute("SELECT 1 FROM goods_contracts WHERE id=?", (identity,)).fetchone():
        raise ac.ValidationError("Agreement tidak ditemukan pada perusahaan aktif.")
    visited = set()
    while True:
        if identity in visited:
            raise ac.ValidationError("Relasi agreement bersiklus.")
        visited.add(identity)
        row = conn.execute(
            "SELECT parent_contract_id FROM goods_amendments WHERE successor_contract_id=?", (identity,)
        ).fetchone()
        if not row:
            return identity
        identity = row[0]


def nodes(conn: sqlite3.Connection, identity: str) -> list[str]:
    current: str | None = root(conn, identity)
    result: list[str] = []
    while current:
        if current in result:
            raise ac.ValidationError("Relasi agreement bersiklus.")
        result.append(current)
        row = conn.execute(
            "SELECT successor_contract_id FROM goods_amendments WHERE parent_contract_id=?", (current,)
        ).fetchone()
        current = row[0] if row else None
    return result


def status(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM goods_agreement_events WHERE root_contract_id=? ORDER BY sequence DESC LIMIT 1",
        (root(conn, identity),),
    ).fetchone()
    return dict(row) if row else {"kind": "reopen", "sequence": 0, "effective_date": "", "reason": ""}


def assert_open(conn: sqlite3.Connection, identity: str) -> None:
    if status(conn, identity)["kind"] != "reopen":
        raise ac.ValidationError(
            "Agreement telah ditutup; buka kembali secara auditabel sebelum tindakan baru."
        )


def cap(conn: sqlite3.Connection, line: dict[str, Any]) -> int:
    row = conn.execute(
        "SELECT quantity_milli FROM goods_fulfillment_limits WHERE contract_line_id=? ORDER BY rowid DESC LIMIT 1",
        (line["id"],),
    ).fetchone()
    return row[0] if row else line["quantity_milli"]


def gross(conn: sqlite3.Connection, identity: str) -> int:
    total = 0
    for contract in nodes(conn, identity):
        for raw in conn.execute("SELECT * FROM goods_contract_lines WHERE contract_id=?", (contract,)):
            line = dict(raw)
            quantity = cap(conn, line)
            total += _cumulative(line["net_minor"], quantity, line["quantity_milli"]) + _cumulative(
                line["tax_minor"], quantity, line["quantity_milli"]
            )
    return total


def advances(conn: sqlite3.Connection, identity: str) -> list[dict[str, Any]]:
    from .trade import advance_refunded

    result = []
    for contract in nodes(conn, identity):
        for raw in conn.execute(
            "SELECT d.* FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id JOIN trade_documents d ON d.id=a.advance_id WHERE s.contract_id=? ORDER BY d.created_at,d.id",
            (contract,),
        ):
            item = dict(raw)
            item["refunded_minor"] = advance_refunded(conn, item["id"])
            item["used_minor"] = conn.execute(
                "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
                (item["id"],),
            ).fetchone()[0]
            item["available_minor"] = (
                max(0, item["total_minor"] - item["refunded_minor"] - item["used_minor"])
                if item["status"] == "posted"
                else 0
            )
            item["contract_id"] = contract
            result.append(item)
    return result


def received(conn: sqlite3.Connection, identity: str) -> int:
    return sum(
        x["total_minor"] - x["refunded_minor"] for x in advances(conn, identity) if x["status"] == "posted"
    )


def documents(conn: sqlite3.Connection, identity: str) -> set[str]:
    result = set()
    for contract in nodes(conn, identity):
        result.add(conn.execute("SELECT order_id FROM goods_contracts WHERE id=?", (contract,)).fetchone()[0])
        result.update(
            x[0]
            for x in conn.execute(
                "SELECT i.invoice_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
                (contract,),
            )
        )
    result.update(x["id"] for x in advances(conn, identity))
    pending, related = list(result), set()
    while pending:
        document = pending.pop()
        if document in related:
            continue
        related.add(document)
        pending.extend(
            x[0]
            for x in conn.execute(
                "SELECT id FROM trade_documents WHERE source_id=? UNION SELECT document_id FROM trade_advance_applications WHERE advance_id=? OR invoice_id=? UNION SELECT payment_id FROM trade_allocations WHERE invoice_id=?",
                (document, document, document, document),
            )
        )
    return related


def latest_date(conn: sqlite3.Connection, identity: str) -> str:
    latest = ""
    for document in documents(conn, identity):
        row = conn.execute("SELECT effective_date FROM trade_documents WHERE id=?", (document,)).fetchone()
        if row:
            latest = max(latest, row[0])
    for contract in nodes(conn, identity):
        for query in [
            "SELECT MAX(effective_date) FROM goods_amendments WHERE parent_contract_id=?",
            "SELECT MAX(v.effective_date) FROM goods_execution_voids v JOIN goods_stage_executions e ON e.id=v.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            "SELECT MAX(c.effective_date) FROM goods_stage_cancellations c JOIN goods_stages s ON s.id=c.stage_id WHERE s.contract_id=?",
        ]:
            row = conn.execute(query, (contract,)).fetchone()
            latest = max(latest, row[0] or "")
    return max(latest, status(conn, identity)["effective_date"])


def cash_exposure(conn: sqlite3.Connection, identity: str) -> int:
    total = received(conn, identity)
    for contract in nodes(conn, identity):
        for row in conn.execute(
            "SELECT i.invoice_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            (contract,),
        ):
            total += conn.execute(
                "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_allocations a JOIN trade_documents d ON d.id=a.payment_id WHERE a.invoice_id=? AND d.status='posted'",
                (row[0],),
            ).fetchone()[0]
            total -= conn.execute(
                "SELECT COALESCE(SUM(r.amount_minor),0) FROM trade_refunds r JOIN trade_documents d ON d.id=r.refund_id WHERE r.invoice_id=? AND d.status='posted'",
                (row[0],),
            ).fetchone()[0]
    return total


def planned_dp(conn: sqlite3.Connection, identity: str) -> int:
    total = 0
    for contract in nodes(conn, identity):
        amended = conn.execute(
            "SELECT 1 FROM goods_amendments WHERE parent_contract_id=?", (contract,)
        ).fetchone()
        if amended:
            total += sum(
                x["total_minor"] - x["refunded_minor"]
                for x in advances(conn, identity)
                if x["contract_id"] == contract and x["status"] == "posted"
            )
        else:
            total += conn.execute(
                "SELECT COALESCE(SUM(s.amount_minor),0) FROM goods_stages s LEFT JOIN goods_stage_cancellations c ON c.stage_id=s.id WHERE s.contract_id=? AND s.kind='dp' AND c.stage_id IS NULL",
                (contract,),
            ).fetchone()[0]
    return total


def latest_event_date(conn: sqlite3.Connection, identity: str) -> str:
    latest = status(conn, identity)["effective_date"]
    for contract in nodes(conn, identity):
        row = conn.execute(
            "SELECT MAX(effective_date) FROM goods_amendments WHERE parent_contract_id=?", (contract,)
        ).fetchone()
        latest = max(latest, row[0] or "")
    return latest
