from __future__ import annotations

from django.conf import settings
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.http import HttpResponse, HttpResponseForbidden


class BodyLimitMiddleware:
    """Cache original multipart bytes before Django CSRF parses the POST stream."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST":
            try:
                if int(request.META.get("CONTENT_LENGTH") or 0) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE:
                    return HttpResponse("Form melebihi batas ukuran.", status=413)
                _ = request.body
            except (ValueError, RequestDataTooBig):
                return HttpResponse("Form melebihi batas ukuran.", status=413)
        return self.get_response(request)


class CompanyBoundaryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company_membership = None
        if request.user.is_authenticated:
            from .models import Membership

            selected = request.session.get("active_company")
            if selected:
                try:
                    request.company_membership = (
                        Membership.objects.select_related("company", "role")
                        .filter(
                            user=request.user,
                            company_id=selected,
                            active=True,
                            company__active=True,
                            role__company_id=selected,
                        )
                        .first()
                    )
                except (ValueError, TypeError, ValidationError):
                    return HttpResponseForbidden("Perusahaan sesi tidak valid.")
        return self.get_response(request)


class ResponsePolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Cache-Control"] = "no-store"
        response["X-Frame-Options"] = "DENY"
        response["Content-Security-Policy"] = (
            "default-src 'none'; manifest-src 'self'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response
