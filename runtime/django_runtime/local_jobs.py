"""Bounded local synthetic purchase jobs; no HTTP, external broker or provider."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from typing import Any

from django.db import close_old_connections, transaction
from django.utils import timezone

from lajur import accounting as ac
from lajur import approvals, trade
from lajur.db import transaction as ledger_transaction

from .models import AuditEvent, Company, Membership, User
from .store import open_ledger


@dataclass
class RunnerCursor:
    company_after: str = ""
    schedule_after: dict[str, tuple[str, str]] = field(default_factory=dict)


def _record(company: Any, creator: str | None, result: dict[str, Any]) -> None:
    # One persisted denial/failure per occurrence+reason avoids minute-by-minute
    # audit spam. Financial success also has the authoritative domain audit.
    action = "local_jobs.purchase." + result["status"]
    lookup = {
        "company": company,
        "action": action,
        "payload__schedule_id": result["schedule_id"],
        "payload__due_date": result["due_date"],
        "payload__reason": result["reason"],
    }
    if not AuditEvent.objects.filter(**lookup).exists():
        AuditEvent.objects.create(company=company, actor_id=creator, action=action, payload=result)


def _occurrence(company_id: Any, scheduled: dict[str, Any], as_of: str) -> dict[str, Any]:
    result = {
        "company_id": str(company_id),
        "schedule_id": scheduled["id"],
        "due_date": scheduled["next_due_date"],
        "status": "skipped",
        "reason": "authorization_revoked",
    }
    # Same central company lock as membership administration. Refresh identity,
    # membership and role after waiting; hold locks through the domain commit.
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company_id)
        member = (
            Membership.objects.select_for_update()
            .select_related("role", "user")
            .filter(
                company=company,
                user_id=scheduled["created_by"],
                active=True,
                user__is_active=True,
                role__company_id=company.id,
            )
            .first()
        )
        creator = str(member.user_id) if member else None
        writes = (
            member.role.permissions.get("write", [])
            if member and isinstance(member.role.permissions, dict)
            else []
        )
        if (
            not company.active
            or not member
            or member.role.base_role not in {"owner", "accountant"}
            or not isinstance(writes, list)
            or not ("purchase" in writes or "*" in writes)
        ):
            _record(company, creator, result)
            return result
        conn = None
        try:
            conn = open_ledger(company)
            with ledger_transaction(conn):
                current = conn.execute(
                    "SELECT * FROM trade_schedules WHERE id=?", (scheduled["id"],)
                ).fetchone()
                if (
                    not current
                    or not current["active"]
                    or current["next_due_date"] > as_of
                    or current["next_due_date"] != scheduled["next_due_date"]
                ):
                    result.update(reason="already_processed_or_changed")
                elif current["created_by"] != str(member.user_id):
                    result.update(reason="creator_changed")
                else:
                    conn.execute(
                        """INSERT INTO users(id,email,name,password_hash,role,active,created_at)
                     VALUES(?,?,?,'django-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET
                     email=excluded.email,name=excluded.name,role=excluded.role,active=1""",
                        (
                            str(member.user_id),
                            member.user.email,
                            member.user.name,
                            member.role.base_role,
                            member.user.date_joined.isoformat(),
                        ),
                    )
                    actor = conn.execute("SELECT * FROM users WHERE id=?", (str(member.user_id),)).fetchone()
                    # Deterministic data/key per occurrence; concurrent workers
                    # serialize and never create a second financial document.
                    data = {"schedule_id": current["id"], "as_of": current["next_due_date"], "max_runs": "1"}
                    key = "local_purchase_" + current["id"] + "_" + current["next_due_date"]
                    pending = None
                    if approvals.enabled(conn):
                        from django.conf import settings

                        from lajur.web import Application

                        from .approval_gateway import native_gateway
                        from .views import _gate

                        command = {
                            "transport": "web",
                            "path": "/trade/schedules/" + current["id"] + "/run",
                            "params": {"side": "purchase"},
                            "fields": {"as_of": [current["next_due_date"]], "max_runs": ["1"], "key": [key]},
                        }
                        generation = str(scheduled.get("approval_generation", "direct"))
                        approval_key = (
                            "approvaljob_" + hashlib.sha256((key + ":" + generation).encode()).hexdigest()
                        )
                        application = Application(Path(settings.LAJUR_STATE_DIR) / company.storage_key, 8873)
                        request = SimpleNamespace(method="POST", get_port=lambda: 8873)
                        with native_gateway(conn, company, application, request, _gate):
                            pending = approvals.submit(
                                conn,
                                actor,
                                command,
                                approval_key,
                                lambda: trade.run_schedule(conn, actor, data, key),
                            ).request_id
                    else:
                        trade.run_schedule(conn, actor, data, key)
                    if pending:
                        result.update(
                            status="approval_pending",
                            reason="awaiting_company_approval",
                            approval_request_id=pending,
                        )
                    else:
                        posted = conn.execute(
                            "SELECT document_id FROM trade_schedule_runs WHERE schedule_id=? AND due_date=?",
                            (current["id"], current["next_due_date"]),
                        ).fetchone()
                        if not posted:
                            raise ac.ValidationError("Jadwal tidak menghasilkan dokumen.")
                        result.update(status="posted", reason="completed", document_id=posted[0])
        except Exception as error:
            # If COMMIT acknowledgement is lost after a document was returned,
            # preserve uncertainty; authoritative schedule history resolves it.
            # Never include credentials/template/exception text in logs.
            uncertain = "document_id" in result
            result.update(
                status="uncertain" if uncertain else "failed",
                reason="commit_outcome_requires_review" if uncertain else "validation_or_storage_rejected",
                error_type=type(error).__name__,
            )
        finally:
            if conn is not None:
                conn.close()
        _record(company, creator, result)
    return result


def run_once(
    *,
    as_of: date | None = None,
    max_companies: int = 100,
    max_jobs: int = 100,
    max_per_company: int = 25,
    cursor: RunnerCursor | None = None,
    now: Any = None,
) -> dict[str, Any]:
    from .durable_jobs import claim_job, dispatch_claim, enqueue_job
    from .job_models import DurableJob, JobCursor

    if not 1 <= max_companies <= 1000 or not 1 <= max_jobs <= 1000 or not 1 <= max_per_company <= 100:
        raise ValueError("Batas runner tidak valid.")
    today = (as_of or datetime.now(UTC).date()).isoformat()
    clock = now or timezone.now()
    if cursor is None:
        saved, _ = JobCursor.objects.get_or_create(
            company=None, name="local_purchase", defaults={"position": {}}
        )
        cursor = RunnerCursor(company_after=saved.position.get("after", ""))
        cursor.schedule_after = {
            str(row.company_id): tuple(row.position["after"])
            for row in JobCursor.objects.filter(name="local_purchase", company__isnull=False)
            if row.position.get("after")
        }
    companies = Company.objects.filter(active=True).order_by("id")
    count = companies.count()
    selected = (
        list(companies.filter(id__gt=cursor.company_after)[:max_companies])
        if cursor.company_after
        else list(companies[:max_companies])
    )
    if cursor.company_after and len(selected) < min(count, max_companies):
        selected += list(companies.filter(id__lte=cursor.company_after)[: max_companies - len(selected)])
    results: list[dict[str, Any]] = []
    company_errors: list[dict[str, str]] = []
    outbox_results: list[dict[str, Any]] = []
    asset_results: list[dict[str, Any]] = []
    visited = 0
    remaining = 0
    for company in selected:
        if len(results) >= max_jobs:
            break
        visited += 1
        cursor.company_after = str(company.id)
        conn = None
        try:
            conn = open_ledger(company)
            _project_approval_jobs(company, conn)
            limit = min(max_per_company, max_jobs - len(results))
            after = cursor.schedule_after.get(str(company.id))
            base = (
                "SELECT id,created_by,next_due_date FROM trade_schedules WHERE active=1 AND next_due_date<=?"
            )
            if after:
                jobs = conn.execute(
                    base
                    + " AND (next_due_date>? OR (next_due_date=? AND id>?)) ORDER BY next_due_date,id LIMIT ?",
                    (today, after[0], after[0], after[1], limit),
                ).fetchall()
                if len(jobs) < limit:
                    jobs += conn.execute(
                        base
                        + " AND (next_due_date<? OR (next_due_date=? AND id<=?)) ORDER BY next_due_date,id LIMIT ?",
                        (today, after[0], after[0], after[1], limit - len(jobs)),
                    ).fetchall()
            else:
                jobs = conn.execute(base + " ORDER BY next_due_date,id LIMIT ?", (today, limit)).fetchall()
            # Release enumeration connection before refreshing native authority.
            jobs = [dict(row) for row in jobs]
            conn.close()
            conn = None
            for job in jobs:
                cursor.schedule_after[str(company.id)] = (job["next_due_date"], job["id"])
                creator = job["created_by"] if User.objects.filter(pk=job["created_by"]).exists() else None
                enqueue_job(
                    company,
                    kind="purchase_schedule",
                    source="trade_schedule",
                    event="purchase_due",
                    event_key=job["id"] + ":" + job["next_due_date"],
                    actor_id=creator,
                    payload={
                        "schedule_id": job["id"],
                        "due_date": job["next_due_date"],
                        "creator_id": job["created_by"],
                    },
                    available_at=clock,
                )
            JobCursor.objects.update_or_create(
                company=company,
                name="local_purchase",
                defaults={"position": {"after": cursor.schedule_after.get(str(company.id), [])}},
            )
            for _ in range(limit):
                claim = claim_job(company, kind="purchase_schedule", now=clock)
                if not claim:
                    break
                results.append(dispatch_claim(company, claim["id"], claim["lease_token"], now=clock))
            from .asset_jobs import run_company

            if len(asset_results) < max_jobs:
                asset_results.extend(
                    run_company(
                        company, clock=clock, limit=min(max_per_company, max_jobs - len(asset_results))
                    )
                )
            from .ledger_notifications import scan_company

            scan_company(company, max_events=max_per_company)
            for _ in range(min(max_per_company, max_jobs - len(outbox_results))):
                claim = claim_job(company, kind="outbox", now=clock)
                if not claim:
                    break
                outbox_results.append(dispatch_claim(company, claim["id"], claim["lease_token"], now=clock))
            conn = open_ledger(company)
            row = conn.execute(
                "SELECT COUNT(*) FROM trade_schedules WHERE active=1 AND next_due_date<=?", (today,)
            ).fetchone()
            remaining += int(row[0])
        except Exception as error:
            company_errors.append(
                {
                    "company_id": str(company.id),
                    "status": "failed",
                    "reason": "company_storage_or_audit_unavailable",
                    "outcome": "unconfirmed_check_schedule_history",
                    "error_type": type(error).__name__,
                }
            )
        finally:
            if conn is not None:
                conn.close()
    JobCursor.objects.update_or_create(
        company=None, name="local_purchase", defaults={"position": {"after": cursor.company_after}}
    )
    return {
        "as_of": today,
        "visited_companies": visited,
        "companies_not_visited": max(count - visited, 0),
        "remaining_due_observed": remaining,
        "results": results,
        "company_errors": company_errors,
        "posted": sum(
            item["status"] == "posted" and item.get("reason") != "recovered_existing_occurrence"
            for item in results
        ),
        "outbox_results": outbox_results,
        "asset_results": asset_results,
        "assets_posted": sum(
            item["status"] == "posted" and item.get("reason") != "recovered_existing_occurrence"
            for item in asset_results
        ),
        "durable_pending_observed": DurableJob.objects.filter(
            state__in=["pending", "retry", "blocked", "leased"]
        ).count(),
        "cursor": {"company_after": cursor.company_after, "schedule_after": cursor.schedule_after},
    }


def worker_loop(
    stop_event: Event,
    *,
    interval: int = 60,
    max_cycles: int | None = None,
    max_companies: int = 100,
    max_jobs: int = 100,
) -> list[dict[str, Any]]:
    """Caller owns thread/process lifecycle; never starts at import/WSGI load."""
    if not 60 <= interval <= 3600 or max_cycles is not None and not 1 <= max_cycles <= 10000:
        raise ValueError("Interval minimal 60 detik; batas siklus tidak valid.")
    if not 1 <= max_companies <= 1000 or not 1 <= max_jobs <= 1000:
        raise ValueError("Batas runner tidak valid.")
    summaries: list[dict[str, Any]] = []
    cycles = 0
    while not stop_event.is_set() and (max_cycles is None or cycles < max_cycles):
        close_old_connections()
        try:
            summary = run_once(max_companies=max_companies, max_jobs=max_jobs)
            # Keep bounded in-memory status even for a long-running local loop.
            summaries[:] = [summary]
        except Exception as error:
            summaries[:] = [
                {
                    "status": "failed",
                    "reason": "runner_storage_unavailable",
                    "error_type": type(error).__name__,
                }
            ]
        finally:
            close_old_connections()
        cycles += 1
        if max_cycles is not None and cycles >= max_cycles:
            break
        stop_event.wait(interval)
    return summaries


def _project_approval_jobs(company: Any, conn: Any) -> None:
    """Recover job projection from ledger truth after restart/lost acknowledgement."""
    from .job_models import DurableJob

    for job in DurableJob.objects.filter(company=company, state="waiting_approval", kind="purchase_schedule"):
        with transaction.atomic():
            Company.objects.select_for_update().get(pk=company.pk, active=True)
            _project_approval_job_locked(company, conn, job)


def _project_approval_job_locked(company: Any, conn: Any, job: Any) -> None:
    from .job_models import DurableJob

    request_id = job.result.get("approval_request_id")
    if not request_id:
        return
    execution = conn.execute(
        "SELECT result_json FROM approval_executions WHERE request_id=?", (request_id,)
    ).fetchone()
    terminal = conn.execute(
        "SELECT decision FROM approval_decisions WHERE request_id=? AND decision IN ('reject','cancel') ORDER BY rowid LIMIT 1",
        (request_id,),
    ).fetchone()
    request = conn.execute(
        "SELECT policy_id,dependency_hash FROM approval_requests WHERE id=?", (request_id,)
    ).fetchone()
    current = approvals.policy(conn)
    stale = bool(
        request
        and (
            not current
            or current["id"] != request["policy_id"]
            or not execution
            and approvals.dependencies(conn) != request["dependency_hash"]
        )
    )
    source = conn.execute(
        "SELECT document_id FROM trade_schedule_runs WHERE schedule_id=? AND due_date=?",
        (job.payload["schedule_id"], job.payload["due_date"]),
    ).fetchone()
    if source:
        state, reason, result = (
            "succeeded",
            "approved_occurrence_posted",
            {
                "status": "posted",
                "reason": "approved_occurrence_posted",
                "document_id": source[0],
                "approval_request_id": request_id,
            },
        )
    elif terminal or stale:
        state, reason, result = (
            "dead",
            "approval_" + (terminal[0] if terminal else "stale_requires_resubmit"),
            dict(job.result),
        )
        result.update(reason=reason, permanent=True)
    else:
        return
    with transaction.atomic():
        Company.objects.select_for_update().get(pk=company.pk)
        changed = DurableJob.objects.filter(pk=job.pk, company=company, state="waiting_approval").update(
            state=state, result=result, last_error="" if state == "succeeded" else reason
        )
        if changed:
            AuditEvent.objects.create(
                company=company,
                actor_id=job.actor_id,
                action="durable_job.approval_projected",
                payload={
                    "job_id": str(job.pk),
                    "approval_request_id": request_id,
                    "state": state,
                    "reason": reason,
                },
            )
