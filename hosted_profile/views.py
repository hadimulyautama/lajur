"""Identity-only routes. No ledger connection, migration, or company setup."""
import hashlib
from datetime import timedelta
from django.contrib import auth
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect
from django.middleware.csrf import get_token, rotate_token
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django_runtime.models import AuditEvent, LoginAttempt, Membership


def page(body, status=200):
    response = HttpResponse(format_html('<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Lajur</title><main>{}</main></html>', body), status=status)
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def members(user):
    return Membership.objects.filter(user=user, active=True, company__active=True, role__company_id=F("company_id")).select_related("company", "role").order_by("company__name")


@require_http_methods(["GET", "POST"])
def login(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect("/companies")
    error, status = "", 200
    if request.method == "POST":
        email = request.POST.get("email", "").lower().strip()[:254]
        password = request.POST.get("password", "")
        identities = [hashlib.sha256(email.encode()).hexdigest(), hashlib.sha256(request.META.get("REMOTE_ADDR", "").encode()).hexdigest()]
        cutoff = timezone.now() - timedelta(minutes=15)
        if any(LoginAttempt.objects.filter(identity_hash=x, attempted_at__gte=cutoff).count() >= 10 for x in identities):
            error, status = "Terlalu banyak percobaan. Coba kembali dalam 15 menit.", 429
        else:
            with transaction.atomic():
                user = auth.authenticate(request, email=email, password=password)
                if user:
                    auth.login(request, user)
                    LoginAttempt.objects.filter(identity_hash=identities[0]).delete()
                    AuditEvent.objects.create(actor=user, action="native.login")
                    return HttpResponseRedirect("/companies")
                LoginAttempt.objects.filter(attempted_at__lt=cutoff).delete()
                LoginAttempt.objects.bulk_create([LoginAttempt(identity_hash=x) for x in identities])
            error, status = "Email atau kata sandi tidak sesuai.", 401
    return page(format_html('<h1>Masuk ke Lajur</h1><p>{}</p><form method="post"><input type="hidden" name="csrfmiddlewaretoken" value="{}"><label>Email <input name="email" type="email" required autocomplete="username"></label><label>Kata sandi <input name="password" type="password" required autocomplete="current-password"></label><button>Masuk</button></form>', error, get_token(request)), status)


@require_GET
def companies(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    token = get_token(request)
    options = format_html_join("", '<li><form method="post" action="/companies/switch"><input type="hidden" name="csrfmiddlewaretoken" value="{}"><input type="hidden" name="company_id" value="{}"><button>{} — {}</button></form></li>', ((token, m.company_id, m.company.name, m.role.get_base_role_display()) for m in members(request.user)))
    return page(format_html('<h1>Pilih perusahaan</h1><ul>{}</ul><form method="post" action="/logout"><input type="hidden" name="csrfmiddlewaretoken" value="{}"><button>Keluar</button></form>', options, token))


@require_POST
def switch(request):
    if not request.user.is_authenticated:
        return HttpResponseForbidden()
    import uuid
    try:
        company_id = uuid.UUID(request.POST.get("company_id", ""))
    except (ValueError, AttributeError):
        return HttpResponseForbidden()
    member = members(request.user).filter(company_id=company_id).first()
    if member is None:
        return HttpResponseForbidden()
    with transaction.atomic():
        request.session["active_company"] = str(member.company_id)
        request.session.cycle_key()
        rotate_token(request)
        AuditEvent.objects.create(actor=request.user, company=member.company, action="native.company.switch")
    return HttpResponseRedirect("/")


@require_GET
def landing(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login")
    import uuid
    try:
        company_id = uuid.UUID(request.session.get("active_company", ""))
    except (ValueError, AttributeError):
        return HttpResponseRedirect("/companies")
    member = members(request.user).filter(company_id=company_id).first()
    if not member:
        return HttpResponseRedirect("/companies")
    return page(format_html('<h1>Lajur</h1><p>Perusahaan: {}</p><p>Modul transaksi belum aktif.</p><a href="/companies">Ganti perusahaan</a>', member.company.name))


@require_POST
def logout(request):
    if request.user.is_authenticated:
        AuditEvent.objects.create(actor=request.user, action="native.logout")
    auth.logout(request)
    return HttpResponseRedirect("/login")
