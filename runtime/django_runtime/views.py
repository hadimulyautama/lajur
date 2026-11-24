from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import secrets
import sys
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib import auth
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import F, Q
from django.http import (
    HttpResponse,
    HttpResponseForbidden,
    HttpResponseRedirect,
    JsonResponse,
    StreamingHttpResponse,
)
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import render
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from lajur import __version__, security
from lajur import accounting as ac
from lajur.db import now
from lajur.db import transaction as ledger_transaction
from lajur.tenancy import MODULES, required_modules
from lajur.web import Application

from .models import AuditEvent, Company, CompanyRole, LoginAttempt, Membership, User
from .store import open_ledger

INSTANCE = secrets.token_hex(16)


def _landing(member):
    reads = member.role.permissions.get("read", [])
    if "*" in reads or "accounting" in reads:
        return "/"
    for module, destination in [
        ("reports", "/reports"),
        ("sales", "/trade?side=sale"),
        ("purchase", "/trade?side=purchase"),
        ("inventory", "/inventory"),
        ("assets", "/assets"),
        ("approvals", "/approvals"),
        ("bank", "/bank"),
        ("files", "/files"),
        ("staging", "/staging"),
        ("configuration", "/configuration"),
        ("masters", "/accounts"),
        ("audit", "/audit"),
    ]:
        if module in reads:
            return destination
    return "/companies"


def _native(request, template, context=None, status=200):
    member = getattr(request, "company_membership", None)
    values = {"landing_url": _landing(member) if member else "/companies", **(context or {})}
    return render(request, "django_runtime/" + template + ".html", values, status=status)


def csrf_failure(request, reason=""):
    return _native(
        request,
        "notice",
        {"title": "Formulir tidak bisa dikirim", "message": "Periksa perusahaan aktif, lalu buka kembali formulir dan coba lagi. Permintaan ini tidak diproses.", "landing_url": "/companies"},
        403,
    )


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect(
            _landing(request.company_membership) if request.company_membership else "/companies"
        )
    error, status = "", 200
    if request.method == "POST":
        email = request.POST.get("email", "").lower().strip()[:254]
        password = request.POST.get("password", "")
        identities = [
            hashlib.sha256(email.encode()).hexdigest(),
            hashlib.sha256(str(request.META.get("REMOTE_ADDR", "")).encode()).hexdigest(),
        ]
        cutoff = timezone.now() - timedelta(minutes=15)
        if any(
            LoginAttempt.objects.filter(identity_hash=x, attempted_at__gte=cutoff).count() >= 10
            for x in identities
        ):
            error, status = "Terlalu banyak percobaan. Coba kembali dalam 15 menit.", 429
        else:
            with transaction.atomic():
                user = auth.authenticate(request, email=email, password=password)
                hosted_member = None
                if user and getattr(settings, 'LAJUR_HOSTED_ACCESS_ENFORCED', False):
                    from .hosted_gate_candidate_nov16 import allowed_memberships
                    allowed = allowed_memberships(user)
                    hosted_member = allowed[0] if allowed else None
                    if hosted_member is None:
                        user = None
                if user:
                    # Native login stores Django's auth hash in its native session. A concurrent
                    # password reset changes that hash and invalidates old sessions on next request.
                    auth.login(request, user)
                    member = hosted_member if getattr(settings, 'LAJUR_HOSTED_ACCESS_ENFORCED', False) else (
                        Membership.objects.filter(
                            user=user,
                            active=True,
                            company__active=True,
                            role__company_id=F("company_id"),
                        )
                        .select_related("company")
                        .order_by("company__name")
                        .first()
                    )
                    if member:
                        request.session["active_company"] = str(member.company_id)
                    LoginAttempt.objects.filter(identity_hash=identities[0]).delete()
                    AuditEvent.objects.create(actor=user, action="native.login")
                    return HttpResponseRedirect(_landing(member) if member else "/companies")
                LoginAttempt.objects.filter(attempted_at__lt=cutoff).delete()
                LoginAttempt.objects.bulk_create([LoginAttempt(identity_hash=x) for x in identities])
            error, status = "Email atau kata sandi tidak sesuai.", 401
    return _native(
        request,
        "login",
        {
            "title": "Masuk",
            "error": error,
            "email": request.POST.get("email", ""),
        },
        status,
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        AuditEvent.objects.create(actor=request.user, action="native.logout")
    auth.logout(request)
    return HttpResponseRedirect("/login")


def _companies_page(request, error="", key=None, name="", status=200):
    members = list(
        Membership.objects.filter(
            user=request.user, active=True, company__active=True, role__company_id=F("company_id")
        )
        .select_related("company", "role")
        .order_by("company__name")
    )
    if getattr(settings, 'LAJUR_HOSTED_ACCESS_ENFORCED', False):
        from .hosted_gate_candidate_nov16 import allowed_memberships
        members = allowed_memberships(request.user)
    for member in members:
        member.selected = str(member.company_id) == request.session.get("active_company")
    return _native(
        request,
        "companies",
        {
            "title": "Perusahaan",
            "current_page": "companies",
            "memberships": members,
            "creation_key": key or secrets.token_urlsafe(24),
            "company_name": name,
            "error": error,
        },
        status,
    )


@require_GET
def companies_view(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    return _companies_page(request)


@require_POST
def create_company_view(request):
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Silakan masuk.")
    from .provisioning import provision_company

    name, key = request.POST.get("name", ""), request.POST.get("key", "")
    try:
        if set(request.POST) - {"name", "key", "csrfmiddlewaretoken"}:
            raise ValidationError(
                "Field pembuatan perusahaan tidak valid; identitas penyimpanan dibuat server."
            )
        company = provision_company(request.user, name, key)
    except (ValidationError, ac.ValidationError) as exc:
        return _companies_page(request, str(exc), key, name, 422)
    changed_company = request.session.get("active_company") != str(company.id)
    request.session["active_company"] = str(company.id)
    request.session.cycle_key()
    if changed_company:
        rotate_token(request)
    return HttpResponseRedirect("/")


@require_POST
def switch_company(request):
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Silakan masuk.")
    try:
        member = (
            Membership.objects.select_related("company", "role")
            .filter(
                user=request.user,
                company_id=request.POST.get("company_id"),
                active=True,
                company__active=True,
                role__company_id=F("company_id"),
            )
            .first()
        )
    except (ValueError, ValidationError):
        member = None
    if not member:
        return HttpResponseForbidden("Membership perusahaan tidak tersedia.")
    changed_company = request.session.get("active_company") != str(member.company_id)
    request.session["active_company"] = str(member.company_id)
    request.session.cycle_key()
    if changed_company:
        # Reject forms still open in another tab or restored by browser back.
        # Session rotation alone does not invalidate their Django CSRF tokens.
        rotate_token(request)
    AuditEvent.objects.create(actor=request.user, company=member.company, action="native.company.switch")
    return HttpResponseRedirect(_landing(member))


def _authorize(member, module, write=False):
    permissions = member.role.permissions
    allowed = permissions.get("write" if write else "read", [])
    if module not in allowed and "*" not in allowed:
        raise security.AccessDenied("Peran perusahaan tidak mengizinkan modul/tindakan ini.")


def _gate(request, initial):
    def authorize_domain(ledger, method, path, params, values):
        from hosted_feature_guard import restricted_path
        if restricted_path(path):
            raise security.AccessDenied("Fitur belum tersedia.")
        member = (
            Membership.objects.select_related("role", "company", "user")
            .filter(
                pk=initial.pk,
                user=request.user,
                active=True,
                company__active=True,
                role__company_id=initial.company_id,
            )
            .first()
        )
        if not member or member.role_id != initial.role_id or member.role.base_role != initial.role.base_role:
            raise security.AccessDenied("Membership/peran telah berubah. Muat ulang halaman.")
        if values.get("company_id") and str(values["company_id"]) != str(member.company_id):
            raise security.AccessDenied("Perusahaan ditentukan oleh sesi native, bukan payload.")
        # Domain navigation asks this callback for trusted GET-read hints. These
        # exact native URLs are routed by Django, not the domain module map;
        # their own endpoint guards remain authoritative. Never grant POST here.
        if method == "GET" and path in {"/companies", "/notifications", "/company/users", "/company/roles"}:
            if not request.user.is_authenticated or not member.user.is_active:
                raise security.AccessDenied("Identitas aktif diperlukan.")
            if path == "/companies":
                return
            if path == "/notifications":
                if any(
                    name in params or name in values
                    for name in {"company_id", "tenant_id", "actor_id", "recipient_id", "db_path"}
                ):
                    raise security.AccessDenied("Notifikasi mengikuti pemilik dan perusahaan sesi.")
                return
            if member.role.base_role != "owner":
                raise security.AccessDenied("Hanya pemilik perusahaan dapat membaca anggota/peran.")
            if params.get("company_id") and str(params["company_id"]) != str(member.company_id):
                raise security.AccessDenied("Perusahaan ditentukan oleh sesi.")
            _authorize(member, "users")
            return
        # A requester can follow/cancel/post their own immutable request using
        # their CURRENT source-module permissions. This does not grant access to
        # other requests or to company approval configuration.
        own_request = None
        if path.startswith("/approvals/") and path != "/approvals/policy":
            identity = path.strip("/").split("/")[1]
            own_request = ledger.execute(
                "SELECT command_json FROM approval_requests WHERE id=? AND requester_id=?",
                (identity, str(request.user.pk)),
            ).fetchone()
        if own_request:
            command = json.loads(own_request[0])
            if restricted_path(command.get("path")):
                raise security.AccessDenied("Fitur belum tersedia.")
            original_fields = command.get("fields", {})
            original_values = {name: items[0] for name, items in original_fields.items() if items}
            original_values["_columns"] = {
                name: items for name, items in original_fields.items() if name.startswith("line_")
            }
            for required in required_modules(ledger, command["path"], command["params"], original_values):
                _authorize(member, required, method == "POST")
            return
        for required in required_modules(ledger, path, params, values):
            editor = (path.startswith("/contracts/") and path.endswith("/amend")) or (
                path.startswith("/inventory/materials/")
                and path.rsplit("/", 1)[-1] in {"edit", "submit", "cancel"}
            )
            _authorize(member, required, method == "POST" or editor)

    return authorize_domain


@require_http_methods(["GET", "POST"])
def members_view(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    member = request.company_membership
    if not member or member.role.base_role != "owner":
        return HttpResponseForbidden("Hanya pemilik perusahaan terpilih dapat mengatur anggota/peran.")
    try:
        _authorize(member, "users", request.method == "POST")
    except security.AccessDenied as auth_error:
        return HttpResponseForbidden(str(auth_error))
    error = ""
    if request.method == "POST":
        try:
            if request.POST.get("company_id") and request.POST["company_id"] != str(member.company_id):
                return HttpResponseForbidden("Tidak boleh mengganti perusahaan melalui payload.")
            with transaction.atomic():
                Company.objects.select_for_update().get(pk=member.company_id)
                # Another owner may have revoked this request's actor while it
                # waited for the company lock. Middleware's snapshot cannot
                # authorize a queued write after that revocation commits.
                fresh = (
                    Membership.objects.filter(
                        pk=member.pk,
                        user=request.user,
                        user__is_active=True,
                        company_id=member.company_id,
                        active=True,
                        company__active=True,
                        role__company_id=F("company_id"),
                    )
                    .select_related("company", "role")
                    .first()
                )
                if not fresh or fresh.role.base_role != "owner":
                    return HttpResponseForbidden("Hak pemilik telah berubah. Muat ulang halaman.")
                try:
                    _authorize(fresh, "users", True)
                except security.AccessDenied as auth_error:
                    return HttpResponseForbidden(str(auth_error))
                member = fresh
                if request.path == "/company/roles":
                    name = ac.text(request.POST.get("name", ""), "Nama peran", 60)
                    if name in {"owner", "accountant", "viewer"}:
                        raise ValidationError("Peran sistem tidak dapat diubah.")
                    reads = [x.strip() for x in request.POST.get("read_modules", "").split(",") if x.strip()]
                    writes = [
                        x.strip() for x in request.POST.get("write_modules", "").split(",") if x.strip()
                    ]
                    base = request.POST.get("base_role", "viewer")
                    if (
                        not set(reads + writes).issubset(MODULES)
                        or base not in {"accountant", "viewer"}
                        or (base == "viewer" and writes)
                    ):
                        raise ValidationError("Modul atau peran dasar tidak valid.")
                    CompanyRole.objects.update_or_create(
                        company=member.company,
                        name=name,
                        defaults={"base_role": base, "permissions": {"read": reads, "write": writes}},
                    )
                    AuditEvent.objects.create(
                        actor=request.user,
                        company=member.company,
                        action="native.role.updated",
                        payload={"name": name, "base_role": base, "read": reads, "write": writes},
                    )
                else:
                    email = ac.text(request.POST.get("email", ""), "Email", 254).lower()
                    role = CompanyRole.objects.filter(
                        company=member.company, name=request.POST.get("role", "viewer")
                    ).first()
                    if not role:
                        raise ValidationError("Peran bukan milik perusahaan ini.")
                    person = User.objects.filter(email__iexact=email).first()
                    if not person:
                        password = request.POST.get("password", "")
                        validate_password(password)
                        person = User(email=email, name=ac.text(request.POST.get("name", ""), "Nama"))
                        person.set_password(password)
                        person.full_clean()
                        person.save()
                    old = (
                        Membership.objects.filter(company=member.company, user=person)
                        .select_related("role")
                        .first()
                    )
                    active = request.POST.get("active", "1") != "0"
                    if (
                        old
                        and old.active
                        and old.role.base_role == "owner"
                        and (role.base_role != "owner" or not active)
                        and Membership.objects.filter(
                            company=member.company, active=True, role__base_role="owner", user__is_active=True
                        ).count()
                        <= 1
                    ):
                        raise ValidationError("Perusahaan memerlukan minimal satu pemilik aktif.")
                    Membership.objects.update_or_create(
                        company=member.company, user=person, defaults={"role": role, "active": active}
                    )
                    AuditEvent.objects.create(
                        actor=request.user,
                        company=member.company,
                        action="native.membership.updated",
                        payload={"user_id": str(person.id), "role": role.name, "active": active},
                    )
            return HttpResponseRedirect(request.path)
        except (ValidationError, ac.ValidationError, IntegrityError) as exc:
            error = str(exc) if not isinstance(exc, IntegrityError) else "Identitas atau peran tidak valid."
    if request.GET.get("company_id") and request.GET["company_id"] != str(member.company_id):
        return HttpResponseForbidden("Perusahaan ditentukan oleh sesi.")
    members = (
        Membership.objects.filter(company=member.company)
        .select_related("user", "role")
        .order_by("user__name")
    )
    total = members.count()
    query = request.GET.get("q", "")[:200].strip()
    role_filter = request.GET.get("role", "")
    active_filter = request.GET.get("active", "any")
    roles = list(CompanyRole.objects.filter(company=member.company).order_by("name"))
    if query:
        members = members.filter(Q(user__name__icontains=query) | Q(user__email__icontains=query))
    if role_filter:
        valid_ids = {str(role.id) for role in roles}
        members = members.filter(role_id=role_filter) if role_filter in valid_ids else members.none()
    if active_filter in {"0", "1"}:
        members = members.filter(active=active_filter == "1")
    else:
        active_filter = "any"
    for role in roles:
        role.selected_filter = str(role.id) == role_filter
    context = {
        "title": "Anggota dan peran",
        "current_page": "members",
        "company": member.company,
        "members": members,
        "roles": roles,
        "total_members": total,
        "result_count": members.count(),
        "query": query,
        "active_filter": active_filter,
        "error": error,
        "available_modules": ", ".join(sorted(MODULES)),
        "read_modules": request.POST.get("read_modules", ",".join(sorted(MODULES))),
        "write_modules": request.POST.get("write_modules", ""),
        "role_name": request.POST.get("name", "") if request.path == "/company/roles" else "",
        "role_base": request.POST.get("base_role", "accountant"),
        "form_email": request.POST.get("email", ""),
        "form_name": request.POST.get("name", "") if request.path == "/company/users" else "",
        "form_role": request.POST.get("role", "viewer"),
        "form_active": request.POST.get("active", "1"),
    }
    partial = request.method == "GET" and request.headers.get("HX-Request") == "true"
    response = _native(request, "member_results" if partial else "members", context, 422 if error else 200)
    patch_vary_headers(response, ["HX-Request"])
    return response


@require_GET
def profile_view(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    members = (
        Membership.objects.filter(
            user=request.user, active=True, company__active=True, role__company_id=F("company_id")
        )
        .select_related("company", "role")
        .order_by("company__name")
    )
    if getattr(settings, 'LAJUR_HOSTED_ACCESS_ENFORCED', False):
        from .hosted_gate_candidate_nov16 import allowed_memberships
        members = allowed_memberships(request.user)
    return _native(
        request, "profile", {"title": "Profil saya", "current_page": "profile", "memberships": members}
    )


@require_http_methods(["GET", "POST"])
def password_view(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    error = ""
    if request.method == "POST":
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            password = request.POST.get("new_password", "")
            try:
                if not user.check_password(request.POST.get("old_password", "")):
                    raise ValidationError("Kata sandi lama tidak sesuai.")
                if password != request.POST.get("confirm_password"):
                    raise ValidationError("Konfirmasi kata sandi tidak sama.")
                validate_password(password, user)
                if len(password) > 256:
                    raise ValidationError("Kata sandi maksimal 256 karakter.")
                user.set_password(password)
                user.save(update_fields=["password"])
                AuditEvent.objects.create(actor=user, action="native.password.changed")
                auth.logout(request)
                return HttpResponseRedirect("/login")
            except ValidationError as exc:
                error = str(exc)
    return _native(
        request,
        "password",
        {"title": "Ganti kata sandi", "current_page": "profile", "error": error},
        422 if error else 200,
    )


@require_GET
def health_view(request):
    if getattr(settings, 'LAJUR_HOSTED_ACCESS_ENFORCED', False):
        from .hosted_readiness_candidate_nov16 import readiness_response
        return readiness_response()
    identity_pg = settings.DATABASES["default"]["ENGINE"].endswith("postgresql")
    ready = True
    try:
        companies = list(Company.objects.filter(active=True).order_by("id"))
        backends = {company.storage_backend for company in companies}
        pg_required = identity_pg or "postgresql" in backends
        backend = (
            "postgresql"
            if backends == {"postgresql"}
            else "sqlite-per-company"
            if not pg_required
            else "mixed"
        )
        if pg_required and not (Path(settings.LAJUR_STATE_DIR) / "postgres-runtime.json").is_file():
            ready = False
        else:
            checked = set()
            for company in companies:
                if company.storage_backend not in checked:
                    conn = open_ledger(company)
                    conn.close()
                    checked.add(company.storage_backend)
    except (DatabaseError, security.AccessDenied, OSError):
        ready = False
        backend = "postgresql" if identity_pg else "unavailable"
    return JsonResponse(
        {
            "app": "lajur",
            "runtime": "django",
            "local_job_runner_enabled": bool(getattr(settings, "LAJUR_LOCAL_JOBS_ENABLED", False)),
            "version": __version__,
            "pid": os.getpid(),
            "instance": INSTANCE,
            "identity_backend": "postgresql" if identity_pg else "sqlite",
            "domain_backend": backend,
            "domain_config_ready": ready,
        },
        status=200 if ready else 503,
    )


@require_GET
def native_static_view(request, name):
    allowed = {"native.css": "text/css", "htmx.min.js": "application/javascript"}
    if name not in allowed:
        return HttpResponse(status=404)
    return HttpResponse(
        (Path(__file__).parent / "static/django_runtime" / name).read_bytes(), content_type=allowed[name]
    )


@require_GET
def static_view(request, name):
    if name not in {
        "app.css",
        "app.js",
        "layouts.css",
        "live-profit.js",
        "favicon.svg",
        "manifest.webmanifest",
        "lajur-icon-180.png",
        "lajur-icon-192.png",
        "lajur-icon-512.png",
        "billing-print.css",
        "expense-print.css",
        "bank-print.css",
        "coa-print.css",
    }:
        return HttpResponse(status=404)
    mime = {
        "app.css": "text/css",
        "layouts.css": "text/css",
        "billing-print.css": "text/css",
        "expense-print.css": "text/css",
        "bank-print.css": "text/css",
        "coa-print.css": "text/css",
        "app.js": "application/javascript",
        "live-profit.js": "application/javascript",
        "favicon.svg": "image/svg+xml",
        "manifest.webmanifest": "application/manifest+json",
        "lajur-icon-180.png": "image/png",
        "lajur-icon-192.png": "image/png",
        "lajur-icon-512.png": "image/png",
    }[name]
    return HttpResponse((Path(settings.BASE_DIR) / "lajur/static" / name).read_bytes(), content_type=mime)


@require_http_methods(["GET", "POST"])
def domain_bridge(request, path=""):
    if not request.user.is_authenticated:
        return (
            HttpResponseRedirect("/login")
            if request.method == "GET"
            else HttpResponseForbidden("Silakan masuk.")
        )
    member = request.company_membership
    if not member:
        return (
            HttpResponseRedirect("/companies")
            if request.method == "GET"
            else HttpResponseForbidden("Membership perusahaan aktif tidak tersedia.")
        )
    if request.GET.get("company_id") and request.GET["company_id"] != str(member.company_id):
        return HttpResponseForbidden("Perusahaan ditentukan oleh sesi, bukan parameter URL.")
    if request.method == "POST" and not getattr(request, "csrf_processing_done", False):
        return HttpResponseForbidden("Permintaan belum diverifikasi native CSRF.")
    # Narrow review-only GET route; never fall back to the write bridge.
    if request.method == 'GET' and request.path.startswith('/contract-stages/') and request.path.endswith('/receive'):
        from .dp_readonly_route import dp_readonly_response
        return dp_readonly_response(request)
    token = secrets.token_urlsafe(32)
    csrf = get_token(request)
    conn = None
    response = None
    outcome_unknown = False
    standalone = False
    rejected_backend = False
    from lajur.shared_ledger_scoped import CommitOutcomeUnknown, SharedLedgerDenied
    try:
        conn = open_ledger(member.company)
        from lajur.shared_ledger_scoped import AuthorityFencedConnection
        from .standalone_manual_fence_review import StandaloneManualFence
        standalone = (type(conn) is AuthorityFencedConnection and
                      type(getattr(conn, '_authority_fence', None)) is StandaloneManualFence)
        if getattr(settings,'LAJUR_CANONICAL_MANUAL_PROFILE',False) and not standalone:
            rejected_backend = True
            raise security.AccessDenied('Akses transaksi tidak tersedia.')
        from contextlib import ExitStack
        with ExitStack() as bridge_stack:
            if standalone:
                bridge_stack.enter_context(ledger_transaction(conn))
                from .standalone_manual_bridge import validate_locked
                from lajur.standalone_bridge_context import server_scope
                actor = validate_locked(conn, request, member)
                bridge_stack.enter_context(server_scope(conn, actor, str(member.company_id), csrf))
            else:
                with ledger_transaction(conn):
                    conn.execute(
                        """INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES(?,?,?,'django-auth-only',?,1,?)
                        ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name,role=excluded.role,active=1""",
                        (
                            str(request.user.id),
                            request.user.email,
                            request.user.name,
                            member.role.base_role,
                            request.user.date_joined.isoformat(),
                        ),
                    )
                    conn.execute(
                        "INSERT INTO sessions VALUES(?,?,?,?,?)",
                        (security.digest(token), str(request.user.id), csrf, int(time.time()) + 300, now()),
                    )
            env = dict(request.META)
            env.update(
                {
                    "REQUEST_METHOD": request.method,
                    "PATH_INFO": request.path,
                    "QUERY_STRING": request.META.get("QUERY_STRING", ""),
                    "wsgi.input": io.BytesIO(request.body),
                    "CONTENT_LENGTH": str(len(request.body)),
                    "HTTP_COOKIE": "" if standalone else "lajur_session=" + token,
                    "HTTP_HOST": f"127.0.0.1:{request.get_port()}",
                    "lajur.framework_verified": True,
                    "lajur.authorize": _gate(request, member),
                    "lajur.connection_factory": lambda: conn,
                    "lajur.connection_owned": False,
                }
            )
            captured: dict[str, Any] = {}

            def start_response(status, headers):
                captured["status"] = int(status.split()[0])
                captured["headers"] = headers

            application = Application(
                Path(settings.LAJUR_STATE_DIR) / member.company.storage_key, int(request.get_port())
            )
            from .approval_gateway import native_gateway, standalone_manual_gateway_review

            # This candidate's manual-only route uses the ledger transaction fence.
            # The gateway independently validates kind, CSRF, binding and fence;
            # unsupported requests keep the legacy path and boundary denies them.
            gateway = (standalone_manual_gateway_review
                       if request.method == 'POST' and request.path == '/documents'
                       else native_gateway)
            with gateway(conn, member.company, application, request, _gate):
                body = application(env, start_response)
            if standalone and not isinstance(body, (list, tuple)):
                raise security.AccessDenied('Akses transaksi tidak tersedia.')
            headers = {
                key: value
                for key, value in captured["headers"]
                if key.lower() not in {"set-cookie", "content-length"}
            }
            content_type = headers.pop("Content-Type", "text/html; charset=utf-8")
            if content_type.startswith("text/html"):
                response = HttpResponse(
                    b"".join(body), status=captured["status"], content_type=content_type, headers=headers
                )
            else:
                response = StreamingHttpResponse(
                    body, status=captured["status"], content_type=content_type, headers=headers
                )
        if standalone:
            # A journal may have committed just as access was revoked. Recheck
            # under a fresh lock before returning a potentially revealing result.
            try:
                with ledger_transaction(conn):
                    conn._verify_binding()
            except SharedLedgerDenied:
                if request.method == 'POST' and response.status_code == 303:
                    response = HttpResponse(status=409)
                    from .session_cleanup import hide_result_after_denied_cleanup
                    hide_result_after_denied_cleanup(response)
                    return response
                raise
        return response
    except CommitOutcomeUnknown:
        # A generic result gives no document or amount and forbids replay; no
        # DB cleanup may run on the connection whose COMMIT is unknown.
        outcome_unknown = True
        logging.getLogger('lajur').warning('ledger_commit_outcome_unknown_response')
        response = HttpResponse(status=409)
        from .session_cleanup import hide_result_after_denied_cleanup
        hide_result_after_denied_cleanup(response)
        return response
    except security.AccessDenied as exc:
        response = HttpResponseForbidden(str(exc))
        return response
    except SharedLedgerDenied:
        # Narrow review-only manual fence: do not expose backend failure or
        # convert unknown COMMIT (handled above) into a retryable denial.
        from .standalone_manual_fence_review import StandaloneManualFence
        if (request.method != 'POST' or request.path != '/documents'
            or request.POST.getlist('kind') != ['manual'] or conn is None
            or type(getattr(conn, '_authority_fence', None)) is not StandaloneManualFence):
            raise
        response = HttpResponseForbidden('Akses transaksi tidak tersedia.')
        return response
    finally:
        if conn is not None:
            primary_error = sys.exc_info()[1]
            try:
                if rejected_backend:
                    # No temporary ledger session was created on this path.
                    # Never run legacy session cleanup against an unsupported backend.
                    if conn.in_transaction:
                        conn.rollback()
                elif outcome_unknown or isinstance(primary_error, CommitOutcomeUnknown):
                    # Connection outcome is unknown; do not issue another DB
                    # command or mask it with a cleanup exception.
                    logging.getLogger('lajur').warning('ledger_session_cleanup_deferred_commit_unknown')
                elif standalone:
                    # Django owns the session; no temporary ledger session exists.
                    if conn.in_transaction:
                        conn.rollback()
                else:
                    try:
                        if conn.in_transaction:
                            conn.rollback()
                        from .session_cleanup import clear_ledger_session
                        clear_ledger_session(conn, security.digest(token))
                    except (SharedLedgerDenied, CommitOutcomeUnknown) as cleanup_error:
                        # Preserve any primary exception; never retry uncertain
                        # cleanup or expose a formerly authorized response.
                        marker=('ledger_session_cleanup_commit_unknown' if isinstance(cleanup_error,CommitOutcomeUnknown)
                                else ('ledger_session_cleanup_denied_after_response' if primary_error is None and response is not None
                                      else 'ledger_session_cleanup_denied_during_failure'))
                        logging.getLogger('lajur').warning(marker)
                        if primary_error is None and response is not None:
                            from .session_cleanup import hide_result_after_denied_cleanup
                            hide_result_after_denied_cleanup(response)
                        elif primary_error is None:
                            raise
            finally:
                conn.close()
