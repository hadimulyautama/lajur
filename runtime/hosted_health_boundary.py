"""Process liveness and fail-closed readiness; no business route is enabled."""
from django.http import JsonResponse
from django_runtime import hosted_readiness_candidate_nov16 as probes
from hosted_volume_evidence import storage_ready
import os


def release_invariants_verified():
    # Explicit hold until full ledger, ingress and release gates are reviewed.
    return False


def ready():
    try:
        return all(check() is True for check in (
            lambda: storage_ready(os.environ),
            probes.identity_and_ledger_verified,
            probes.entitlement_provider_verified,
            probes.persistent_storage_verified,
            release_invariants_verified,
        ))
    except Exception:
        return False


class HostedHealthBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'GET' and request.path == '/live':
            response = JsonResponse({'status': 'alive'}, status=200)
        elif request.method == 'GET' and request.path == '/ready':
            available = ready()
            response = JsonResponse({'status': 'ready' if available else 'not ready'}, status=200 if available else 503)
        else:
            # Never enable business requests from scaffolded readiness checks.
            response = JsonResponse({'status': 'not ready'}, status=503)
        response['Cache-Control'] = 'no-store'
        return response
