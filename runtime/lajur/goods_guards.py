"""Source and settlement guards for goods contracts; no payload bypass flags."""

from __future__ import annotations

import json
import sqlite3
from typing import NamedTuple

from . import goods_agreements
from .accounting import ValidationError
from .goods_allocation import _cumulative


class Boundary(NamedTuple):
    documents: int
    executions: int
    voids: int
    amendments: int
    events: int


def _has(conn: sqlite3.Connection, name: str) -> bool:
    return (
        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
        is not None
    )


def before(conn: sqlite3.Connection) -> Boundary | None:
    if not _has(conn, "goods_contracts"):
        return None
    return Boundary(
        int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM trade_documents").fetchone()[0]),
        int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_stage_executions").fetchone()[0])
        if _has(conn, "goods_stage_executions")
        else 0,
        int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_execution_voids").fetchone()[0])
        if _has(conn, "goods_execution_voids")
        else 0,
        int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_amendments").fetchone()[0])
        if _has(conn, "goods_amendments")
        else 0,
        int(conn.execute("SELECT COALESCE(MAX(rowid),0) FROM goods_agreement_events").fetchone()[0])
        if _has(conn, "goods_agreement_events")
        else 0,
    )


def assert_order_unbound(conn: sqlite3.Connection, identity: str) -> None:
    if (
        _has(conn, "goods_contracts")
        and conn.execute("SELECT 1 FROM goods_contracts WHERE order_id=?", (identity,)).fetchone()
    ):
        raise ValidationError(
            "Order sumber kontrak barang tidak dapat dikoreksi/dibatalkan melalui alur umum; gunakan lifecycle kontrak."
        )


def validate_application(conn: sqlite3.Connection, advance: str, invoice: str) -> None:
    if not _has(conn, "goods_advances"):
        return
    parent = conn.execute(
        "SELECT s.contract_id FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id WHERE a.advance_id=?",
        (advance,),
    ).fetchone()
    invoice_owner = conn.execute(
        "SELECT s.contract_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE i.invoice_id=?",
        (invoice,),
    ).fetchone()
    if parent and (
        not invoice_owner
        or goods_agreements.root(conn, parent[0]) != goods_agreements.root(conn, invoice_owner[0])
    ):
        raise ValidationError("DP kontrak barang hanya dapat dialokasikan pada agreement yang sama.")


def validate_reversal(conn: sqlite3.Connection, document: str) -> None:
    if not _has(conn, "goods_stage_invoices"):
        return
    if conn.execute(
        "SELECT 1 FROM trade_documents d JOIN goods_advances a ON a.advance_id=d.source_id JOIN goods_stage_cancellations c ON c.stage_id=a.stage_id WHERE d.id=?",
        (document,),
    ).fetchone():
        raise ValidationError(
            "Refund DP dari rencana yang sudah dibatalkan tidak dapat dibalik; gunakan rencana pengganti agar saldo tidak hidup di tahap terminal."
        )
    if conn.execute(
        "SELECT 1 FROM goods_stage_invoices i LEFT JOIN goods_execution_voids v ON v.execution_id=i.execution_id WHERE i.invoice_id=? AND v.execution_id IS NULL",
        (document,),
    ).fetchone():
        raise ValidationError(
            "Balikkan seluruh termin barang melalui lifecycle kontrak, bukan satu invoice anak."
        )
    if conn.execute(
        "SELECT 1 FROM goods_delivery_allocations a JOIN trade_lines l ON l.id=a.delivery_line_id LEFT JOIN goods_execution_voids v ON v.execution_id=a.execution_id WHERE l.trade_document_id=? AND a.invoice_line_id IS NULL AND v.execution_id IS NULL",
        (document,),
    ).fetchone():
        raise ValidationError(
            "Pengiriman memiliki pemenuhan kontrak tanpa tagihan tambahan; balikkan termin terlebih dahulu."
        )


def _verify_contract(conn: sqlite3.Connection, identity: str) -> None:
    lines = {
        x["id"]: dict(x)
        for x in conn.execute("SELECT * FROM goods_contract_lines WHERE contract_id=?", (identity,))
    }
    quantity = {key: 0 for key in lines}
    delivery_quantity: dict[str, int] = {}
    for execution in conn.execute(
        "SELECT e.*,s.kind,s.amount_minor,s.due_date,s.cancelled_date FROM (SELECT s.*,c.effective_date cancelled_date FROM goods_stages s LEFT JOIN goods_stage_cancellations c ON c.stage_id=s.id) s JOIN goods_stage_executions e ON e.stage_id=s.id WHERE s.contract_id=? ORDER BY e.rowid",
        (identity,),
    ):
        void = conn.execute(
            "SELECT 1 FROM goods_execution_voids WHERE execution_id=?", (execution["id"],)
        ).fetchone()
        children = list(
            conn.execute(
                "SELECT d.status FROM goods_stage_invoices i JOIN trade_documents d ON d.id=i.invoice_id WHERE i.execution_id=?",
                (execution["id"],),
            )
        )
        if void:
            if any(x[0] != "void" for x in children):
                raise ValidationError("Pembalik termin harus mencakup semua invoice anak.")
            continue
        if (
            execution["kind"] == "dp"
            or execution["cancelled_date"]
            or execution["effective_date"] > execution["due_date"]
            or any(x[0] != "posted" for x in children)
        ):
            raise ValidationError("Status atau tanggal eksekusi termin tidak konsisten.")
        total = 0
        count = 0
        for allocation in conn.execute(
            "SELECT * FROM goods_delivery_allocations WHERE execution_id=? ORDER BY rowid", (execution["id"],)
        ):
            count += 1
            line = lines.get(allocation["contract_line_id"])
            delivery = conn.execute(
                "SELECT l.*,d.source_id,d.status,d.kind,d.effective_date FROM trade_lines l JOIN trade_documents d ON d.id=l.trade_document_id WHERE l.id=?",
                (allocation["delivery_line_id"],),
            ).fetchone()
            order = conn.execute("SELECT order_id FROM goods_contracts WHERE id=?", (identity,)).fetchone()[0]
            if (
                not line
                or not delivery
                or delivery["source_id"] != order
                or delivery["kind"] != "delivery"
                or delivery["status"] != "posted"
                or delivery["effective_date"] > execution["effective_date"]
                or delivery["product_id"] != line["product_id"]
                or not conn.execute(
                    "SELECT 1 FROM trade_line_links WHERE target_line_id=? AND source_line_id=?",
                    (delivery["id"], line["order_line_id"]),
                ).fetchone()
            ):
                raise ValidationError("Alokasi bukan dari pengiriman/order kontrak yang sah.")
            q = allocation["quantity_milli"]
            from .goods_units import resolve

            entered = conn.execute(
                "SELECT * FROM goods_allocation_inputs WHERE allocation_id=?", (allocation["id"],)
            ).fetchone()
            if not entered or resolve(
                json.loads(line["snapshot_json"]), entered["input_quantity"], entered["input_unit"]
            ) != (q, entered["input_unit"], entered["numerator"], entered["denominator"]):
                raise ValidationError("Input/satuan alokasi tidak mempertahankan snapshot kontrak.")
            old = quantity[line["id"]]
            old_delivery = delivery_quantity.get(delivery["id"], 0)
            if (
                allocation["contract_quantity_before"] != old
                or allocation["delivery_quantity_before"] != old_delivery
                or old + q > goods_agreements.cap(conn, line)
                or old_delivery + q > delivery["quantity_milli"]
            ):
                raise ValidationError("Kuantitas/batas atau urutan alokasi kontrak berubah.")
            expected = (
                _cumulative(line["net_minor"], old + q, line["quantity_milli"])
                - _cumulative(line["net_minor"], old, line["quantity_milli"]),
                _cumulative(line["tax_minor"], old + q, line["quantity_milli"])
                - _cumulative(line["tax_minor"], old, line["quantity_milli"]),
                _cumulative(delivery["cost_minor"], old_delivery + q, delivery["quantity_milli"])
                - _cumulative(delivery["cost_minor"], old_delivery, delivery["quantity_milli"]),
            )
            if expected != (allocation["net_minor"], allocation["tax_minor"], allocation["cost_minor"]):
                raise ValidationError("Nilai/pajak/biaya alokasi tidak mempertahankan cap sumber.")
            if allocation["invoice_line_id"]:
                actual = conn.execute(
                    "SELECT l.* FROM trade_lines l JOIN goods_stage_invoices i ON i.invoice_id=l.trade_document_id WHERE l.id=? AND i.execution_id=?",
                    (allocation["invoice_line_id"], execution["id"]),
                ).fetchone()
                if (
                    not actual
                    or (
                        actual["quantity_milli"],
                        actual["net_minor"],
                        actual["tax_minor"],
                        actual["cost_minor"],
                    )
                    != (q, *expected)
                    or not conn.execute(
                        "SELECT 1 FROM trade_line_links WHERE source_line_id=? AND target_line_id=? AND quantity_milli=?",
                        (delivery["id"], actual["id"], q),
                    ).fetchone()
                ):
                    raise ValidationError("Invoice anak tidak cocok dengan alokasi sumber.")
            elif allocation["net_minor"] or allocation["tax_minor"]:
                raise ValidationError("Pemenuhan nonposting hanya untuk nilai finansial nol.")
            quantity[line["id"]] = old + q
            delivery_quantity[delivery["id"]] = old_delivery + q
            total += allocation["net_minor"]
        if not count or total != execution["amount_minor"]:
            raise ValidationError("Eksekusi harus tepat sama dengan nilai rencana tahap.")
        if execution["kind"] == "final" and any(
            quantity[key] != goods_agreements.cap(conn, line) for key, line in lines.items()
        ):
            raise ValidationError("Final harus menyelesaikan seluruh kuantitas kontrak.")


def guard_commit(conn: sqlite3.Connection, boundary: Boundary | None) -> None:
    if boundary is None or not conn.execute("SELECT 1 FROM goods_contracts LIMIT 1").fetchone():
        return
    enabled = _has(conn, "goods_stage_executions")
    contracts: set[str] = set()
    for document in conn.execute(
        "SELECT id,source_id,kind FROM trade_documents WHERE rowid>? AND kind IN('invoice','advance') AND side='sale'",
        (boundary.documents,),
    ):
        source = (
            conn.execute(
                "SELECT id,kind,source_id FROM trade_documents WHERE id=?", (document["source_id"],)
            ).fetchone()
            if document["source_id"]
            else None
        )
        order = (
            source["id"]
            if source and source["kind"] == "order"
            else source["source_id"]
            if source and source["kind"] == "delivery"
            else None
        )
        parent = (
            conn.execute("SELECT id FROM goods_contracts WHERE order_id=?", (order,)).fetchone()
            if order
            else None
        )
        if not parent:
            continue
        contracts.add(parent[0])
        if not enabled:
            raise ValidationError("Factory termin barang belum diaktifkan.")
        if document["kind"] == "invoice":
            link = conn.execute(
                "SELECT s.contract_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE i.invoice_id=?",
                (document["id"],),
            ).fetchone()
            if not link or link[0] != parent[0] or source is None or source["kind"] != "delivery":
                raise ValidationError("Invoice kontrak barang harus melalui factory alokasi sumber.")
        else:
            stage = conn.execute(
                "SELECT s.* FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id LEFT JOIN goods_stage_cancellations c ON c.stage_id=s.id WHERE a.advance_id=? AND c.stage_id IS NULL",
                (document["id"],),
            ).fetchone()
            if not stage or stage["kind"] != "dp" or stage["contract_id"] != parent[0]:
                raise ValidationError("DP sumber kontrak harus terikat rencana DP yang sah.")
            received = conn.execute(
                "SELECT COALESCE(SUM(d.total_minor),0) FROM goods_advances a JOIN trade_documents d ON d.id=a.advance_id WHERE a.stage_id=? AND d.status='posted'",
                (stage["id"],),
            ).fetchone()[0]
            if received > stage["amount_minor"]:
                raise ValidationError("Penerimaan DP melampaui rencana.")
    if enabled:
        for row in conn.execute(
            "SELECT s.contract_id FROM goods_stage_executions e JOIN goods_stages s ON s.id=e.stage_id WHERE e.rowid>? UNION SELECT s.contract_id FROM goods_execution_voids v JOIN goods_stage_executions e ON e.id=v.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE v.rowid>?",
            (boundary.executions, boundary.voids),
        ):
            contracts.add(row[0])
    for row in conn.execute(
        "SELECT id,effective_date FROM trade_documents WHERE rowid>?", (boundary.documents,)
    ):
        related = _document_contracts(conn, row["id"])
        for contract in related:
            if row["effective_date"] < goods_agreements.latest_event_date(conn, contract):
                raise ValidationError("Tanggal dokumen sebelum revisi/penutupan/reopen agreement terkait.")
        contracts.update(related)
    for identity in contracts:
        goods_agreements.assert_open(conn, identity)
    if _has(conn, "goods_amendments"):
        contracts.update(
            x[0]
            for x in conn.execute(
                "SELECT parent_contract_id FROM goods_amendments WHERE rowid>?", (boundary.amendments,)
            )
        )
    if _has(conn, "goods_agreement_events"):
        for event in conn.execute(
            "SELECT root_contract_id FROM goods_agreement_events WHERE rowid>?", (boundary.events,)
        ):
            contracts.update(goods_agreements.nodes(conn, event[0]))
    for identity in contracts:
        for raw in conn.execute("SELECT * FROM goods_contract_lines WHERE contract_id=?", (identity,)):
            line = dict(raw)
            if not 0 <= goods_agreements.cap(conn, line) <= line["quantity_milli"]:
                raise ValidationError("Batas versi tidak boleh melebihi quantity original.")
            total = conn.execute(
                "SELECT COALESCE(SUM(l.quantity_milli),0) FROM trade_line_links k JOIN trade_lines l ON l.id=k.target_line_id JOIN trade_documents d ON d.id=l.trade_document_id WHERE k.source_line_id=? AND d.kind='delivery' AND d.status='posted'",
                (line["order_line_id"],),
            ).fetchone()[0]
            if total > goods_agreements.cap(conn, line):
                raise ValidationError("Pengiriman melampaui batas versi kontrak; gunakan order penerus.")
        if goods_agreements.cash_exposure(conn, identity) > goods_agreements.gross(conn, identity):
            raise ValidationError("Cash DP neto melampaui plafon agreement; refund diperlukan dahulu.")
        _verify_contract(conn, identity)


def _document_contracts(conn: sqlite3.Connection, identity: str) -> set[str]:
    result: set[str] = set()
    pending, seen = [identity], set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        result.update(
            x[0]
            for x in conn.execute(
                "SELECT id FROM goods_contracts WHERE order_id=? UNION SELECT s.contract_id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id WHERE i.invoice_id=? UNION SELECT s.contract_id FROM goods_advances a JOIN goods_stages s ON s.id=a.stage_id WHERE a.advance_id=?",
                (current, current, current),
            )
        )
        row = conn.execute("SELECT source_id FROM trade_documents WHERE id=?", (current,)).fetchone()
        if row and row[0]:
            pending.append(row[0])
        pending.extend(
            x[0]
            for x in conn.execute(
                "SELECT invoice_id FROM trade_allocations WHERE payment_id=? UNION SELECT advance_id FROM trade_advance_applications WHERE document_id=? UNION SELECT invoice_id FROM trade_advance_applications WHERE document_id=?",
                (current, current, current),
            )
        )
    return result
