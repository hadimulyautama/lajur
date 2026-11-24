"""Hosted-only candidate. Entitlement provider intentionally denies all.

No production Console adapter exists. This must not enable hosted startup.
"""
from django.contrib import auth
from django.conf import settings
from django.db.models import F
from django.http import HttpResponseForbidden

from .hosted_access_candidate_nov16 import MembershipSnapshot, company_allowed

PUBLIC_STATIC = frozenset({
    '/static/manifest.webmanifest', '/static/lajur-icon-180.png', '/static/lajur-icon-192.png',
    '/static/lajur-icon-512.png', '/static/favicon.svg', '/static/layouts.css',
    '/static/app.css', '/static/django_runtime/native.css', '/static/app.js',
})


def entitlement_for_company(company_id, user_id):
    """Use only the once-installed server component; absent or failed denies."""
    from .runtime_services import entitlement
    return entitlement(company_id, user_id)


def allowed_memberships(user):
    from .models import Membership
    if not user.is_authenticated or user.is_active is not True:
        return []
    try:
        memberships = Membership.objects.filter(
            user=user, active=True, company__active=True, role__company_id=F("company_id")
        ).select_related("company", "role").order_by("company__name")
        result = []
        for member in memberships:
            snapshot = MembershipSnapshot(str(user.id), str(member.company_id), str(member.role.company_id),
                                          member.role.base_role, user.is_active, member.active,
                                          member.company.active)
            grant = entitlement_for_company(str(member.company_id), str(user.id))
            if company_allowed(str(user.id), str(member.company_id), snapshot, grant):
                result.append(member)
        return result
    except Exception:
        # A missing, unavailable or failing provider must never grant access.
        # Runtime observability and error classification are still required.
        return []


class HostedAdmissionMiddleware:
    """Candidate middleware: refresh membership and entitlement on each request.

    The caller must install this only in a hosted configuration. It is not
    registered in local settings or in the fail-closed hosted starter.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == '/health' and request.method == 'GET':
            return self.get_response(request)
        if not request.user.is_authenticated:
            if request.path == '/login' or request.path in PUBLIC_STATIC:
                return self.get_response(request)
            return HttpResponseForbidden('Akses belum tersedia.')
        if request.path == '/logout':
            return self.get_response(request)
        members = allowed_memberships(request.user)
        if not members:
            # Read-only canonical pilot GET/HEAD must not mutate sessions.
            # Authorization is still checked afresh for every request.
            if not getattr(settings,'LAJUR_CANONICAL_MANUAL_PROFILE',False) or request.method not in ('GET','HEAD'):
                auth.logout(request)
            return HttpResponseForbidden('Akses belum tersedia.')
        if request.path == '/companies/create':
            return HttpResponseForbidden('Akses belum tersedia.')
        allowed = {str(member.company_id) for member in members}
        if request.path == '/companies/switch':
            if request.method != 'POST' or request.POST.get('company_id') not in allowed:
                return HttpResponseForbidden('Akses belum tersedia.')
        elif request.path not in {'/login', '/companies'} and request.path not in PUBLIC_STATIC:
            if request.session.get('active_company') not in allowed:
                return HttpResponseForbidden('Akses belum tersedia.')
        return self.get_response(request)
