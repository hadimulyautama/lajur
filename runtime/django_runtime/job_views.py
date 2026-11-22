"""Native tenant-scoped queue/inbox status, without raw payload or external send."""

from __future__ import annotations

from typing import Any

from django.core.paginator import InvalidPage, Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from .durable_jobs import active_member, retry_dead_job
from .job_models import DurableJob, LocalInbox
from .models import Company, Membership
from .outbox import mark_read


def _member(request: Any, *, jobs: bool = False) -> Any:
    selected = getattr(request, "company_membership", None)
    selectors = ["company_id", "tenant_id", "actor_id", "recipient_id", "db_path"]
    if (
        not request.user.is_authenticated
        or not selected
        or any(name in request.GET or name in request.POST for name in selectors)
    ):
        return None
    member = (
        Membership.objects.select_related("company", "role")
        .filter(
            pk=selected.pk,
            user=request.user,
            active=True,
            company__active=True,
            user__is_active=True,
            role__company_id=selected.company_id,
        )
        .first()
    )
    if not member:
        return None
    reads = member.role.permissions.get("read", [])
    return member if not jobs or "configuration" in reads or "*" in reads else None


def _page(request: Any, rows: Any) -> Any:
    value = request.GET.get("page", "1")
    if not str(value).isdigit() or not 1 <= int(value) <= 100000:
        raise InvalidPage("Halaman tidak valid.")
    return Paginator(rows, 25).page(int(value))


@require_GET
def jobs_view(request: Any) -> HttpResponse:
    member = _member(request, jobs=True)
    if not member:
        return HttpResponseForbidden("Keanggotaan/izin konfigurasi perusahaan diperlukan.")
    states = ["pending", "leased", "retry", "blocked", "waiting_approval", "succeeded", "dead"]
    state, kind = request.GET.get("state", ""), request.GET.get("kind", "")
    if (
        state
        and state not in states
        or kind
        and kind not in {"purchase_schedule", "asset_depreciation", "outbox"}
    ):
        return HttpResponse("Filter job tidak valid.", status=422)
    all_rows = DurableJob.objects.filter(company=member.company)
    rows = all_rows.select_related("actor").order_by("-created_at", "id")
    if state:
        rows = rows.filter(state=state)
    if kind:
        rows = rows.filter(kind=kind)
    try:
        page = _page(request, rows)
    except InvalidPage:
        return HttpResponse("Halaman tidak ditemukan.", status=404)
    writes = member.role.permissions.get("write", [])
    return render(
        request,
        "django_runtime/jobs.html",
        {
            "title": "Pekerjaan & outbox",
            "landing_url": "/",
            "current_page": "jobs",
            "company": member.company,
            "jobs_page": page,
            "states": states,
            "selected_state": state,
            "selected_kind": kind,
            "can_assets": "assets" in member.role.permissions.get("read", [])
            or "*" in member.role.permissions.get("read", []),
            "counts": list(all_rows.values("state").annotate(total=Count("id"))),
            "can_retry": member.role.base_role == "owner" and ("configuration" in writes or "*" in writes),
        },
    )


@require_POST
def retry_job_view(request: Any, identity: Any) -> HttpResponse:
    member = _member(request, jobs=True)
    if not member:
        return HttpResponseForbidden("Keanggotaan aktif diperlukan.")
    try:
        retry_dead_job(member.company, identity, request.user.pk)
    except PermissionError:
        return HttpResponseForbidden("Hanya pemilik berizin dapat mengulang dead letter.")
    except DurableJob.DoesNotExist:
        return HttpResponse("Job tidak ditemukan.", status=404)
    except ValueError:
        # Repeated POST/back must not expand retry allowance a second time.
        with transaction.atomic():
            company = Company.objects.select_for_update().get(pk=member.company_id)
            fresh = active_member(company, request.user.pk, "configuration")
            if not fresh or fresh.role.base_role != "owner":
                return HttpResponseForbidden("Izin telah berubah.")
            if not DurableJob.objects.filter(company=company, pk=identity).exists():
                return HttpResponse("Job tidak ditemukan.", status=404)
    response = HttpResponseRedirect("/company/jobs")
    response.status_code = 303
    return response


@require_GET
def inbox_view(request: Any) -> HttpResponse:
    member = _member(request)
    if not member:
        return HttpResponseForbidden("Keanggotaan aktif diperlukan.")
    rows = (
        LocalInbox.objects.select_related("outbox__job")
        .filter(Q(recipient=request.user) | Q(recipient__isnull=True), company=member.company)
        .order_by("-created_at", "id")
    )
    reads = member.role.permissions.get("read", [])
    if "*" not in reads:
        rows = rows.filter(outbox__job__required_module__in=reads)
    try:
        page = _page(request, rows)
    except InvalidPage:
        return HttpResponse("Halaman tidak ditemukan.", status=404)
    return render(
        request,
        "django_runtime/inbox.html",
        {
            "title": "Notifikasi lokal",
            "landing_url": "/",
            "current_page": "notifications",
            "company": member.company,
            "inbox_page": page,
        },
    )


@require_POST
def inbox_read_view(request: Any, identity: Any) -> HttpResponse:
    member = _member(request)
    if not member:
        return HttpResponseForbidden("Keanggotaan aktif diperlukan.")
    try:
        mark_read(member.company, request.user.pk, identity)
    except PermissionError:
        return HttpResponse("Notifikasi tidak ditemukan.", status=404)
    response = HttpResponseRedirect("/notifications")
    response.status_code = 303
    return response
