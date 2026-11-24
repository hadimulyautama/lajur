"""Staff-draft readiness: never substitute fixture or grant authority.

A healthy result is only for the configured draft slice. It does not assert
that the complete 0.27 ledger, reporting, ingress or production is ready.
"""
from django.http import HttpResponse
from django.views.decorators.http import require_GET
from . import draft_store


def draft_ready():
    try:
        from .registry import current_registry
        from .identity_target import verify_identity_registry
        from standalone_target_registry import server_role
        registry=current_registry()
        # This draft-only candidate accepts exactly the v1 registry class.
        # A v2 reader binding is never silently treated as draft-only.
        from verified_standalone import ServerRegistry, _validate
        if type(registry) is not ServerRegistry:
            return False
        _validate(registry)
        if not 1 <= len(registry.bindings) <= 8:
            return False
        verify_identity_registry(registry)
        for binding in registry.bindings:
            connection=server_role(registry.target,binding.role,binding.secret).open_connection()
            try:
                with connection.transaction():
                    draft_store._fence(connection,draft_store._Binding(binding.actor,binding.company,binding.role))
                    draft_store._check_account_scope(connection,binding.company)
            finally:
                connection.close()
        return True
    except Exception:
        return False


@require_GET
def ready(request):
    ok=draft_ready()
    response=HttpResponse('ready' if ok else 'not ready',status=200 if ok else 503,content_type='text/plain')
    response['Cache-Control']='no-store'
    return response
