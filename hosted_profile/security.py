from urllib.parse import urlsplit
from django.conf import settings
from django.http import HttpResponseForbidden


class CanonicalOrigin:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Railway's health probe has a distinct Host header. It can only
        # access the non-secret readiness status; business routes still
        # require the configured application host.
        if request.META.get("HTTP_HOST") == "healthcheck.railway.app":
            if request.path_info == "/ready" and request.method == "GET":
                return self.get_response(request)
            return HttpResponseForbidden()
        if request.get_host() != settings.HOST:
            return HttpResponseForbidden()
        if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            value = request.headers.get("Origin") or request.headers.get("Referer", "")
            try:
                parsed = urlsplit(value)
                valid = parsed.scheme == "https" and parsed.netloc == settings.HOST and not parsed.username and not parsed.password
                if request.headers.get("Origin"):
                    valid = valid and parsed.path == "" and not parsed.query and not parsed.fragment
            except ValueError:
                valid = False
            if not valid:
                return HttpResponseForbidden()
        return self.get_response(request)
