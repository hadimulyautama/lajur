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
        # Bound the amount of work done by one probe. An unsupported registry
        # remains unready instead of silently omitting company bindings.
        if not 1 <= len(registry.bindings) <= 8 or len(registry.reader_bindings) > 8:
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
        if registry.reader_bindings:
            from .trial_balance_reader import _reader_guard
            for binding in registry.reader_bindings:
                connection=server_role(registry.target,binding.role,binding.secret).open_connection()
                try:
                    with connection.transaction():
                        connection.execute('SET TRANSACTION READ ONLY')
                        _reader_guard(connection,binding.actor,binding.company,binding.role)
                        rows=connection.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_draft_authority()').fetchall()
                        if (len(rows)!=1 or tuple(map(str,rows[0][:3]))!=(binding.actor,binding.company,binding.role)
                            or rows[0][3]!=connection.info.backend_pid or rows[0][4] is not True):
                            return False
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
