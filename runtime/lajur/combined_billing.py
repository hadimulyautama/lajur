"""Original Lajur enhancement: nonposting statements, payments to source invoices."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration, document_snapshots, trade
from .db import audit, now, transaction, uid
from .security import require_role


def _fields(data: dict[str, Any], allowed: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Field konsolidasi tidak didukung; perusahaan berasal dari sesi aktif.")


def get_group(conn: sqlite3.Connection, identity: str, as_of: str | None = None) -> dict[str, Any]:
    as_of = as_of or None
    end = ac.iso_date(as_of or date.today().isoformat())
    header = conn.execute("SELECT * FROM billing_groups WHERE id=?", (identity,)).fetchone()
    if not header:
        raise ac.ValidationError("Tagihan konsolidasi tidak ditemukan pada perusahaan aktif.")
    result = dict(header)
    result["snapshot"] = json.loads(header["snapshot_json"])
    result["invoices"] = []
    for raw in conn.execute(
        "SELECT * FROM billing_group_invoices WHERE group_id=? ORDER BY sequence", (identity,)
    ):
        row = dict(raw)
        row["snapshot"] = json.loads(row["snapshot_json"])
        row["balance_minor"] = trade.open_amount(conn, row["invoice_id"], as_of)
        row["open_minor"] = max(0, row["balance_minor"])
        row["credit_minor"] = -min(0, row["balance_minor"])
        result["invoices"].append(row)
    result["receipts"] = []
    for raw in conn.execute(
        "SELECT p.id,p.number,p.status,p.effective_date,p.total_minor,p.reversed_by FROM billing_group_receipts r JOIN trade_documents p ON p.id=r.payment_id WHERE r.group_id=? AND (? IS NULL OR p.effective_date<=?) ORDER BY p.effective_date,p.id",
        (identity, as_of, as_of),
    ):
        receipt = dict(raw)
        # Use the same effective-date rule as invoice balances: a later contra
        # must not retroactively void the payment on an earlier report date.
        if as_of and trade._in_force(conn, raw, as_of):
            receipt["status"] = "posted"
        receipt.pop("reversed_by")
        result["receipts"].append(receipt)
    result["open_minor"] = sum(row["open_minor"] for row in result["invoices"])
    result["credit_minor"] = sum(row["credit_minor"] for row in result["invoices"])
    result["original_open_minor"] = sum(row["original_open_minor"] for row in result["invoices"])
    void = conn.execute(
        "SELECT * FROM billing_group_voids WHERE group_id=? AND effective_date<=?", (identity, end)
    ).fetchone()
    result["status"] = (
        "not_effective"
        if header["effective_date"] > end
        else "void"
        if void
        else "settled"
        if not result["open_minor"]
        else "open"
    )
    balances = [(row["invoice_id"], row["balance_minor"]) for row in result["invoices"]]
    result["balance_hash"] = hashlib.sha256(json.dumps(balances, separators=(",", ":")).encode()).hexdigest()
    result["as_of"] = end
    result["balance_mode"] = "as_of" if as_of else "all_committed_documents"
    result["posting"] = False
    return result


def create_group(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(data, {"side", "date", "due_date", "invoice_ids", "description"})
    with transaction(conn):
        if previous := ac.replay(conn, actor, "combined.create", key, data):
            return previous
        side = data.get("side")
        if side not in {"sale", "purchase"}:
            raise ac.ValidationError("Pilih sisi penjualan atau pembelian.")
        identities = data.get("invoice_ids")
        if (
            not isinstance(identities, list)
            or not 2 <= len(identities) <= 50
            or any(not isinstance(item, str) for item in identities)
            or len(set(identities)) != len(identities)
        ):
            raise ac.ValidationError("Pilih 2–50 invoice asal yang unik pada perusahaan aktif.")
        effective, due = ac.iso_date(data.get("date")), ac.iso_date(data.get("due_date"))
        ac.assert_open(conn, effective)
        if due < effective:
            raise ac.ValidationError("Jatuh tempo konsolidasi tidak boleh sebelum tanggal dokumen.")
        invoices: list[dict[str, Any]] = []
        contact = None
        for identity in identities:
            row = conn.execute(
                "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted' AND side=?",
                (identity, side),
            ).fetchone()
            if (
                not row
                or (contact is not None and contact != row["contact_id"])
                or row["effective_date"] > effective
            ):
                raise ac.ValidationError(
                    "Invoice asal harus aktif, satu kontak/sisi/perusahaan, dan tidak bertanggal sesudah konsolidasi."
                )
            contact = row["contact_id"]
            opening = trade.open_amount(conn, identity, effective)
            if opening <= 0:
                raise ac.ValidationError(
                    "Invoice asal harus mempunyai sisa positif pada tanggal konsolidasi."
                )
            invoices.append(
                {
                    **dict(row),
                    "original_open_minor": opening,
                    "parties": document_snapshots.identity_for(conn, "trade", identity),
                }
            )
        if sum(row["original_open_minor"] for row in invoices) > ac.MAX_MINOR:
            raise ac.ValidationError("Nilai konsolidasi melewati batas nominal.")
        identity = uid()
        number = configuration.next_document_number(
            conn, "combined_" + side, "CB-S" if side == "sale" else "CB-P"
        )
        description = ac.text(data.get("description") or "Tagihan konsolidasi nonposting", "Keterangan", 500)
        snapshot = {
            "policy": "nonposting_consolidation_pay_original_invoices",
            "company": document_snapshots.current_company(conn),
            "contact": dict(conn.execute("SELECT * FROM contacts WHERE id=?", (contact,)).fetchone()),
            "currency": "IDR",
        }
        conn.execute(
            "INSERT INTO billing_groups VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                side,
                number,
                effective,
                due,
                contact,
                description,
                json.dumps(snapshot, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for index, invoice in enumerate(invoices, 1):
            conn.execute(
                "INSERT INTO billing_group_invoices VALUES(?,?,?,?,?,?)",
                (
                    identity,
                    invoice["id"],
                    index,
                    invoice["total_minor"],
                    invoice["original_open_minor"],
                    json.dumps(invoice, sort_keys=True),
                ),
            )
        audit(
            conn,
            actor["id"],
            "combined.created",
            "billing_group",
            identity,
            {
                "invoice_ids": identities,
                "posting": False,
                "original_open_minor": sum(row["original_open_minor"] for row in invoices),
            },
        )
        ac.remember(conn, actor, "combined.create", key, data, identity)
        return identity


def pay_group(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"date", "allocations", "expected_balance_hash", "description", "bank_account_id"})
    payload = {"group_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "combined.payment", key, payload):
            return previous
        effective = ac.iso_date(data.get("date"))
        group = get_group(conn, identity, effective)
        if (
            group["status"] != "open"
            or conn.execute("SELECT 1 FROM billing_group_voids WHERE group_id=?", (identity,)).fetchone()
        ):
            raise ac.ValidationError("Konsolidasi belum efektif, sudah dibatalkan, atau telah dilunasi.")
        current = get_group(conn, identity)
        if data.get("expected_balance_hash") != current["balance_hash"]:
            raise ac.ValidationError("Saldo invoice asal berubah; muat ulang alokasi sebelum membayar.")
        allocations = data.get("allocations")
        allowed = {row["invoice_id"] for row in group["invoices"]}
        if not isinstance(allocations, list) or any(
            not isinstance(row, dict)
            or set(row) != {"invoice_id", "amount"}
            or row["invoice_id"] not in allowed
            for row in allocations
        ):
            raise ac.ValidationError(
                "Pembayaran hanya boleh dialokasikan ke invoice asal pada konsolidasi ini."
            )
        child_key = hashlib.sha256(("combined:" + identity + ":" + key).encode()).hexdigest()
        payment = trade.create_payment(
            conn,
            actor,
            {
                "side": group["side"],
                "contact_id": group["contact_id"],
                "date": effective,
                "description": data.get("description") or "Pembayaran " + group["number"],
                "allocations": allocations,
                **({"bank_account_id": data["bank_account_id"]} if "bank_account_id" in data else {}),
            },
            child_key,
        )
        conn.execute("INSERT INTO billing_group_receipts VALUES(?,?)", (identity, payment))
        audit(
            conn,
            actor["id"],
            "combined.payment",
            "billing_group",
            identity,
            {
                "payment_id": payment,
                "invoice_ids": [row["invoice_id"] for row in allocations],
                "additional_revenue_posted": False,
            },
        )
        ac.remember(conn, actor, "combined.payment", key, payload, payment)
        return payment


def void_group(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"date", "reason"})
    payload = {"group_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "combined.void", key, payload):
            return previous
        group = get_group(conn, identity)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if (
            effective < group["effective_date"]
            or conn.execute("SELECT 1 FROM billing_group_voids WHERE group_id=?", (identity,)).fetchone()
        ):
            raise ac.ValidationError("Tanggal pembatalan tidak sah atau konsolidasi sudah dibatalkan.")
        reason = ac.text(data.get("reason", ""), "Alasan", 500)
        conn.execute(
            "INSERT INTO billing_group_voids VALUES(?,?,?,?,?)",
            (identity, effective, reason, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "combined.voided",
            "billing_group",
            identity,
            {"reason": reason, "source_invoices_and_payments_unchanged": True},
        )
        ac.remember(conn, actor, "combined.void", key, payload, identity)
        return identity
