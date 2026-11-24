"""Unwired, default-deny hosted request context candidate.

Place after hosted admission and company boundary middleware only after
review. It neither provisions a role nor enables startup or a provider.
"""
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from django.conf import settings
from django.http import HttpResponseForbidden
from lajur.security import AccessDenied


@dataclass(frozen=True)
class RequestBinding:
    user_id: str
    company_id: str


_binding = ContextVar("lajur_hosted_request_binding", default=None)


def require_binding(company_id):
    current = _binding.get()
    if not isinstance(current, RequestBinding) or current.company_id != str(company_id):
        raise AccessDenied("Akses perusahaan tidak tersedia.")
    return current


class HostedRequestBindingMiddleware:
    """Bind only a currently authorized membership for this request."""
    def __init__(self, get_response): self.get_response = get_response

    def __call__(self, request):
        token = _binding.set(None)
        try:
            if getattr(settings, "LAJUR_HOSTED_ACCESS_ENFORCED", None) is not True:
                return HttpResponseForbidden("Akses perusahaan tidak tersedia.")
            user = getattr(request, "user", None)
            membership = getattr(request, "company_membership", None)
            if user is None or not user.is_authenticated or membership is None:
                return self.get_response(request)
            uid, cid = str(user.id), str(membership.company_id)
            try:
                if str(UUID(uid)) != uid or str(UUID(cid)) != cid:
                    raise ValueError("invalid id")
                if (user.is_active is not True or membership.active is not True
                        or membership.company.active is not True
                        or str(membership.user_id) != uid
                        or str(membership.role.company_id) != cid
                        or request.session.get("active_company") != cid):
                    raise ValueError("invalid membership")
                from django_runtime.hosted_gate_candidate_nov16 import allowed_memberships
                permitted = [m for m in allowed_memberships(user)
                             if str(m.pk) == str(membership.pk)
                             and str(m.company_id) == cid and str(m.user_id) == uid]
                if len(permitted) != 1:
                    raise ValueError("unauthorized")
            except Exception:
                return HttpResponseForbidden("Akses perusahaan tidak tersedia.")
            _binding.set(RequestBinding(uid, cid))
            return self.get_response(request)
        finally:
            _binding.reset(token)
