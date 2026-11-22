"""Native company profile UI; tenant identity only comes from validated session."""

from __future__ import annotations

import hashlib
import re
import secrets

from django.core.exceptions import ValidationError
from django.core.paginator import InvalidPage, Paginator
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect
from django.views.decorators.http import require_GET, require_http_methods

from lajur.security import AccessDenied

from .company_profile_models import CompanyLogo, CompanyProfileVersion
from .company_profile_services import (
    MAX_LOGO_BYTES,
    authorize_profile,
    profile_snapshot,
    save_profile,
    validate_logo,
)
from .views import _native

FIELDS = {"name", "email", "phone", "billing_address", "shipping_address", "country", "tax_number"}
SELECTORS = {"company_id", "tenant_id", "company", "database", "storage_key", "db_path"}


def _member(request, write=False):
    member = getattr(request, "company_membership", None)
    if not request.user.is_authenticated or not member:
        raise AccessDenied("Silakan pilih perusahaan dengan membership aktif.")
    if SELECTORS.intersection(request.GET) or SELECTORS.intersection(request.POST):
        raise AccessDenied("Perusahaan profil ditentukan oleh sesi, bukan parameter atau path penyimpanan.")
    return authorize_profile(request.user, member.company_id, write)


def _page(request, member, values=None, error="", status=200):
    data = profile_snapshot(member.company)
    if values:
        data.update(values)
    try:
        raw_page = request.GET.get("page", "1")
        if not re.fullmatch(r"[1-9][0-9]{0,8}", raw_page):
            raise InvalidPage("Invalid profile history page")
        versions = Paginator(
            CompanyProfileVersion.objects.filter(company=member.company)
            .select_related("actor")
            .order_by("-revision"),
            50,
        ).page(raw_page)
    except InvalidPage:
        return HttpResponse("Halaman histori profil tidak valid.", status=400)
    return _native(
        request,
        "company_profile",
        {
            "title": "Profil perusahaan",
            "current_page": "company-profile",
            "company": member.company,
            "profile": data,
            "can_write": member.role.base_role == "owner"
            and bool(set(member.role.permissions.get("write", [])).intersection({"configuration", "*"})),
            "key": request.POST.get("key", "") or secrets.token_urlsafe(24),
            "versions": versions,
            "error": error,
            "notice": "Profil tersimpan." if request.GET.get("saved") else "",
        },
        status,
    )


@require_http_methods(["GET", "POST"])
def company_profile_view(request):
    try:
        member = _member(request, request.method == "POST")
    except AccessDenied as error:
        return HttpResponseForbidden(str(error))
    if request.method == "GET":
        return _page(request, member)
    try:
        if (
            set(request.POST) - FIELDS - {"key", "revision", "remove_logo", "csrfmiddlewaretoken", "logo"}
            or set(request.FILES) - {"logo"}
            or any(len(items) != 1 for _, items in request.POST.lists())
            or len(request.FILES.getlist("logo")) > 1
            or "logo" in request.POST
            and (request.POST["logo"] != "" or "logo" in request.FILES)
        ):
            raise ValidationError("Field profil berulang/tidak dikenal ditolak.")
        revision = request.POST.get("revision", "")
        if not re.fullmatch(r"[0-9]{1,9}", revision) or request.POST.get("remove_logo", "0") not in {
            "0",
            "1",
        }:
            raise ValidationError("Revisi atau aksi logo tidak valid.")
        uploaded = request.FILES.get("logo")
        if uploaded and uploaded.size > MAX_LOGO_BYTES:
            raise ValidationError("Logo maksimal 1 MiB.")
        logo = validate_logo(uploaded.read(MAX_LOGO_BYTES + 1)) if uploaded else None
        version = save_profile(
            request.user,
            member.company_id,
            {field: request.POST.get(field, "") for field in FIELDS},
            request.POST.get("key", ""),
            int(revision),
            logo,
            request.POST.get("remove_logo") == "1",
        )
        return HttpResponseRedirect("/settings/company?saved=" + str(version.revision))
    except AccessDenied as error:
        return HttpResponseForbidden(str(error))
    except (ValidationError, IntegrityError) as error:
        message = (
            "; ".join(error.messages)
            if isinstance(error, ValidationError)
            else "Relasi/revisi profil tidak valid. Tidak ada perubahan yang disimpan."
        )
        # Keep the requested revision so retry never silently overwrites newer work.
        values = {field: request.POST.get(field, "") for field in FIELDS | {"revision"}}
        return _page(request, member, values, message, 422)


@require_GET
def company_profile_history(request, revision):
    try:
        member = _member(request)
    except AccessDenied as error:
        return HttpResponseForbidden(str(error))
    version = (
        CompanyProfileVersion.objects.filter(company=member.company, revision=revision)
        .select_related("actor")
        .first()
    )
    if not version:
        return HttpResponse(status=404)
    return _native(
        request,
        "company_profile_history",
        {
            "title": "Histori profil perusahaan",
            "current_page": "company-profile",
            "version": version,
            "profile": version.snapshot,
        },
    )


@require_GET
def company_logo_view(request, identity):
    try:
        member = _member(request)
    except AccessDenied as error:
        return HttpResponseForbidden(str(error))
    logo = CompanyLogo.objects.filter(company=member.company, pk=identity).first()
    if not logo:
        return HttpResponse(status=404)
    content = bytes(logo.content)
    if len(content) != logo.byte_length or hashlib.sha256(content).hexdigest() != logo.sha256:
        return HttpResponse("Logo tidak dapat dibaca dengan integritas yang valid.", status=409)
    suffix = "png" if logo.content_type == "image/png" else "jpg"
    response = HttpResponse(content, content_type=logo.content_type)
    response["Content-Disposition"] = 'inline; filename="company-logo.' + suffix + '"'
    response["X-Content-Type-Options"] = "nosniff"
    response["ETag"] = '"' + logo.sha256 + '"'
    return response
