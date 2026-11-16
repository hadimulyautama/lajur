"""Transactional local inbox/offline transports. No network clients or credentials."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .durable_jobs import active_member, enqueue_job, safe_payload
from .job_models import DurableJob, LocalInbox, OutboxEvent
from .models import AuditEvent, Company, Membership
from .store import open_ledger


def enqueue(
    company: Company,
    *,
    source: str,
    event: str,
    event_key: str,
    payload: dict[str, Any],
    transport: str = "local_inbox",
    actor_id: Any = None,
    required_module: str = "configuration",
    max_attempts: int = 8,
) -> OutboxEvent:
    if transport not in {"local_inbox", "offline_integration"}:
        raise ValueError("Transport eksternal tidak diaktifkan.")
    body = safe_payload(payload)
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        if actor_id is None:
            if source not in {"local_jobs", "ledger_audit"} or transport != "local_inbox":
                raise PermissionError("Outbox sistem hanya untuk inbox pekerjaan lokal.")
            if source == "ledger_audit":
                from .ledger_notifications import validate_source

                projection = validate_source(company, body)
                if projection["module"] != required_module:
                    raise PermissionError("Modul event tidak cocok dengan audit sumber.")
        elif not active_member(company, actor_id, required_module):
            raise PermissionError("Membership tidak mengizinkan outbox.")
        existing = OutboxEvent.objects.filter(
            company=company, source=source, event=event, event_key=event_key
        ).first()
        if existing:
            if (
                existing.payload != body
                or existing.transport != transport
                or str(existing.actor_id or "") != str(actor_id or "")
            ):
                raise ValueError("Kunci outbox dipakai untuk payload berbeda.")
            return existing
        outbox = OutboxEvent(
            company=company,
            actor_id=actor_id,
            source=source,
            event=event,
            event_key=event_key,
            transport=transport,
            payload=body,
        )
        job = enqueue_job(
            company,
            kind="outbox",
            source="outbox:" + source,
            event=event,
            event_key=event_key,
            actor_id=actor_id,
            required_module=required_module,
            payload={"outbox_id": str(outbox.id)},
            max_attempts=max_attempts,
        )
        outbox.job = job
        outbox.save()
        return outbox


def deliver(company: Company, job: DurableJob, *, now: Any = None) -> dict[str, Any]:
    now = now or timezone.now()
    item = OutboxEvent.objects.select_for_update().get(company=company, job=job, pk=job.payload["outbox_id"])
    if item.delivered_at:
        return {"status": "delivered", "reason": "recovered_existing_delivery", "external_sent": False}
    if job.attempts > job.max_attempts:
        return {"status": "failed", "reason": "attempt_limit", "permanent": True}
    if item.actor_id and not active_member(company, item.actor_id, job.required_module):
        return {"status": "skipped", "reason": "authorization_revoked"}
    if item.transport == "local_inbox":
        if item.source == "ledger_audit":
            from .ledger_notifications import validate_source

            try:
                validate_source(company, item.payload)
            except PermissionError:
                return {"status": "skipped", "reason": "source_or_recipient_authorization_revoked"}
        recipient = item.payload.get("recipient_id") or item.actor_id
        receiver = active_member(company, recipient, job.required_module, write=False) if recipient else None
        if not receiver:
            return {"status": "skipped", "reason": "recipient_authorization_revoked"}
        from lajur.business_policy import notification_enabled

        conn = open_ledger(company)
        try:
            actor: Any = {"id": str(receiver.user_id), "active": True, "role": receiver.role.base_role}
            enabled = notification_enabled(
                conn, actor, str(item.payload.get("notification_event", "purchase_invoice"))
            )
        finally:
            conn.close()
        if enabled:
            LocalInbox.objects.get_or_create(
                company=company, outbox=item, defaults={"recipient_id": recipient, "content": item.payload}
            )
        result = {
            "status": "delivered",
            "reason": "local_inbox" if enabled else "notification_preference_disabled",
            "external_sent": False,
        }
    elif item.transport == "offline_integration":
        from lajur.integrations import offline_transport

        response = offline_transport(item.payload, company_id=str(company.pk))
        response = safe_payload(response)
        if response.get("external_sent") is not False or response.get("mode") != "offline":
            return {"status": "failed", "reason": "unsafe_transport_result", "permanent": True}
        if response.get("status") != "simulated":
            return {
                "status": "failed",
                "reason": str(response.get("detailcode", "transport_rejected"))[:100],
                "permanent": not response.get("retryable", False),
                "external_sent": False,
            }
        result = {
            "status": "simulated",
            "reason": "offline_transport",
            "external_sent": False,
            "detailcode": response.get("detailcode", "simulated"),
        }
    else:
        return {"status": "failed", "reason": "unsupported_transport", "permanent": True}
    item.delivered_at, item.delivery_result = now, result
    item.save(update_fields=["delivered_at", "delivery_result"])
    return result


def list_inbox(company: Company, actor_id: Any) -> list[dict[str, Any]]:
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        member = (
            Membership.objects.select_related("role")
            .filter(
                company=company,
                user_id=actor_id,
                active=True,
                user__is_active=True,
                role__company_id=company.pk,
            )
            .first()
        )
        if not company.active or not member:
            raise PermissionError("Inbox perusahaan tidak diizinkan.")
        rows = LocalInbox.objects.filter(
            Q(recipient_id=actor_id) | Q(recipient__isnull=True), company=company
        )
        reads = member.role.permissions.get("read", [])
        if "*" not in reads:
            rows = rows.filter(outbox__job__required_module__in=reads)
        return [
            {"id": str(row.pk), "content": row.content, "read": row.read_at is not None}
            for row in rows.order_by("-created_at")[:100]
        ]


def mark_read(company: Company, actor_id: Any, inbox_id: Any) -> None:
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        row = (
            LocalInbox.objects.select_related("outbox__job")
            .filter(Q(recipient_id=actor_id) | Q(recipient__isnull=True), company=company, pk=inbox_id)
            .first()
        )
        if not row or not active_member(company, actor_id, row.outbox.job.required_module, write=False):
            raise PermissionError("Notifikasi tidak ditemukan dalam perusahaan/identitas ini.")
        changed = LocalInbox.objects.filter(company=company, pk=inbox_id, read_at__isnull=True).update(
            read_at=timezone.now()
        )
        if changed:
            AuditEvent.objects.create(
                company=company,
                actor_id=actor_id,
                action="local_inbox.read",
                payload={"notification_id": str(row.id)},
            )
