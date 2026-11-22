"""Monthly completed-period discovery and native-authorized financial dispatch."""

from __future__ import annotations

import hashlib
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import F, Max, Q

from lajur import accounting as ac
from lajur import approvals, asset_scheduler
from lajur.db import transaction as ledger_transaction

from .models import AuditEvent, Company, Membership
from .store import open_ledger


def bound_authority(company: Company, user_id: Any) -> dict[str, str] | None:
    member = (
        Membership.objects.select_related("role", "user")
        .filter(
            company=company,
            user_id=user_id,
            active=True,
            user__is_active=True,
            company__active=True,
            role__company_id=F("company_id"),
        )
        .first()
    )
    if not member or member.role.base_role != "owner" or not isinstance(member.role.permissions, dict):
        return None
    writes = member.role.permissions.get("write", [])
    if (
        not isinstance(writes, list)
        or not all(isinstance(module, str) for module in writes)
        or not ("*" in writes or {"assets", "configuration"} <= set(writes))
    ):
        return None
    # These immutable administration events record transitions even if a role
    # is revoked and restored entirely between worker cycles. Direct DB/ORM
    # changes without those app events remain current-state checks only.
    epoch = (
        AuditEvent.objects.filter(company=company)
        .filter(
            Q(action="native.membership.updated", payload__user_id=str(user_id))
            | Q(action="native.role.updated", payload__name=member.role.name)
        )
        .aggregate(value=Max("id"))["value"]
        or 0
    )
    return {
        "membership_id": str(member.pk),
        "authority_hash": hashlib.sha256(
            ac.canonical(
                {
                    "role_id": str(member.role_id),
                    "base": member.role.base_role,
                    "permissions": member.role.permissions,
                    "administration_epoch": epoch,
                }
            ).encode()
        ).hexdigest(),
    }


def _actor(conn: Any, member: Membership) -> Any:
    conn.execute(
        "INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only',?,1,?) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name,role=excluded.role,active=1",
        (
            str(member.user_id),
            member.user.email,
            member.user.name,
            member.role.base_role,
            member.user.date_joined.isoformat(),
        ),
    )
    return conn.execute("SELECT * FROM users WHERE id=?", (str(member.user_id),)).fetchone()


def claim_block(company: Company, job: Any) -> dict[str, Any] | None:
    """Fresh authority before granting a lease; existing financial truth wins."""
    with closing(open_ledger(company)) as conn:
        if asset_scheduler.occurrence(conn, job.payload["asset_id"], job.payload["month"]):
            return None
        config = asset_scheduler.policy(conn)
        if not config["enabled"] or str(config["revision"]) != str(job.payload["revision"]):
            return {"status": "skipped", "reason": "configuration_disabled_or_revised", "permanent": True}
        if config["authority_revoked"]:
            return {"status": "skipped", "reason": "authorization_revoked", "permanent": True}
        authority = bound_authority(company, job.actor_id)
        if (
            not authority
            or config["actor_id"] != str(job.actor_id)
            or config["membership_id"] != authority["membership_id"]
            or config["authority_hash"] != authority["authority_hash"]
        ):
            asset_scheduler.revoke_authority(conn, config)
            return {"status": "skipped", "reason": "authorization_revoked", "permanent": True}
        if asset_scheduler.historical(conn, job.payload["asset_id"]):
            return {"status": "skipped", "reason": "historical_source_excluded", "permanent": True}
        item = asset_scheduler.assets.asset_summary(conn, job.payload["asset_id"])
        if (
            item["status"] != "active"
            or item["method"] == "none"
            or item["next_month"] != job.payload["month"]
        ):
            return {"status": "skipped", "reason": "asset_state_changed", "permanent": True}
    return None


def dispatch_asset(company: Company, job: Any, *, clock: datetime) -> dict[str, Any]:
    # Caller holds identity company/job locks; domain transaction serializes
    # against manual posts/correction and unique periods resolve lost ACKs.
    data = job.payload
    with closing(open_ledger(company)) as conn:
        if found := asset_scheduler.occurrence(conn, data["asset_id"], data["month"]):
            return {"status": "posted", "reason": "recovered_existing_occurrence", **found}
        config = asset_scheduler.policy(conn)
        if not config["enabled"] or str(config["revision"]) != str(data["revision"]):
            return {"status": "skipped", "reason": "configuration_disabled_or_revised", "permanent": True}
        if config["authority_revoked"]:
            return {"status": "skipped", "reason": "authorization_revoked", "permanent": True}
        authority = bound_authority(company, job.actor_id)
        if (
            not authority
            or config["actor_id"] != str(job.actor_id)
            or config["membership_id"] != authority["membership_id"]
            or config["authority_hash"] != authority["authority_hash"]
        ):
            asset_scheduler.revoke_authority(conn, config)
            return {"status": "skipped", "reason": "authorization_revoked", "permanent": True}
        try:
            ac.assert_open(conn, asset_scheduler.assets._month_end(data["month"]))
        except ac.ValidationError:
            return {"status": "skipped", "reason": "period_closed_or_locked"}
        if job.attempts > job.max_attempts:
            return {"status": "failed", "reason": "attempt_limit", "permanent": True}
        member = Membership.objects.select_related("role", "user").get(
            pk=config["membership_id"], company=company
        )
        from lajur.web import Application

        from .approval_gateway import native_gateway
        from .views import _gate

        app = Application(Path(settings.LAJUR_STATE_DIR) / company.storage_key, 8873)
        request = SimpleNamespace(method="POST", get_port=lambda: 8873)
        with ledger_transaction(conn), native_gateway(conn, company, app, request, _gate):
            actor = _actor(conn, member)
            key = (
                "auto_request_"
                + hashlib.sha256((str(job.pk) + ":" + str(job.max_attempts)).encode()).hexdigest()
            )
            fields = {"month": [data["month"]], "revision": [str(data["revision"])], "key": [key]}
            command = {
                "transport": "web",
                "path": "/assets/" + data["asset_id"] + "/auto-depreciate",
                "params": {},
                "fields": fields,
            }
            # Preview and final interpreter both use same service and fresh
            # native authority. No job-only proof or automatic decision exists.
            submit = (
                approvals.submit(
                    conn, actor, command, key, lambda: asset_scheduler.post_occurrence(conn, actor, data, key)
                )
                if approvals.enabled(conn)
                else None
            )
            if submit and submit.request_id:
                return {
                    "status": "approval_pending",
                    "reason": "awaiting_company_approval",
                    "approval_request_id": submit.request_id,
                }
            if not submit:
                asset_scheduler.post_occurrence(conn, actor, data, key)
            found = asset_scheduler.occurrence(conn, data["asset_id"], data["month"])
            if not found:
                raise ac.ValidationError("Otomatisasi tidak menghasilkan peristiwa periode.")
            return {"status": "posted", "reason": "completed", **found}


def project_waiting(company: Company, conn: Any) -> None:
    from .job_models import DurableJob, JobCursor

    config = asset_scheduler.policy(conn)
    cursor, _ = JobCursor.objects.get_or_create(
        company=company, name="asset_approval_projection", defaults={"position": {}}
    )
    after = cursor.position.get("after", "")
    rows = (
        DurableJob.objects.select_for_update()
        .filter(company=company, kind="asset_depreciation", state="waiting_approval")
        .order_by("id")
    )
    selected = list(rows.filter(id__gt=after)[:100]) if after else list(rows[:100])
    if after and len(selected) < 100:
        selected += list(rows.filter(id__lte=after)[: 100 - len(selected)])
    current = approvals.policy(conn)
    dependency_hash = approvals.dependencies(conn) if selected else None
    for job in selected:
        cursor.position = {"after": str(job.pk)}
        request_id = job.result.get("approval_request_id")
        found = asset_scheduler.occurrence(conn, job.payload["asset_id"], job.payload["month"])
        terminal = conn.execute(
            "SELECT decision FROM approval_decisions WHERE request_id=? AND decision IN ('reject','cancel') ORDER BY rowid LIMIT 1",
            (request_id,),
        ).fetchone()
        request = conn.execute(
            "SELECT policy_id,dependency_hash FROM approval_requests WHERE id=?", (request_id,)
        ).fetchone()
        stale = bool(
            not request
            or (
                not current
                or current["id"] != request["policy_id"]
                or dependency_hash != request["dependency_hash"]
            )
        )
        changed = (
            not config["enabled"]
            or config["authority_revoked"]
            or str(config["revision"]) != str(job.payload["revision"])
        )
        if found:
            job.state, reason = "succeeded", "recorded_occurrence_projected"
            job.result = {"status": "posted", "reason": reason, "approval_request_id": request_id, **found}
        elif terminal or stale or changed:
            job.state = "dead"
            reason = "approval_" + (
                terminal[0] if terminal else "configuration_changed" if changed else "stale_requires_resubmit"
            )
            job.result = {**job.result, "reason": reason, "permanent": True}
        else:
            continue
        job.last_error = "" if job.state == "succeeded" else reason
        job.save(update_fields=["state", "result", "last_error", "updated_at"])
        AuditEvent.objects.create(
            company=company,
            actor_id=job.actor_id,
            action="durable_job.asset_projected",
            payload={"job_id": str(job.pk), "state": job.state, "reason": reason},
        )
    cursor.save(update_fields=["position", "updated_at"])


def run_company(company: Company, *, clock: datetime, limit: int = 25) -> list[dict[str, Any]]:
    from .durable_jobs import claim_job, dispatch_claim, enqueue_job
    from .job_models import JobCursor

    if not 1 <= limit <= 100:
        raise ValueError("Batas aset tidak valid.")
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=company.pk)
        with closing(open_ledger(company)) as conn:
            project_waiting(company, conn)
            config = asset_scheduler.policy(conn)
            authority = bound_authority(company, config.get("actor_id")) if config["enabled"] else None
            valid = bool(
                authority
                and authority["membership_id"] == config["membership_id"]
                and authority["authority_hash"] == config["authority_hash"]
            )
            if config["enabled"] and not valid:
                asset_scheduler.revoke_authority(conn, config)
            if valid and not config["authority_revoked"]:
                through = asset_scheduler.due_through(config, clock=clock)
                cursor, _ = JobCursor.objects.get_or_create(
                    company=company, name="local_asset", defaults={"position": {}}
                )
                after = cursor.position.get("after", "")
                base = "SELECT asset_id,next_month FROM asset_profiles WHERE status='active' AND next_month>=? AND next_month<=?"
                rows = conn.execute(
                    base + " AND asset_id>? ORDER BY asset_id LIMIT ?",
                    (config["first_month"], through, after, limit),
                ).fetchall()
                if len(rows) < limit:
                    rows += conn.execute(
                        base + " AND asset_id<=? ORDER BY asset_id LIMIT ?",
                        (config["first_month"], through, after, limit - len(rows)),
                    ).fetchall()
                for row in rows:
                    cursor.position = {"after": row["asset_id"]}
                    if asset_scheduler.historical(conn, row["asset_id"]):
                        continue
                    enqueue_job(
                        company,
                        kind="asset_depreciation",
                        source="asset_monthly",
                        event="completed_month",
                        event_key=row["asset_id"] + ":" + row["next_month"] + ":r" + str(config["revision"]),
                        payload={
                            "asset_id": row["asset_id"],
                            "month": row["next_month"],
                            "revision": config["revision"],
                        },
                        actor_id=config["actor_id"],
                        required_module="assets",
                        available_at=clock,
                    )
                cursor.save(update_fields=["position", "updated_at"])
    results = []
    for _ in range(limit):
        claim = claim_job(company, kind="asset_depreciation", now=clock)
        if not claim:
            break
        results.append(dispatch_claim(company, claim["id"], claim["lease_token"], now=clock))
    return results
