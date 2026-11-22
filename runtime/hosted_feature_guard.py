"""Fixed hosted-only restriction; no request, environment or flag can enable it."""
from contextvars import ContextVar
from django.http import HttpResponseNotFound

_hosted_scope = ContextVar("lajur_hosted_feature_scope", default=False)

def restricted_path(path):
    if not _hosted_scope.get():
        return False
    if not isinstance(path, str) or not path.startswith("/"):
        return True
    return (path.startswith("/staging") or path.startswith("/expense-imports")
            or path == "/catalog/import" or path.startswith("/catalog/import/")
            or path == "/api/v1/openapi.json" or path.startswith("/api/v1/openapi.json/")
            or path == "/settings/api" or path.startswith("/settings/api/"))

class HostedFeatureGuard:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        token = _hosted_scope.set(True)
        try:
            if restricted_path(request.path_info):
                response = HttpResponseNotFound("Tidak tersedia.")
                response["Cache-Control"] = "no-store"
                return response
            return self.get_response(request)
        finally:
            _hosted_scope.reset(token)
