"""Restart-safe projection of immutable company ledger audits to LOCAL notifications."""

from __future__ import annotations

from typing import Any

from django.db import transaction

from lajur.configuration import EVENTS

from .durable_jobs import active_member
from .job_models import JobCursor
from .models import AuditEvent, Company, Membership
from .store import open_ledger

EVENT_IDS = frozenset(event for event, _ in EVENTS)


def project(conn: Any, audit: Any) -> list[dict[str, str]]:
    """Explicit local 16-event contract; no claim about source switch labels."""
    action, target = audit["action"], audit["entity_id"]
    events: list[str] = []
    row = None
    module = "accounting"
    if action.startswith("trade.") and action.endswith(".created"):
        parts = action.split(".")
        if (
            len(parts) == 4
            and parts[1] in {"purchase", "sale"}
            and parts[2] in {"quote", "order", "delivery", "invoice"}
        ):
            row = conn.execute(
                "SELECT * FROM trade_documents WHERE id=? AND side=? AND kind=?", (target, parts[1], parts[2])
            ).fetchone()
            module = "purchase" if parts[1] == "purchase" else "sales"
            events = [("purchase_" if parts[1] == "purchase" else "") + parts[2]]
    elif action in {"trade.payment.posted", "trade.advance.posted"}:
        row = conn.execute("SELECT * FROM trade_documents WHERE id=?", (target,)).fetchone()
        if row:
            module = "purchase" if row["side"] == "purchase" else "sales"
            if action == "trade.payment.posted" and row["kind"] == "payment":
                events = ["purchase_payment" if row["side"] == "purchase" else "invoice_payment"]
                if (
                    conn.execute(
                        "SELECT COUNT(*) FROM trade_allocations WHERE payment_id=?", (target,)
                    ).fetchone()[0]
                    > 1
                ):
                    events.append("payment_summary")
            elif action == "trade.advance.posted" and row["kind"] == "advance" and row["source_id"]:
                order = conn.execute(
                    "SELECT id FROM trade_documents WHERE id=? AND kind='order' AND side=?",
                    (row["source_id"], row["side"]),
                ).fetchone()
                if order:
                    events = ["purchase_order_payment" if row["side"] == "purchase" else "order_payment"]
    elif action in {"invoice.posted", "payment.posted", "expense.posted", "bank.cash.posted"}:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (target,)).fetchone()
        if action == "invoice.posted":
            events, module = ["invoice"], "sales"
        elif action == "payment.posted":
            events, module = ["invoice_payment"], "sales"
        elif action == "expense.posted":
            events = ["expense_payment"]
        elif row:
            operation = conn.execute(
                "SELECT direction FROM bank_operations WHERE document_id=?", (target,)
            ).fetchone()
            events = [operation[0]] if operation and operation[0] in {"receive", "spend"} else []
            module = "bank"
    elif action == "claim.paid":
        # Audit source ID is a claim. Resolve the exact immutable payment
        # document through the audit's payment ID, not a user-selected target.
        import json

        payload = json.loads(audit["payload_json"])
        row = conn.execute(
            "SELECT d.* FROM expense_claim_payments p JOIN documents d ON d.id=p.document_id WHERE p.id=? AND p.claim_id=?",
            (payload.get("payment_id"), target),
        ).fetchone()
        events = ["expense_payment"]
    if not row:
        return []
    return [
        {
            "event": event,
            "module": module,
            "source_id": str(row["id"]),
            "number": row["number"],
            "status": "posted" if action.endswith(".posted") or action == "claim.paid" else "created",
        }
        for event in events
        if event in EVENT_IDS
    ]


def validate_source(company: Company, payload: dict[str, Any]) -> dict[str, Any]:
    conn = open_ledger(company)
    try:
        row = conn.execute(
            "SELECT * FROM audit_events WHERE sequence=?", (payload.get("audit_sequence"),)
        ).fetchone()
        if not row:
            raise PermissionError("Audit sumber tidak ditemukan dalam perusahaan.")
        match = next(
            (
                item
                for item in project(conn, row)
                if item["event"] == payload.get("notification_event")
                and item["source_id"] == payload.get("source_id")
                and item["number"] == payload.get("number")
                and item["module"] == payload.get("module")
                and item["status"] == payload.get("status")
            ),
            None,
        )
        if not match:
            raise PermissionError("Event tidak cocok dengan audit sumber perusahaan.")
        member = active_member(company, payload.get("recipient_id"), match["module"], write=False)
        if not member or member.role.base_role != "owner" and str(member.user_id) != str(row["actor_id"]):
            raise PermissionError("Penerima audit tidak diizinkan.")
        return match
    finally:
        conn.close()


def scan_company(company: Company, *, max_events: int = 25) -> dict[str, Any]:
    if not 1 <= max_events <= 500:
        raise ValueError("Batas audit tidak valid.")
    from lajur.business_policy import notification_enabled

    from .outbox import enqueue

    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        if not company.active:
            return {"scanned": 0, "enqueued": 0, "skipped": 0}
        cursor, _ = JobCursor.objects.select_for_update().get_or_create(
            company=company, name="ledger_notifications", defaults={"position": {"sequence": 0}}
        )
        conn = open_ledger(company)
        enqueued = skipped = 0
        try:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE sequence>? ORDER BY sequence LIMIT ?",
                (int(cursor.position.get("sequence", 0)), max_events),
            ).fetchall()
            for row in rows:
                for item in project(conn, row):
                    members = Membership.objects.select_related("role", "user").filter(
                        company=company, active=True, user__is_active=True, role__company_id=company.pk
                    )
                    for member in members:
                        reads = member.role.permissions.get("read", [])
                        if member.role.base_role != "owner" and str(member.user_id) != str(row["actor_id"]):
                            continue
                        if not isinstance(reads, list) or not (item["module"] in reads or "*" in reads):
                            continue
                        actor: Any = {
                            "id": str(member.user_id),
                            "active": True,
                            "role": member.role.base_role,
                        }
                        if not notification_enabled(conn, actor, item["event"]):
                            AuditEvent.objects.create(
                                company=company,
                                actor_id=member.user_id,
                                action="ledger_notification.skipped",
                                payload={
                                    "audit_sequence": row["sequence"],
                                    "event": item["event"],
                                    "reason": "preference_disabled",
                                },
                            )
                            skipped += 1
                            continue
                        payload = {
                            "audit_sequence": row["sequence"],
                            "notification_event": item["event"],
                            "module": item["module"],
                            "source_id": item["source_id"],
                            "number": item["number"],
                            "status": item["status"],
                            "recipient_id": str(member.user_id),
                            "message": dict(EVENTS)[item["event"]] + " " + item["number"],
                        }
                        enqueue(
                            company,
                            source="ledger_audit",
                            event=item["event"],
                            event_key=str(row["sequence"]) + ":" + str(member.user_id),
                            payload=payload,
                            required_module=item["module"],
                        )
                        enqueued += 1
                cursor.position = {"sequence": int(row["sequence"])}
            cursor.save(update_fields=["position", "updated_at"])
            return {
                "scanned": len(rows),
                "enqueued": enqueued,
                "skipped": skipped,
                "sequence": cursor.position.get("sequence", 0),
            }
        finally:
            conn.close()
