"""Atomic goods billing children and DP using the existing trade ledger engine."""

from __future__ import annotations

import hashlib
import sqlite3
from collections import defaultdict
from typing import Any

from . import accounting as ac
from . import (
    combined_billing,
    goods_agreements,
    goods_invoice_policy,
    goods_units,
    trade,
)
from . import (
    goods_allocation as amounts,
)
from . import (
    goods_contracts as model,
)
from .db import audit, now, transaction, uid
from .security import require_role


def _key(identity: str, key: str, purpose: str) -> str:
    return hashlib.sha256((identity + ":" + key + ":" + purpose).encode()).hexdigest()


def _decimal(value: int, scale: int = 100) -> str:
    width = 2 if scale == 100 else 3
    return f"{value // scale}.{value % scale:0{width}d}"


def _stage(conn: sqlite3.Connection, identity: str) -> tuple[dict[str, Any], dict[str, Any]]:
    row = conn.execute("SELECT contract_id FROM goods_stages WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Tahap barang tidak ditemukan pada perusahaan aktif.")
    contract = model.get(conn, row[0])
    goods_agreements.assert_open(conn, contract["id"])
    stage = next(x for x in contract["stages"] if x["id"] == identity)
    if stage["cancelled_date"]:
        raise ac.ValidationError("Tahap sudah dibatalkan.")
    return contract, stage


def state(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    contract = model.get(conn, identity)
    allocations = [
        dict(x)
        for x in conn.execute(
            "SELECT a.* FROM goods_delivery_allocations a JOIN goods_stage_executions e ON e.id=a.execution_id JOIN goods_stages s ON s.id=e.stage_id LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE s.contract_id=? AND v.execution_id IS NULL ORDER BY a.rowid",
            (identity,),
        )
    ]
    deliveries = []
    for row in conn.execute(
        "SELECT l.*,d.number delivery_number,d.effective_date,d.status,d.source_id,k.source_line_id order_line_id FROM trade_lines l JOIN trade_documents d ON d.id=l.trade_document_id JOIN trade_line_links k ON k.target_line_id=l.id WHERE d.kind='delivery' AND d.side='sale' AND d.source_id=? AND d.status='posted' ORDER BY d.effective_date,d.id,l.sequence",
        (contract["order_id"],),
    ):
        item = dict(row)
        item["allocated_quantity_milli"] = sum(
            x["quantity_milli"] for x in allocations if x["delivery_line_id"] == item["id"]
        )
        item["available_quantity_milli"] = item["quantity_milli"] - item["allocated_quantity_milli"]
        deliveries.append(item)
    return {"contract": contract, "allocations": allocations, "deliveries": deliveries}


def preview(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    current = state(conn, identity)
    return {**current, "state_hash": ac.canonical(current)}


def receive_dp(
    conn: sqlite3.Connection, actor: sqlite3.Row, stage_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    model._fields(data, {"date", "amount", "bank_account_id"})
    payload = {"stage_id": stage_id, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.receive_dp", key, payload):
            return old
        contract, stage = _stage(conn, stage_id)
        effective = ac.iso_date(data.get("date"))
        amount = ac.money(data.get("amount"))
        received = conn.execute(
            "SELECT COALESCE(SUM(d.total_minor),0) FROM goods_advances a JOIN trade_documents d ON d.id=a.advance_id WHERE a.stage_id=? AND d.status='posted'",
            (stage_id,),
        ).fetchone()[0]
        if (
            stage["kind"] != "dp"
            or effective < contract["effective_date"]
            or amount > stage["amount_minor"] - received
            or contract["amendment"]
            or goods_agreements.cash_exposure(conn, contract["id"]) + amount
            > goods_agreements.gross(conn, contract["id"])
        ):
            raise ac.ValidationError("Penerimaan bukan rencana DP yang sah atau melebihi sisa.")
        result = trade.create_advance(
            conn,
            actor,
            {
                "side": "sale",
                "source_id": contract["order_id"],
                "contact_id": contract["source"]["contact_id"],
                "date": effective,
                "amount": _decimal(amount),
                "description": contract["number"] + " · " + stage["description"],
                **({"bank_account_id": data["bank_account_id"]} if "bank_account_id" in data else {}),
            },
            _key(stage_id, key, "receive"),
        )
        conn.execute("INSERT INTO goods_advances VALUES(?,?)", (result, stage_id))
        audit(
            conn,
            actor["id"],
            "goods.dp.received",
            "goods_contract",
            contract["id"],
            {"stage_id": stage_id, "advance_id": result},
        )
        ac.remember(conn, actor, "goods.receive_dp", key, payload, result)
        return result


def _selection(
    current: dict[str, Any], requested: Any, effective: str, units: Any = None
) -> tuple[list[tuple[dict[str, Any], amounts.Allocation]], dict[str, Any]]:
    contract = current["contract"]
    if (
        not isinstance(requested, dict)
        or not 1 <= len(requested) <= 50
        or any(not isinstance(x, str) for x in requested)
    ):
        raise ac.ValidationError("Pilih1–50rincian pengiriman untuk ditagih.")
    pool = {x["id"]: x for x in current["deliveries"]}
    if set(requested) - set(pool):
        raise ac.ValidationError("Pengiriman tidak tersedia pada kontrak ini.")
    units = {} if units is None else units
    if not isinstance(units, dict) or set(units) - set(requested):
        raise ac.ValidationError("Satuan harus mengikuti rincian pengiriman terpilih.")
    lines = {x["order_line_id"]: x for x in contract["lines"]}
    parsed = {
        identity: goods_units.resolve(
            lines[pool[identity]["order_line_id"]]["snapshot"], value, units.get(identity)
        )[0]
        for identity, value in requested.items()
    }
    generated = []
    for line in contract["lines"]:
        candidates = [
            x for x in pool.values() if x["order_line_id"] == line["order_line_id"] and x["id"] in parsed
        ]
        chosen = {
            identity: quantity
            for identity, quantity in parsed.items()
            if pool[identity]["order_line_id"] == line["order_line_id"]
        }
        if not chosen:
            continue
        billed = sum(
            x["quantity_milli"] for x in current["allocations"] if x["contract_line_id"] == line["id"]
        )
        basis = amounts.ContractLine(
            line["id"], line["quantity_milli"], line["net_minor"], line["tax_minor"], billed
        )
        source = [
            amounts.DeliveryLine(
                x["id"], line["id"], x["quantity_milli"], x["cost_minor"], x["allocated_quantity_milli"]
            )
            for x in candidates
        ]
        if billed + sum(chosen.values()) > line.get("fulfillment_cap_milli", line["quantity_milli"]):
            raise ac.ValidationError(
                "Qty melampaui batas pemenuhan versi kontrak ini; gunakan kontrak penerus."
            )
        for allocation in amounts.allocate(basis, source, chosen):
            if pool[allocation.delivery_line_id]["effective_date"] > effective:
                raise ac.ValidationError("Tanggal tagihan sebelum pengiriman.")
            generated.append((line, allocation))
    return generated, pool


def quote(conn: sqlite3.Connection, stage_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Read-only allocation preview using the exact posting calculation."""
    contract, stage = _stage(conn, stage_id)
    if stage["kind"] == "dp":
        raise ac.ValidationError("DP tidak mengalokasikan pengiriman.")
    effective = ac.iso_date(data.get("date"))
    ac.assert_open(conn, effective)
    if (
        effective < max(contract["effective_date"], goods_agreements.latest_event_date(conn, contract["id"]))
        or effective > stage["due_date"]
    ):
        raise ac.ValidationError(
            "Tanggal pratinjau sebelum histori agreement atau melewati jatuh tempo tahap."
        )
    current = preview(conn, contract["id"])
    generated, pool = _selection(current, data.get("quantities"), effective, data.get("units"))
    complete = all(
        sum(a["quantity_milli"] for a in current["allocations"] if a["contract_line_id"] == line["id"])
        + sum(a.quantity_milli for item, a in generated if item["id"] == line["id"])
        == line.get("fulfillment_cap_milli", line["quantity_milli"])
        for line in contract["lines"]
    )
    net = sum(a.net_minor for _, a in generated)
    return {
        "state_hash": current["state_hash"],
        "net_minor": net,
        "tax_minor": sum(a.tax_minor for _, a in generated),
        "child_count": len(
            {pool[a.delivery_line_id]["trade_document_id"] for _, a in generated if a.financial_minor}
        ),
        "ready": net == stage["amount_minor"] and (stage["kind"] != "final" or complete),
        "lines": [
            {
                "sku": line["snapshot"]["product"]["sku"],
                "name": line["snapshot"]["product"]["name"],
                "delivery_number": pool[a.delivery_line_id]["delivery_number"],
                "quantity_milli": a.quantity_milli,
                "net_minor": a.net_minor,
                "tax_minor": a.tax_minor,
            }
            for line, a in generated
        ],
    }


def issue(conn: sqlite3.Connection, actor: sqlite3.Row, stage_id: str, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    if not isinstance(data, dict) or set(data) - {
        "date",
        "expected_state_hash",
        "quantities",
        "units",
        "reference",
        "tag_ids",
        "sales_person",
        "custom_fields",
    }:
        raise ac.ValidationError("Field eksekusi barang tidak didukung.")
    payload = {"stage_id": stage_id, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.issue", key, payload):
            return old
        contract, stage = _stage(conn, stage_id)
        current = preview(conn, contract["id"])
        if data.get("expected_state_hash") != current["state_hash"]:
            raise ac.ValidationError("Pemenuhan/rencana berubah; pratinjau ulang sebelum membuat tagihan.")
        if (
            stage["kind"] == "dp"
            or conn.execute("SELECT 1 FROM goods_stage_executions WHERE stage_id=?", (stage_id,)).fetchone()
        ):
            raise ac.ValidationError(
                "DP adalah liability; tahap ini sudah dieksekusi atau bukan tahap earned."
            )
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        latest = conn.execute(
            "SELECT MAX(e.effective_date) FROM goods_stage_executions e JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            (contract["id"],),
        ).fetchone()[0]
        void_latest = conn.execute(
            "SELECT MAX(v.effective_date) FROM goods_execution_voids v JOIN goods_stage_executions e ON e.id=v.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            (contract["id"],),
        ).fetchone()[0]
        if (
            effective < max(contract["effective_date"], latest or "", void_latest or "")
            or effective > stage["due_date"]
        ):
            raise ac.ValidationError(
                "Tanggal harus terbuka, sesudah histori kontrak, dan tidak melewati jatuh tempo tahap."
            )
        generated, pool = _selection(current, data.get("quantities"), effective, data.get("units"))
        if sum(a.net_minor for _, a in generated) != stage["amount_minor"]:
            raise ac.ValidationError(
                "Nilai qty terpilih harus tepat sama dengan rencana bersih tahap; pratinjau qty/nilai sebelum posting."
            )
        if stage["kind"] == "final":
            for line in contract["lines"]:
                prior = sum(
                    a["quantity_milli"] for a in current["allocations"] if a["contract_line_id"] == line["id"]
                )
                selected = sum(
                    a.quantity_milli for item_line, a in generated if item_line["id"] == line["id"]
                )
                if prior + selected != line.get("fulfillment_cap_milli", line["quantity_milli"]):
                    raise ac.ValidationError("Final harus mencakup seluruh sisa kuantitas.")
        execution = uid()
        grouped: dict[str, list[tuple[dict[str, Any], amounts.Allocation]]] = defaultdict(list)
        for line, allocation in generated:
            grouped[pool[allocation.delivery_line_id]["trade_document_id"]].append((line, allocation))
        invoices = []
        # Do not reorder allocation records by document: their per-contract
        # quantity-before order is persisted exactly as generated below.
        invoice_lines: dict[str, str] = {}
        for delivery, rows in grouped.items():
            if not sum(a.financial_minor for _, a in rows):
                continue
            bases = []
            lines = []
            for line, a in rows:
                source = pool[a.delivery_line_id]
                tax = line["snapshot"].get("commerce_policy", {}).get("tax")
                bases.append(
                    goods_invoice_policy.Basis(
                        source["id"],
                        line["product_id"],
                        a.quantity_milli,
                        source["unit_price_minor"],
                        a.net_minor,
                        a.tax_minor,
                        a.attributed_cost_minor,
                        line["snapshot"]["tax_basis_points"],
                        tax,
                    )
                )
                lines.append(
                    {
                        "product_id": line["product_id"],
                        "source_line_id": source["id"],
                        "quantity": _decimal(a.quantity_milli, 1000),
                        "price": _decimal(source["unit_price_minor"]),
                        "tax_rate": _decimal(line["snapshot"]["tax_basis_points"]),
                        "warehouse_id": source["warehouse_id"],
                    }
                )
            with goods_invoice_policy.bound(conn, contract["id"], delivery, tuple(bases)):
                invoice = trade.create_document(
                    conn,
                    actor,
                    {
                        "side": "sale",
                        "kind": "invoice",
                        "source_id": delivery,
                        "date": effective,
                        "due_date": stage["due_date"],
                        "contact_id": contract["source"]["contact_id"],
                        "description": contract["number"] + " · " + stage["description"],
                        "reference": data.get("reference") or contract["number"] + " · alokasi kumulatif",
                        "tag_ids": data.get("tag_ids", contract["source"]["metadata"].get("tag_ids", [])),
                        "sales_person": data.get(
                            "sales_person", contract["source"]["metadata"].get("sales_person", "")
                        ),
                        "custom_fields": data.get("custom_fields", {}),
                        "tax_inclusive": False,
                        "lines": lines,
                    },
                    _key(stage_id, key, delivery),
                )
            invoices.append(invoice)
            actual = trade.get_document(conn, invoice)["lines"]
            for (_, a), raw in zip(rows, actual, strict=True):
                invoice_lines[a.delivery_line_id] = raw["id"]
        group = None
        if len(invoices) > 1:
            group = combined_billing.create_group(
                conn,
                actor,
                {
                    "side": "sale",
                    "date": effective,
                    "due_date": stage["due_date"],
                    "invoice_ids": invoices,
                    "description": contract["number"] + " · " + stage["description"],
                },
                _key(stage_id, key, "group"),
            )
        conn.execute(
            "INSERT INTO goods_stage_executions VALUES(?,?,?,?,?,?,?)",
            (execution, stage_id, effective, group, current["state_hash"], actor["id"], now()),
        )
        for invoice in invoices:
            conn.execute("INSERT INTO goods_stage_invoices VALUES(?,?)", (invoice, execution))
        for line, a in generated:
            allocation_id = uid()
            conn.execute(
                "INSERT INTO goods_delivery_allocations VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    allocation_id,
                    execution,
                    line["id"],
                    a.delivery_line_id,
                    invoice_lines.get(a.delivery_line_id),
                    a.quantity_milli,
                    a.net_minor,
                    a.tax_minor,
                    a.attributed_cost_minor,
                    a.contract_quantity_before,
                    a.delivery_quantity_before,
                ),
            )
            _, unit, numerator, denominator = goods_units.resolve(
                line["snapshot"],
                data["quantities"][a.delivery_line_id],
                (data.get("units") or {}).get(a.delivery_line_id),
            )
            conn.execute(
                "INSERT INTO goods_allocation_inputs VALUES(?,?,?,?,?)",
                (allocation_id, str(data["quantities"][a.delivery_line_id]), unit, numerator, denominator),
            )
        audit(
            conn,
            actor["id"],
            "goods.stage.executed",
            "goods_contract",
            contract["id"],
            {
                "execution_id": execution,
                "stage_id": stage_id,
                "invoice_ids": invoices,
                "zero_financial": not invoices,
            },
        )
        ac.remember(conn, actor, "goods.issue", key, payload, execution)
        return execution


def amounts_q(value: Any) -> int:
    from .inventory import parse_quantity

    return parse_quantity(value)


def apply_dp(
    conn: sqlite3.Connection, actor: sqlite3.Row, contract_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    model._fields(data, {"advance_id", "invoice_id", "date", "amount"})
    payload = {"contract_id": contract_id, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.apply_dp", key, payload):
            return old
        model.get(conn, contract_id)
        goods_agreements.assert_open(conn, contract_id)
        advance_owner = conn.execute(
            "SELECT s.contract_id FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id WHERE a.advance_id=?",
            (data.get("advance_id"),),
        ).fetchone()
        if not advance_owner or goods_agreements.root(conn, advance_owner[0]) != goods_agreements.root(
            conn, contract_id
        ):
            raise ac.ValidationError("DP bukan milik kontrak perusahaan aktif.")
        from .goods_guards import validate_application

        validate_application(conn, str(data.get("advance_id", "")), str(data.get("invoice_id", "")))
        result = trade.apply_advance(conn, actor, data, _key(contract_id, key, "apply"))
        audit(
            conn, actor["id"], "goods.dp.applied", "goods_contract", contract_id, {"application_id": result}
        )
        ac.remember(conn, actor, "goods.apply_dp", key, payload, result)
        return result


def refund_dp(
    conn: sqlite3.Connection, actor: sqlite3.Row, contract_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    model._fields(data, {"advance_id", "date", "amount", "reason", "bank_account_id"})
    payload = {"contract_id": contract_id, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.refund_dp", key, payload):
            return old
        model.get(conn, contract_id)
        goods_agreements.assert_open(conn, contract_id)
        advance_owner = conn.execute(
            "SELECT s.contract_id FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id WHERE a.advance_id=?",
            (data.get("advance_id"),),
        ).fetchone()
        if not advance_owner or goods_agreements.root(conn, advance_owner[0]) != goods_agreements.root(
            conn, contract_id
        ):
            raise ac.ValidationError("DP bukan milik kontrak perusahaan aktif.")
        result = trade.refund_advance(
            conn,
            actor,
            {**data, "reason": ac.text(data.get("reason") or "", "Alasan refund", 500)},
            _key(contract_id, key, "refund"),
        )
        audit(conn, actor["id"], "goods.dp.refunded", "goods_contract", contract_id, {"refund_id": result})
        ac.remember(conn, actor, "goods.refund_dp", key, payload, result)
        return result


def void_execution(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    model._fields(data, {"date", "reason"})
    payload = {"execution_id": identity, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.void_execution", key, payload):
            return old
        row = conn.execute("SELECT * FROM goods_stage_executions WHERE id=?", (identity,)).fetchone()
        if not row:
            raise ac.ValidationError("Eksekusi termin tidak ditemukan.")
        contract, stage = _stage(conn, row["stage_id"])
        latest = conn.execute(
            "SELECT e.id FROM goods_stage_executions e JOIN goods_stages s ON s.id=e.stage_id LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE s.contract_id=? AND v.execution_id IS NULL ORDER BY e.rowid DESC LIMIT 1",
            (contract["id"],),
        ).fetchone()
        if not latest or latest[0] != identity:
            raise ac.ValidationError("Balikkan termin terbaru dahulu agar urutan alokasi tetap utuh.")
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        latest_history = conn.execute(
            "SELECT MAX(e.effective_date) FROM goods_stage_executions e JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            (contract["id"],),
        ).fetchone()[0]
        latest_void = conn.execute(
            "SELECT MAX(v.effective_date) FROM goods_execution_voids v JOIN goods_stage_executions e ON e.id=v.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE s.contract_id=?",
            (contract["id"],),
        ).fetchone()[0]
        group_void = (
            conn.execute(
                "SELECT effective_date FROM billing_group_voids WHERE group_id=?", (row["billing_group_id"],)
            ).fetchone()
            if row["billing_group_id"]
            else None
        )
        if effective < max(
            row["effective_date"],
            latest_history or "",
            latest_void or "",
            group_void[0] if group_void else "",
        ):
            raise ac.ValidationError("Tanggal pembalik sebelum histori eksekusi/pembalik/ringkasan kontrak.")
        reason = ac.text(data.get("reason") or "", "Alasan pembalik", 500)
        conn.execute(
            "INSERT INTO goods_execution_voids VALUES(?,?,?,?,?)",
            (identity, effective, reason, actor["id"], now()),
        )
        for invoice in conn.execute(
            "SELECT invoice_id FROM goods_stage_invoices WHERE execution_id=?", (identity,)
        ).fetchall():
            trade.reverse_document(
                conn,
                actor,
                {"document_id": invoice[0], "date": effective, "reason": reason},
                _key(identity, key, invoice[0]),
            )
        if (
            row["billing_group_id"]
            and not conn.execute(
                "SELECT 1 FROM billing_group_voids WHERE group_id=?", (row["billing_group_id"],)
            ).fetchone()
        ):
            combined_billing.void_group(
                conn,
                actor,
                row["billing_group_id"],
                {"date": effective, "reason": reason},
                _key(identity, key, "statement-void"),
            )
        audit(
            conn,
            actor["id"],
            "goods.execution.voided",
            "goods_contract",
            contract["id"],
            {"execution_id": identity, "stage_id": stage["id"], "reason": reason},
        )
        ac.remember(conn, actor, "goods.void_execution", key, payload, identity)
        return identity


def cancel_stage(
    conn: sqlite3.Connection, actor: sqlite3.Row, stage_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    model._fields(data, {"date", "reason"})
    payload = {"stage_id": stage_id, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.cancel_stage", key, payload):
            return old
        contract, stage = _stage(conn, stage_id)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        latest = contract["effective_date"]
        executed = conn.execute(
            "SELECT e.*,v.effective_date void_date FROM goods_stage_executions e LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE e.stage_id=?",
            (stage_id,),
        ).fetchone()
        if executed:
            if not executed["void_date"]:
                raise ac.ValidationError("Balikkan seluruh eksekusi terlebih dahulu.")
            latest = max(latest, executed["void_date"])
        for advance in conn.execute(
            "SELECT d.* FROM goods_advances a JOIN trade_documents d ON d.id=a.advance_id WHERE a.stage_id=?",
            (stage_id,),
        ):
            latest = max(latest, advance["effective_date"])
            if (
                advance["status"] == "posted"
                and advance["total_minor"] - trade.advance_refunded(conn, advance["id"]) > 0
            ):
                raise ac.ValidationError(
                    "Refund/balikkan seluruh DP terlebih dahulu; rencana tidak dapat ditinggalkan dengan saldo cash."
                )
            history = conn.execute(
                "SELECT MAX(effective_date) FROM trade_documents WHERE source_id=?", (advance["id"],)
            ).fetchone()[0]
            latest = max(latest, history or "")
        if effective < latest:
            raise ac.ValidationError("Tanggal pembatalan sebelum histori tahap.")
        reason = ac.text(data.get("reason") or "", "Alasan pembatalan", 500)
        conn.execute(
            "INSERT INTO goods_stage_cancellations VALUES(?,?,?,?,?)",
            (stage_id, effective, reason, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "goods.stage.cancelled",
            "goods_contract",
            contract["id"],
            {"stage_id": stage_id, "reason": reason},
        )
        ac.remember(conn, actor, "goods.cancel_stage", key, payload, stage_id)
        return stage_id
