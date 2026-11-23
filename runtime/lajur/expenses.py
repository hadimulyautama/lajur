"""Company-local expense recognition; cash and payable share one immutable policy.

Local policy: explicit exclusive/inclusive input tax; withholding is computed on
net expense, recognized at the expense date. This is not source tax parity or a
tax filing integration. Legacy expense/claim journals are never recalculated.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import accounting as ac
from . import banking, commerce_policy, configuration, enhancements, expense_policy
from .db import audit, now, transaction, uid
from .security import require_role


def _optional(value: Any, label: str, maximum: int = 500) -> str:
    return ac.text(value, label, maximum) if str(value or "").strip() else ""


def _lines(conn: sqlite3.Connection, data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = data.get("lines")
    if raw is None:
        raw = [{"account_id": data.get("account_id"), "amount": data.get("amount")}]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise ac.ValidationError("Biaya memerlukan 1–50 baris.")
    result = []
    for item in raw:
        if not isinstance(item, dict):
            raise ac.ValidationError("Baris biaya tidak valid.")
        account = ac.account(conn, str(item.get("account_id") or ""), "expense")
        if account["id"] in ac.subledger_control_accounts(conn):
            raise ac.ValidationError("Akun kontrol harus diposting melalui modul asal.")
        amounts = expense_policy.tax_line(conn, item, str(data.get("tax_mode") or "exclusive"))
        result.append(
            {
                "account_id": account["id"],
                "account_code": account["code"],
                "account_name": account["name"],
                "description": _optional(item.get("description"), "Keterangan baris") or data["description"],
                **amounts,
            }
        )
    return result


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "expense", key, data):
            return result
        configuration.enforce_business_rules(conn, "expense", data)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        mode = str(data.get("payment_mode") or "direct")
        if mode not in {"direct", "deferred"}:
            raise ac.ValidationError("Pilih pembayaran langsung atau bayar nanti.")
        due, term = expense_policy.due_policy(conn, data, effective, mode)
        method = expense_policy.payment_method(conn, str(data.get("payment_method_id") or ""))
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        contact = conn.execute("SELECT id FROM contacts WHERE id=?", (data.get("contact_id"),)).fetchone()
        if not contact:
            raise ac.ValidationError("Pilih penerima biaya.")
        configuration.assert_master_active(conn, "contacts", contact["id"])
        lines = _lines(conn, {**data, "description": description})
        net = sum(x["net_minor"] for x in lines)
        tax = sum((x["tax"] or {}).get("tax_minor", 0) for x in lines)
        withholding = None
        withheld = 0
        if data.get("withholding_tax_id"):
            withholding = commerce_policy._selected(conn, str(data["withholding_tax_id"]), "tax")
            attributes = withholding["attributes"]
            if attributes["scope"] != "withholding":
                raise ac.ValidationError("Pilih pajak dengan lingkup pemotongan.")
            account_id = str(attributes.get("output_account_id") or attributes.get("account_id") or "")
            configuration.tax_account(conn, account_id, "liability")
            withheld = int(
                (Decimal(net) * Decimal(attributes["rate"]) / 100).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
            )
            withholding = {
                "configuration": withholding,
                "account_id": account_id,
                "basis_minor": net,
                "amount_minor": withheld,
            }
        payable = net + tax - withheld
        if not 0 < payable <= ac.MAX_MINOR or net + tax > ac.MAX_MINOR:
            raise ac.ValidationError("Total biaya atau pemotongan di luar batas nominal.")
        bank_id = None
        claim_id = None
        if mode == "direct":
            if "bank_account_id" in data and not data["bank_account_id"]:
                raise ac.ValidationError("Pilih rekening untuk pembayaran langsung.")
            bank_id = banking._bank(
                conn, str(data.get("bank_account_id") or ac.system_account(conn, "bank"))
            )["id"]
            settlement = bank_id
        else:
            settlement = enhancements._liability(conn, "deferred")
            claim_id = uid()
            # Same subsidiary ledger as existing deferred expenses: payments,
            # reversals and as-of reports retain one authoritative balance.
            count = conn.execute("SELECT COUNT(*)+1 FROM expense_claims WHERE kind='deferred'").fetchone()[0]
            number = f"DEF-{count:05}"
            conn.execute(
                "INSERT INTO expense_claims VALUES(?,?,'deferred',?,?,?,?,?,?,?)",
                (claim_id, number, contact["id"], effective, due, description, payable, actor["id"], now()),
            )
            for index, line in enumerate(lines):
                conn.execute(
                    "INSERT INTO expense_claim_lines VALUES(?,?,?,?,?,?)",
                    (uid(), claim_id, index, line["account_id"], line["description"], line["net_minor"]),
                )
        tags = [commerce_policy._selected(conn, str(identity), "tag") for identity in data.get("tag_ids", [])]
        custom = configuration.validate_custom_fields(conn, "expense", data.get("custom_fields", {}))
        snapshot = {
            "policy": "expense-tax-mode-net-withholding-v2",
            "tax_mode": str(data.get("tax_mode") or "exclusive"),
            "term": term,
            "payment_method": method,
            "reference": _optional(data.get("reference"), "Referensi", 200),
            "message": _optional(data.get("message"), "Pesan", 2000),
            "tags": tags,
            "custom_fields": custom,
            "custom_field_definitions": [
                record
                for record in configuration.list_records(conn, "custom_field")
                if record["id"] in custom
            ],
            "withholding": withholding,
        }
        document = ac.create_document(
            conn, actor, "expense", effective, description, payable, contact["id"], due
        )
        conn.execute(
            "INSERT INTO expense_profiles VALUES(?,?,?,?,?,?,?,?,?)",
            (
                document,
                claim_id,
                mode,
                bank_id,
                net,
                tax,
                withheld,
                payable,
                json.dumps(snapshot, sort_keys=True),
            ),
        )
        if data.get("upload_id"):
            from .expense_proofs import link

            link(conn, actor, str(data["upload_id"]), key, document)
        posting = []
        for index, line in enumerate(lines):
            selected = line["tax"] or {}
            conn.execute(
                "INSERT INTO expense_profile_lines VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    uid(),
                    document,
                    index,
                    line["account_id"],
                    line["description"],
                    line["net_minor"],
                    selected.get("tax_minor", 0),
                    selected.get("account_id"),
                    json.dumps(line, sort_keys=True),
                ),
            )
            posting.append((line["account_id"], line["net_minor"], 0, line["description"]))
            if selected.get("tax_minor"):
                posting.append(
                    (
                        selected["account_id"],
                        selected["tax_minor"],
                        0,
                        "Pajak masukan: " + line["description"],
                    )
                )
        posting.append((settlement, 0, payable, description))
        if withheld:
            assert withholding is not None
            posting.append((withholding["account_id"], 0, withheld, "Pemotongan: " + description))
        ac.post(conn, document, posting)
        if claim_id:
            conn.execute(
                "INSERT INTO expense_claim_approvals VALUES(?,?,?,?,?,?)",
                (claim_id, document, settlement, effective, actor["id"], now()),
            )
            audit(
                conn,
                actor["id"],
                "expense.deferred.posted",
                "expense_claim",
                claim_id,
                {"document_id": document, "amount_minor": payable},
            )
        audit(
            conn,
            actor["id"],
            "expense.posted",
            "document",
            document,
            {
                "total_minor": payable,
                "net_minor": net,
                "tax_minor": tax,
                "withholding_minor": withheld,
                "payment_mode": mode,
            },
        )
        ac.remember(conn, actor, "expense", key, data, document)
        return document


def profile(conn: sqlite3.Connection, document_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM expense_profiles WHERE document_id=?", (document_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["snapshot"] = json.loads(row["snapshot_json"])
    result["lines"] = [
        json.loads(x[0])
        for x in conn.execute(
            "SELECT snapshot_json FROM expense_profile_lines WHERE document_id=? ORDER BY sequence",
            (document_id,),
        )
    ]
    return result


def payment_sql() -> tuple[str, str]:
    """Fixed expressions for history count/page/export, including legacy cash.

    Current payment position, not an as-of reconstruction. Reversed payments
    never count twice. All tables use the current authorized company connection.
    """
    paid = """CASE WHEN d.status='void' THEN 0 WHEN ep.mode='deferred' THEN
      COALESCE((SELECT SUM(cp.amount_minor) FROM expense_claim_payments cp
        WHERE cp.claim_id=ep.claim_id AND NOT EXISTS(
          SELECT 1 FROM expense_claim_reversals cr WHERE cr.source_document_id=cp.document_id)),0)
      ELSE d.total_minor END"""
    status = (
        "CASE WHEN d.status='void' THEN 'void' WHEN ("
        + paid
        + ")=d.total_minor THEN 'paid' WHEN ("
        + paid
        + ")>0 THEN 'partial' ELSE 'unpaid' END"
    )
    return paid, status


def payment_position(conn: sqlite3.Connection, document_id: str) -> dict[str, Any]:
    doc = conn.execute("SELECT * FROM documents WHERE id=? AND kind='expense'", (document_id,)).fetchone()
    if not doc:
        raise ac.ValidationError("Biaya tidak ditemukan pada perusahaan ini.")
    item = profile(conn, document_id)
    if item and item["claim_id"]:
        claim = enhancements.claim_position(conn, item["claim_id"])
        return {
            "status": "unpaid" if claim["status"] == "approved" else claim["status"],
            "paid_minor": claim["paid_minor"],
            "open_minor": claim["open_minor"],
            "payments": claim["payments"],
            "reversals": claim["reversals"],
        }
    return {
        "status": "void" if doc["status"] == "void" else "paid",
        "paid_minor": 0 if doc["status"] == "void" else doc["total_minor"],
        "open_minor": 0,
        "payments": [],
        "reversals": [],
    }


def summary(conn: sqlite3.Connection, params: dict[str, Any]) -> dict[str, dict[str, int]]:
    from . import history

    history.pagination(params)
    query, values, _ = history._query("documents", {**params, "kind": "expense"})
    result = {
        name: {"count": 0, "total_minor": 0, "paid_minor": 0, "open_minor": 0}
        for name in ["paid", "partial", "unpaid", "void"]
    }
    # Query is assembled by a fixed allowlist; filter values remain parameters.
    for row in conn.execute(
        "SELECT expense_payment_status,COUNT(*) count,SUM(total_minor) total_minor,SUM(expense_paid_minor) paid_minor,SUM(CASE WHEN status='void' THEN 0 ELSE total_minor-expense_paid_minor END) open_minor FROM ("  # noqa: S608 — query from fixed history allowlist; bound values only.
        + query
        + ") expenses_filtered GROUP BY expense_payment_status",
        values,
    ):  # noqa: S608
        result[row["expense_payment_status"]] = {
            name: int(row[name]) for name in ["count", "total_minor", "paid_minor", "open_minor"]
        }
    return result
