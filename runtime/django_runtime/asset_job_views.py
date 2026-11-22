"""Read-safe asset automation status and explicitly authorized configuration."""

from __future__ import annotations

from contextlib import closing
from typing import Any

from django.core import signing
from django.core.paginator import InvalidPage, Paginator
from django.db import transaction
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from lajur import accounting as ac
from lajur import asset_scheduler, fixed_assets
from lajur.db import uid
from lajur.security import AccessDenied

from .asset_jobs import _actor, bound_authority
from .job_models import DurableJob
from .job_views import _member
from .models import Company
from .store import open_ledger

FORM_SALT = "lajur.asset-automation.form.v1"
FORM_MAX_AGE = 8 * 60 * 60


def _intent(company: Any, user_id: Any, authority: Any, key: str, revision: str) -> dict[str, str]:
    return {
        "company": str(company.pk),
        "user": str(user_id),
        "membership": authority["membership_id"],
        "authority": authority["authority_hash"],
        "key": key,
        "revision": revision,
    }


def _reads(member: Any, module: str) -> bool:
    reads = member.role.permissions.get("read", [])
    return isinstance(reads, list) and (module in reads or "*" in reads)


@require_http_methods(["GET", "POST"])
def asset_automation(request: Any) -> HttpResponse:
    member = _member(request)
    if not member or not _reads(member, "assets"):
        return HttpResponseForbidden("Izin aset perusahaan aktif diperlukan.")
    status, error, notice = 200, "", ""
    # Same company lock as revocation and job dispatch. No authority from POST.
    with transaction.atomic():
        company = Company.objects.select_for_update().get(pk=member.company_id)
        authority = bound_authority(company, request.user.pk)
        editable = bool(authority and _reads(member, "configuration"))
        with closing(open_ledger(company)) as conn:
            config = asset_scheduler.policy(conn)
            values = dict(config)
            key = request.POST.get("key", "") if request.method == "POST" else uid()
            revision = (
                request.POST.get("expected_revision", "")
                if request.method == "POST"
                else str(config["revision"])
            )
            form_intent = request.POST.get("form_intent", "")
            if request.method == "POST":
                if not editable:
                    return HttpResponseForbidden("Owner dengan izin konfigurasi dan aset diperlukan.")
                try:
                    intent = signing.loads(form_intent, salt=FORM_SALT, max_age=FORM_MAX_AGE)
                except signing.BadSignature:
                    return HttpResponseForbidden("Formulir tidak berlaku. Buka ulang dari perusahaan aktif.")
                if intent != _intent(company, request.user.pk, authority, key, revision):
                    return HttpResponseForbidden(
                        "Formulir berasal dari konteks perusahaan atau otorisasi lain."
                    )
                if set(request.POST) - {
                    "csrfmiddlewaretoken",
                    "form_intent",
                    "key",
                    "expected_revision",
                    "enabled",
                    "timezone",
                    "first_month",
                    "reason",
                } or any(len(values) != 1 for _, values in request.POST.lists()):
                    return HttpResponse("Field konfigurasi tidak didukung.", status=422)
                values = {
                    key: request.POST.get(key, "")
                    for key in ["expected_revision", "enabled", "timezone", "first_month", "reason"]
                }
                try:
                    if values["enabled"] not in {"0", "1"}:
                        raise ac.ValidationError("Pilih status otomatisasi yang sah.")
                    actor = _actor(conn, member)
                    with asset_scheduler.authority_scope(
                        conn, lambda user_id: bound_authority(company, user_id)
                    ):
                        asset_scheduler.save_policy(
                            conn,
                            actor,
                            {**values, "enabled": values["enabled"] == "1"},
                            request.POST.get("key", ""),
                        )
                    response = HttpResponseRedirect("/assets/automation?saved=1")
                    response.status_code = 303
                    return response
                except (ac.ValidationError, AccessDenied) as exc:
                    status, error = 422, str(exc)
            elif request.GET.get("saved") == "1":
                notice = "Revisi konfigurasi tersimpan. Posting tetap mengikuti periode, izin dan approval."
            if request.method == "GET" and editable:
                form_intent = signing.dumps(
                    _intent(company, request.user.pk, authority, key, revision), salt=FORM_SALT
                )
            try:
                page_number = request.GET.get("page", "1")
                if not page_number.isdigit() or not 1 <= int(page_number) <= 100000:
                    raise InvalidPage("Halaman tidak valid.")
                count = conn.execute("SELECT COUNT(*) FROM asset_profiles").fetchone()[0]
                asset_page = Paginator(range(count), 25).page(page_number)
                rows = conn.execute(
                    "SELECT asset_id FROM asset_profiles ORDER BY asset_id LIMIT ? OFFSET ?",
                    (25, (asset_page.number - 1) * 25),
                ).fetchall()
                jobs_page = Paginator(
                    DurableJob.objects.filter(company=company, kind="asset_depreciation").order_by(
                        "-created_at", "id"
                    ),
                    25,
                ).page(request.GET.get("jobs_page", "1"))
                history_count = conn.execute("SELECT COUNT(*) FROM asset_scheduler_versions").fetchone()[0]
                history_page = Paginator(range(history_count), 25).page(request.GET.get("history_page", "1"))
            except InvalidPage:
                return HttpResponse("Halaman tidak ditemukan.", status=404)
            through = asset_scheduler.due_through(config)
            configured = bound_authority(company, config.get("actor_id")) if config.get("actor_id") else None
            valid = bool(
                not config["authority_revoked"]
                and configured
                and configured["membership_id"] == config.get("membership_id")
                and configured["authority_hash"] == config.get("authority_hash")
            )
            preview = []
            for row in rows:
                item = fixed_assets.asset_summary(conn, row[0])
                month = item["next_month"]
                if asset_scheduler.historical(conn, item["id"]):
                    state = "Arsip historis — tidak direplay"
                elif not month:
                    state = "Selesai / tidak disusutkan"
                elif not config["enabled"]:
                    state = "Nonaktif"
                elif not valid:
                    state = "Tertahan: otoritas konfigurasi berubah"
                elif month < config["first_month"]:
                    state = "Tertahan: backlog sebelum bulan awal; tinjau manual"
                elif month > through:
                    state = "Belum jatuh tempo"
                else:
                    state = "Jatuh tempo — akan diantrekan runner lokal"
                preview.append({"id": item["id"], "name": item["name"], "month": month, "state": state})
            history = list(
                conn.execute(
                    "SELECT v.revision,v.enabled,v.timezone,v.first_month,v.reason,v.created_at,r.created_at revoked_at FROM asset_scheduler_versions v LEFT JOIN asset_scheduler_revocations r ON r.version_id=v.id ORDER BY v.revision DESC LIMIT ? OFFSET ?",
                    (25, (history_page.number - 1) * 25),
                )
            )
            return render(
                request,
                "django_runtime/asset_automation.html",
                {
                    "title": "Otomatisasi penyusutan",
                    "landing_url": "/assets",
                    "company": company,
                    "config": config,
                    "values": values,
                    "editable": editable,
                    "error": error,
                    "notice": notice,
                    "key": key,
                    "form_intent": form_intent,
                    "through": through,
                    "first_default": values.get("first_month") or through,
                    "revision": revision,
                    "enabled_value": str(values.get("enabled", 0)),
                    "authority_valid": valid,
                    "preview": preview,
                    "asset_page": asset_page,
                    "jobs_page": jobs_page,
                    "history": history,
                    "history_page": history_page,
                    "can_approval": _reads(member, "approvals"),
                    "actor_id": str(request.user.pk),
                    "can_jobs": _reads(member, "configuration"),
                },
                status=status,
            )
