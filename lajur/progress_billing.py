"""Original fixed-fee service contracts: separate advances and earned invoices.

No revenue at contract/planning/DP. Stage tax is cumulative half-up, so a fully
billed contract reconciles to one rounded tax amount. Imported history is never
replayed. All mutation services are company-bound, atomic and idempotent.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import configuration, contract_amendments, document_snapshots, progress_lines, trade
from .db import audit, now, transaction, uid
from .security import require_role


def _decimal(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def _fields(data: dict[str, Any], allowed: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Field kontrak tidak didukung; perusahaan berasal dari sesi aktif.")


def _key(identity: str, key: str) -> str:
    return hashlib.sha256((identity + ":" + key).encode()).hexdigest()


def get_contract(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM progress_contracts WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Kontrak tidak ditemukan pada perusahaan aktif.")
    result = dict(row)
    result["snapshot"] = json.loads(row["snapshot_json"])
    result["gross_minor"] = row["net_minor"] + trade._round(row["net_minor"] * row["tax_basis_points"], 10000)
    stages = []
    for raw in conn.execute(
        "SELECT s.*,v.effective_date void_date FROM progress_stages s LEFT JOIN progress_stage_voids v ON v.stage_id=s.id WHERE s.contract_id=? ORDER BY s.sequence",
        (identity,),
    ):
        stage = dict(raw)
        invoice = conn.execute(
            "SELECT d.* FROM progress_issues i JOIN trade_documents d ON d.id=i.invoice_id WHERE i.stage_id=?",
            (stage["id"],),
        ).fetchone()
        stage["invoice"] = dict(invoice) if invoice else None
        stage["advances"] = []
        for advance in conn.execute(
            "SELECT d.* FROM progress_advances a JOIN trade_documents d ON d.id=a.advance_id WHERE a.stage_id=? ORDER BY d.effective_date,d.id",
            (stage["id"],),
        ):
            entry = dict(advance)
            used = conn.execute(
                "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
                (entry["id"],),
            ).fetchone()[0]
            entry["used_minor"] = used
            entry["refunded_minor"] = trade.advance_refunded(conn, entry["id"])
            entry["available_minor"] = (
                entry["total_minor"] - used - entry["refunded_minor"] if entry["status"] == "posted" else 0
            )
            stage["advances"].append(entry)
        stage["received_minor"] = sum(a["total_minor"] for a in stage["advances"] if a["status"] == "posted")
        stage["status"] = (
            "cancelled"
            if stage["void_date"]
            else "reversed"
            if invoice and invoice["status"] == "void"
            else "invoiced"
            if invoice
            else "received"
            if stage["received_minor"] >= stage["amount_minor"]
            else "partial_dp"
            if stage["received_minor"]
            else "planned"
        )
        stage["open_minor"] = trade.open_amount(conn, invoice["id"]) if invoice else 0
        stages.append(stage)
    result["stages"] = stages
    result["planned_net_minor"] = sum(
        s["amount_minor"] for s in stages if s["kind"] != "dp" and not s["void_date"]
    )
    result["earned_net_minor"] = sum(
        s["invoice"]["subtotal_minor"] for s in stages if s["invoice"] and s["invoice"]["status"] == "posted"
    )
    result["earned_tax_minor"] = sum(
        s["invoice"]["tax_minor"] for s in stages if s["invoice"] and s["invoice"]["status"] == "posted"
    )
    result["remaining_plan_minor"] = result["net_minor"] - result["planned_net_minor"]
    result["advance_available_minor"] = sum(a["available_minor"] for s in stages for a in s["advances"])
    result["amendments"] = contract_amendments.history(conn, identity)
    result["revision"] = result["amendments"][-1]["revision"] if result["amendments"] else 0
    result["amendment_id"] = result["amendments"][-1]["id"] if result["amendments"] else None
    result["latest_amendment_date"] = (
        result["amendments"][-1]["effective_date"] if result["amendments"] else result["effective_date"]
    )
    revision_map = {
        row["stage_id"]: row["revision"]
        for row in conn.execute(
            "SELECT s.stage_id,COALESCE(a.revision,0) revision FROM stage_contract_revisions s LEFT JOIN contract_amendments a ON a.id=s.amendment_id JOIN progress_stages p ON p.id=s.stage_id WHERE p.contract_id=?",
            (identity,),
        )
    }
    for stage in result["stages"]:
        stage["contract_revision"] = revision_map.get(stage["id"], 0)
    progress_lines.enrich(conn, result)
    result["original_net_minor"] = result["net_minor"]
    result["original_gross_minor"] = sum(
        line["original_net_minor"] + progress_lines.tax_total(line, line["original_net_minor"])
        for line in result["lines"]
        if line["introduced_revision"] == 0
    )
    result["net_minor"] = sum(line["net_minor"] for line in result["lines"])
    result["remaining_plan_minor"] = result["net_minor"] - result["planned_net_minor"]
    result["status"] = "fully_invoiced" if result["earned_net_minor"] == result["net_minor"] else "open"
    return result


def create_contract(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(
        data, {"date", "contact_id", "product_id", "amount", "tax_rate", "description", "lines", "tax_id"}
    )
    with transaction(conn):
        if previous := ac.replay(conn, actor, "progress.contract", key, data):
            return previous
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        contact = trade._contact(conn, data.get("contact_id"), "sale")
        lines = progress_lines.parse(conn, data)
        product = lines[0]["snapshot"]
        amount = sum(line["net_minor"] for line in lines)
        rate = lines[0]["tax_basis_points"]
        identity = uid()
        snapshot = {
            "company": document_snapshots.current_company(conn),
            "contact": dict(contact),
            "product": dict(product),
            "revenue_account_id": product["revenue_account_id"],
            "tax_account_id": lines[0]["tax_account_id"],
            "policy": "fixed_service_fee_earned_invoice_cumulative_tax_dp_liability",
        }
        conn.execute(
            "INSERT INTO progress_contracts VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                configuration.next_document_number(conn, "progress_contract", "KON"),
                effective,
                contact["id"],
                product["id"],
                amount,
                rate,
                ac.text(data.get("description"), "Nama kontrak", 500),
                json.dumps(snapshot, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        progress_lines.insert(conn, identity, lines)
        audit(
            conn,
            actor["id"],
            "progress.contract.created",
            "progress_contract",
            identity,
            {"net_minor": amount, "tax_basis_points": rate, "posting": False},
        )
        ac.remember(conn, actor, "progress.contract", key, data, identity)
        return identity


def add_stage(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"kind", "amount", "due_date", "description", "lines"})
    payload = {"contract_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "progress.stage", key, payload):
            return previous
        contract = get_contract(conn, identity)
        progress_lines.materialize_legacy(conn, actor, contract)
        kind = data.get("kind")
        if kind not in {"dp", "progress", "final"}:
            raise ac.ValidationError("Pilih tahap DP, progres, atau final.")
        due = ac.iso_date(data.get("due_date"))
        ac.assert_open(conn, due)
        if due < contract["latest_amendment_date"] or contract["status"] == "fully_invoiced":
            raise ac.ValidationError("Tanggal tahap sebelum kontrak atau kontrak sudah seluruhnya ditagih.")
        active = [s for s in contract["stages"] if not s["void_date"]]
        if kind != "dp" and any(
            s["kind"] == "final" and s["contract_revision"] == contract["revision"] for s in active
        ):
            raise ac.ValidationError(
                "Tahap final sudah direncanakan; batalkan final yang belum aktif sebelum mengganti rencana."
            )
        amount = contract["remaining_plan_minor"] if kind == "final" else ac.money(data.get("amount"))
        if (
            amount <= 0
            or (kind != "dp" and amount > contract["remaining_plan_minor"])
            or (
                kind == "dp"
                and amount + sum(s["amount_minor"] for s in active if s["kind"] == "dp")
                > contract["gross_minor"]
            )
        ):
            raise ac.ValidationError(
                "Rencana tahap melebihi batas kontrak atau tidak mempunyai sisa. Final otomatis memakai sisa nilai bersih."
            )
        allocations = progress_lines.allocate(contract, kind, amount, data)
        result = uid()
        sequence = max([0, *[s["sequence"] for s in contract["stages"]]]) + 1
        conn.execute(
            "INSERT INTO progress_stages VALUES(?,?,?,?,?,?,?,?,?)",
            (
                result,
                identity,
                sequence,
                kind,
                amount,
                due,
                ac.text(data.get("description") or kind, "Nama tahap", 300),
                actor["id"],
                now(),
            ),
        )
        conn.execute("INSERT INTO stage_contract_revisions VALUES(?,?)", (result, contract["amendment_id"]))
        for allocation in allocations:
            conn.execute(
                "INSERT INTO progress_stage_lines VALUES(?,?,?)",
                (result, allocation["line_id"], allocation["amount_minor"]),
            )
        audit(
            conn,
            actor["id"],
            "progress.stage.planned",
            "progress_contract",
            identity,
            {"stage_id": result, "kind": kind, "amount_minor": amount, "posting": False},
        )
        ac.remember(conn, actor, "progress.stage", key, payload, result)
        return result


def _stage(conn: sqlite3.Connection, identity: str) -> tuple[dict[str, Any], dict[str, Any]]:
    row = conn.execute("SELECT contract_id FROM progress_stages WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Tahap tidak ditemukan pada perusahaan aktif.")
    contract = get_contract(conn, row[0])
    stage = next(s for s in contract["stages"] if s["id"] == identity)
    if stage["void_date"]:
        raise ac.ValidationError("Tahap sudah dibatalkan.")
    return contract, stage


def issue_stage(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"date", "reference", "tag_ids", "sales_person", "custom_fields"})
    payload = {"stage_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "progress.issue", key, payload):
            return previous
        contract, stage = _stage(conn, identity)
        progress_lines.materialize_legacy(conn, actor, contract)
        if stage["kind"] == "dp" or stage["invoice"]:
            raise ac.ValidationError(
                "DP diterima sebagai liabilitas; invoice tahap ini sudah dibuat atau harus dibatalkan sebelum pengganti."
            )
        prior = [
            s
            for s in contract["stages"]
            if s["kind"] != "dp" and not s["void_date"] and s["sequence"] < stage["sequence"]
        ]
        if any(not s["invoice"] or s["invoice"]["status"] != "posted" for s in prior):
            raise ac.ValidationError("Terbitkan tahap earned sebelumnya terlebih dahulu.")
        effective = ac.iso_date(data.get("date"))
        historical_dates = [contract["effective_date"], contract["latest_amendment_date"]]
        for previous_stage in contract["stages"]:
            if previous_stage["void_date"]:
                historical_dates.append(previous_stage["void_date"])
            if previous_stage["invoice"]:
                historical_dates.append(previous_stage["invoice"]["effective_date"])
                reversal = conn.execute(
                    "SELECT effective_date FROM trade_documents WHERE id=?",
                    (previous_stage["invoice"]["reversed_by"],),
                ).fetchone()
                if reversal:
                    historical_dates.append(reversal[0])
        latest = max(
            [
                *historical_dates,
                *[
                    s["invoice"]["effective_date"]
                    for s in contract["stages"]
                    if s["invoice"] and s["invoice"]["status"] == "posted"
                ],
            ]
        )
        if effective < latest or effective > stage["due_date"]:
            raise ac.ValidationError(
                "Tanggal invoice harus setelah histori tahap dan tidak melewati jatuh tempo tahap; buat rencana pengganti bila perlu."
            )
        net = stage["amount_minor"]
        cumulative = contract["earned_net_minor"] + net
        if cumulative > contract["net_minor"]:
            raise ac.ValidationError("Nilai earned melebihi kontrak.")
        lines, exact_taxes = progress_lines.invoice_lines(conn, contract, stage)
        tax = sum(item[3] for item in exact_taxes)
        request = {
            **data,
            "side": "sale",
            "kind": "invoice",
            "date": effective,
            "due_date": stage["due_date"],
            "contact_id": contract["contact_id"],
            "description": contract["number"] + " · " + stage["description"],
            "tax_inclusive": False,
            "lines": lines,
        }
        token = trade._contract_tax.set((conn, exact_taxes))
        try:
            invoice = trade.create_document(conn, actor, request, _key(identity, key))
        finally:
            trade._contract_tax.reset(token)
        conn.execute("INSERT INTO progress_issues VALUES(?,?)", (identity, invoice))
        progress_lines.link_invoice(conn, stage, invoice)
        audit(
            conn,
            actor["id"],
            "progress.stage.invoiced",
            "progress_contract",
            contract["id"],
            {"stage_id": identity, "invoice_id": invoice, "net_minor": net, "tax_minor": tax},
        )
        ac.remember(conn, actor, "progress.issue", key, payload, invoice)
        return invoice


def receive_dp(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"date", "amount", "bank_account_id"})
    payload = {"stage_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "progress.receive", key, payload):
            return previous
        contract, stage = _stage(conn, identity)
        amount, effective = ac.money(data.get("amount")), ac.iso_date(data.get("date"))
        if (
            stage["kind"] != "dp"
            or amount > stage["amount_minor"] - stage["received_minor"]
            or effective < contract["latest_amendment_date"]
        ):
            raise ac.ValidationError("DP melebihi rencana tahap atau tanggal sebelum kontrak.")
        advance = trade.create_advance(
            conn,
            actor,
            {
                "side": "sale",
                "contact_id": contract["contact_id"],
                "date": effective,
                "amount": _decimal(amount),
                "description": contract["number"] + " · " + stage["description"],
                **({"bank_account_id": data["bank_account_id"]} if "bank_account_id" in data else {}),
            },
            _key(identity, key),
        )
        conn.execute("INSERT INTO progress_advances VALUES(?,?)", (identity, advance))
        audit(
            conn,
            actor["id"],
            "progress.dp.received",
            "progress_contract",
            contract["id"],
            {"stage_id": identity, "advance_id": advance, "amount_minor": amount},
        )
        ac.remember(conn, actor, "progress.receive", key, payload, advance)
        return advance


def validate_application(conn: sqlite3.Connection, advance_id: str, invoice_id: str) -> None:
    advance = conn.execute(
        "SELECT s.contract_id FROM progress_advances a JOIN progress_stages s ON s.id=a.stage_id WHERE a.advance_id=?",
        (advance_id,),
    ).fetchone()
    invoice = conn.execute(
        "SELECT s.contract_id FROM progress_issues i JOIN progress_stages s ON s.id=i.stage_id WHERE i.invoice_id=?",
        (invoice_id,),
    ).fetchone()
    if (advance or invoice) and (not advance or not invoice or advance[0] != invoice[0]):
        raise ac.ValidationError("Alokasi kontrak hanya menerima DP dan invoice dari kontrak yang sama.")


def validate_reversal(conn: sqlite3.Connection, identity: str, effective: str) -> None:
    if conn.execute(
        "SELECT 1 FROM trade_advance_refunds r JOIN progress_advances a ON a.advance_id=r.advance_id JOIN progress_stage_voids v ON v.stage_id=a.stage_id WHERE r.refund_id=?",
        (identity,),
    ).fetchone():
        raise ac.ValidationError(
            "Refund DP sudah menjadi dasar pembatalan tahap; pembalik akan menghidupkan saldo pada tahap yang dibatalkan."
        )
    row = conn.execute(
        "SELECT s.contract_id,s.sequence FROM progress_issues i JOIN progress_stages s ON s.id=i.stage_id WHERE i.invoice_id=?",
        (identity,),
    ).fetchone()
    if (
        row
        and conn.execute(
            "SELECT 1 FROM progress_issues i JOIN progress_stages s ON s.id=i.stage_id JOIN trade_documents d ON d.id=i.invoice_id WHERE s.contract_id=? AND s.sequence>? AND d.status='posted'",
            (row[0], row[1]),
        ).fetchone()
    ):
        raise ac.ValidationError(
            "Balikkan invoice tahap paling akhir terlebih dahulu agar pajak kumulatif tetap dapat direkonsiliasi."
        )
    if row:
        for later in conn.execute(
            "SELECT d.effective_date,r.effective_date reversal_date FROM progress_issues i JOIN progress_stages s ON s.id=i.stage_id JOIN trade_documents d ON d.id=i.invoice_id LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE s.contract_id=? AND s.sequence>?",
            (row[0], row[1]),
        ):
            if effective < (later["reversal_date"] or later["effective_date"]):
                raise ac.ValidationError(
                    "Pembalik tahap tidak boleh mendahului histori pembalik tahap sesudahnya."
                )


def void_stage(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"date", "reason"})
    payload = {"stage_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "progress.void", key, payload):
            return previous
        contract, stage = _stage(conn, identity)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        documents = [*stage["advances"], *([stage["invoice"]] if stage["invoice"] else [])]
        if effective < contract["effective_date"] or any(
            d["status"] == "posted" and (d.get("available_minor", d["total_minor"]) or d.get("used_minor", 0))
            for d in documents
        ):
            raise ac.ValidationError(
                "Balikkan invoice/alokasi atau kembalikan seluruh DP belum terpakai sebelum membatalkan tahap."
            )
        dates = [contract["effective_date"]]
        for doc in documents:
            dates.append(doc["effective_date"])
            for linked in conn.execute(
                "SELECT effective_date FROM trade_documents WHERE id=? OR source_id=?",
                (doc["reversed_by"], doc["id"]),
            ):
                dates.append(linked[0])
        if effective < max(dates):
            raise ac.ValidationError("Pembatalan tidak boleh mendahului histori atau refund tahap.")
        conn.execute(
            "INSERT INTO progress_stage_voids VALUES(?,?,?,?,?)",
            (identity, effective, ac.text(data.get("reason"), "Alasan pembatalan", 500), actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "progress.stage.cancelled",
            "progress_contract",
            contract["id"],
            {"stage_id": identity, "date": effective},
        )
        ac.remember(conn, actor, "progress.void", key, payload, identity)
        return identity
