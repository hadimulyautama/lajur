"""Durable queue with fenced leases and recovery from authoritative domain history."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import Any
from uuid import uuid4

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .job_models import DurableJob, JobAttempt
from .models import AuditEvent, Company, Membership
from .store import open_ledger


def safe_payload(value: Any) -> dict[str, Any]:
    forbidden = re.compile(
        r"(?:token|secret|password|authorization|credential|oauth|api[_-]?key|access[_-]?key)", re.I
    )

    def walk(item: Any, depth: int = 0) -> None:
        if depth > 12:
            raise ValueError("Payload terlalu dalam.")
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str) or len(key) > 100 or forbidden.search(key):
                    raise ValueError("Payload kredensial/rahasia ditolak.")
                walk(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                walk(child, depth + 1)
        elif not isinstance(item, (str, int, bool, type(None))) or isinstance(item, str) and len(item) > 8192:
            raise ValueError("Tipe/ukuran payload tidak didukung.")

    if not isinstance(value, dict):
        raise ValueError("Payload harus objek.")
    walk(value)
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(encoded.encode()) > 65536:
        raise ValueError("Payload melebihi 64KiB.")
    return json.loads(encoded)


def enqueue_job(
    company: Company,
    *,
    kind: str,
    source: str,
    event: str,
    event_key: str,
    payload: dict[str, Any],
    actor_id: Any = None,
    required_module: str = "purchase",
    available_at: Any = None,
    max_attempts: int = 8,
) -> DurableJob:
    body = safe_payload(payload)
    if kind not in {"purchase_schedule", "asset_depreciation", "outbox"} or not 1 <= max_attempts <= 20:
        raise ValueError("Jenis/batas job tidak valid.")
    for value, limit in [(source, 80), (event, 80), (event_key, 200), (required_module, 30)]:
        if not isinstance(value, str) or not 1 <= len(value) <= limit:
            raise ValueError("Identitas job tidak valid.")
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        job, created = DurableJob.objects.get_or_create(
            company=company,
            source=source,
            event=event,
            event_key=event_key,
            defaults={
                "kind": kind,
                "actor_id": actor_id,
                "required_module": required_module,
                "payload": body,
                "available_at": available_at or timezone.now(),
                "max_attempts": max_attempts,
            },
        )
        if not created and (
            job.kind != kind
            or job.payload != body
            or job.required_module != required_module
            or str(job.actor_id or "") != str(actor_id or "")
        ):
            raise ValueError("Kunci job telah dipakai untuk sumber berbeda.")
        return job


def claim_job(
    company: Company, *, job_id: Any = None, kind: str | None = None, now: Any = None, lease_seconds: int = 90
) -> dict[str, Any] | None:
    if not 1 <= lease_seconds <= 3600:
        raise ValueError("Lease tidak valid.")
    now = now or timezone.now()
    eligible = Q(state__in=["pending", "retry", "blocked"], available_at__lte=now) | Q(
        state="leased", lease_expires_at__lte=now
    )
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        rows = DurableJob.objects.select_for_update().filter(eligible, company=company)
        if job_id is not None:
            rows = rows.filter(pk=job_id)
        if kind is not None:
            rows = rows.filter(kind=kind)
        # At most100 rejected rows per claim, advancing their retry clock so
        # revoked actors do not starve other assets. This is not posting proof.
        for job in rows.order_by("available_at", "id")[:100]:
            if job.kind == "asset_depreciation":
                from .asset_jobs import claim_block

                rejected = claim_block(company, job)
                if rejected:
                    previous = (job.state, job.last_error)
                    if job.state == "leased":
                        JobAttempt.objects.filter(
                            company=company, job=job, lease_token=job.lease_token, finished_at__isnull=True
                        ).update(
                            state="lease_expired",
                            reason="authority_or_configuration_changed",
                            finished_at=now,
                        )
                    job.state = "dead" if rejected.get("permanent") else "blocked"
                    job.last_error = str(rejected["reason"])
                    job.result = rejected
                    job.available_at = now + timedelta(hours=1)
                    job.lease_token = job.lease_expires_at = None
                    job.save(
                        update_fields=[
                            "state",
                            "last_error",
                            "result",
                            "available_at",
                            "lease_token",
                            "lease_expires_at",
                            "updated_at",
                        ]
                    )
                    if previous != (job.state, job.last_error):
                        AuditEvent.objects.create(
                            company=company,
                            actor_id=job.actor_id,
                            action="durable_job.asset_claim_denied",
                            payload={"job_id": str(job.pk), "state": job.state, "reason": job.last_error},
                        )
                    continue
            if job.state == "leased":
                JobAttempt.objects.filter(
                    company=company, job=job, lease_token=job.lease_token, finished_at__isnull=True
                ).update(state="lease_expired", reason="worker_lost_or_slow", finished_at=now)
            job.attempts += 1
            job.state, job.lease_token = "leased", uuid4()
            job.lease_expires_at = now + timedelta(seconds=lease_seconds)
            job.save(update_fields=["state", "attempts", "lease_token", "lease_expires_at", "updated_at"])
            JobAttempt.objects.create(
                company=company, job=job, number=job.attempts, lease_token=job.lease_token, started_at=now
            )
            return {"id": str(job.id), "company_id": str(company.id), "lease_token": str(job.lease_token)}
        return None


def active_member(company: Company, actor_id: Any, module: str, *, write: bool = True) -> Any:
    member = (
        Membership.objects.select_for_update()
        .select_related("user", "role")
        .filter(
            company=company, user_id=actor_id, active=True, user__is_active=True, role__company_id=company.pk
        )
        .first()
    )
    if not company.active or not member or not isinstance(member.role.permissions, dict):
        return None
    allowed = member.role.permissions.get("write" if write else "read", [])
    if not isinstance(allowed, list) or not (module in allowed or "*" in allowed):
        return None
    if write and member.role.base_role not in {"owner", "accountant"}:
        return None
    return member


def _purchase(company: Company, job: DurableJob) -> dict[str, Any]:
    data = job.payload
    conn = open_ledger(company)
    try:
        existing = conn.execute(
            "SELECT document_id FROM trade_schedule_runs WHERE schedule_id=? AND due_date=?",
            (data["schedule_id"], data["due_date"]),
        ).fetchone()
    finally:
        conn.close()
    if existing:
        return {"status": "posted", "reason": "recovered_existing_occurrence", "document_id": existing[0]}
    if job.attempts > job.max_attempts:
        return {"status": "failed", "reason": "attempt_limit", "permanent": True}
    from .local_jobs import _occurrence

    return _occurrence(
        company.pk,
        {
            "id": data["schedule_id"],
            "created_by": data["creator_id"],
            "next_due_date": data["due_date"],
            "approval_generation": str(job.max_attempts),
        },
        data["due_date"],
    )


def dispatch_claim(company: Company, job_id: Any, lease_token: Any, *, now: Any = None) -> dict[str, Any]:
    now = now or timezone.now()
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        job = DurableJob.objects.select_for_update().filter(company=company, pk=job_id).first()
        if not job or job.state != "leased" or str(job.lease_token) != str(lease_token):
            return {"status": "stale_lease", "reason": "not_current_owner"}
        if not job.lease_expires_at or job.lease_expires_at <= now:
            return {"status": "stale_lease", "reason": "lease_expired"}
        try:
            with transaction.atomic():
                if job.kind == "purchase_schedule":
                    result = _purchase(company, job)
                elif job.kind == "asset_depreciation":
                    from .asset_jobs import dispatch_asset

                    result = dispatch_asset(company, job, clock=now)
                else:
                    from .outbox import deliver

                    result = deliver(company, job, now=now)
        except Exception as error:
            result = {
                "status": "failed",
                "reason": "storage_or_validation_rejected",
                "error_type": type(error).__name__,
            }
        status = result.get("status")
        success = (
            status in {"posted", "delivered", "simulated"}
            or result.get("reason") == "already_processed_or_changed"
        )
        job.result = safe_payload(result)
        job.last_error = "" if success else str(result.get("reason", "unknown_failure"))[:100]
        if status == "approval_pending":
            job.state = "waiting_approval"
            job.last_error = "awaiting_company_approval"
        elif success:
            job.state = "succeeded"
        elif result.get("permanent") or job.attempts >= job.max_attempts:
            job.state = "dead"
        else:
            job.state = "blocked" if status == "skipped" else "retry"
            job.available_at = now + timedelta(seconds=min(60 * 2 ** (job.attempts - 1), 3600))
        token = job.lease_token
        job.lease_token = job.lease_expires_at = None
        job.save(
            update_fields=[
                "state",
                "result",
                "last_error",
                "available_at",
                "lease_token",
                "lease_expires_at",
                "updated_at",
            ]
        )
        JobAttempt.objects.filter(
            company=company, job=job, lease_token=token, finished_at__isnull=True
        ).update(state=job.state, reason=job.last_error, finished_at=now)
        AuditEvent.objects.create(
            company=company,
            actor_id=job.actor_id,
            action="durable_job." + job.state,
            payload={"job_id": str(job.pk), "attempt": job.attempts, "reason": job.last_error},
        )
        if job.kind == "purchase_schedule" and job.state != "succeeded":
            from .outbox import enqueue

            enqueue(
                company,
                source="local_jobs",
                event="purchase." + job.state,
                event_key=str(job.pk) + ":" + job.state,
                payload={
                    "job_id": str(job.pk),
                    "schedule_id": job.payload["schedule_id"],
                    "status": job.state,
                    "reason": job.last_error,
                    "recipient_id": str(job.actor_id or ""),
                },
                required_module="purchase",
            )
        return {**result, "job_id": str(job.pk), "job_state": job.state, "attempts": job.attempts}


def retry_dead_job(company: Company, job_id: Any, actor_id: Any, *, now: Any = None) -> DurableJob:
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        member = active_member(company, actor_id, "configuration")
        if not member or member.role.base_role != "owner":
            raise PermissionError("Hanya pemilik berizin dapat mengulang dead letter.")
        job = DurableJob.objects.select_for_update().get(company=company, pk=job_id)
        if job.state != "dead":
            raise ValueError("Job bukan dead letter.")
        if job.kind == "asset_depreciation" and job.last_error == "authorization_revoked":
            raise ValueError(
                "Simpan revisi konfigurasi otomatisasi baru; generasi otoritas yang dicabut tidak diulang."
            )
        job.state, job.available_at, job.last_error = "pending", now or timezone.now(), ""
        job.max_attempts = job.attempts + 8
        job.save(update_fields=["state", "available_at", "last_error", "max_attempts", "updated_at"])
        AuditEvent.objects.create(
            company=company, actor_id=actor_id, action="durable_job.requeued", payload={"job_id": str(job.id)}
        )
        return job
