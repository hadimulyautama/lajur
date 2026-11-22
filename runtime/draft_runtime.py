"""Draft-only server composition, no posting writer or test provider."""
from pathlib import Path
from server_role_resolver import ServerRole
from standalone_target_registry import server_role
from standalone_release_composition import StandalonePreparedRuntime,prepare_standalone
from verified_standalone import _validate,_identity_connection,_identity_marker,_ledger_marker
from draft_catalog_guard import check_necessary_draft_catalog


def prepare_draft_runtime(registry):
    _validate(registry)
    _identity_marker(_identity_connection(),registry)
    entries=[]
    for binding in registry.bindings:
        opener=server_role(registry.target,binding.role,binding.secret)
        conn=opener.open_connection()
        try:
            _ledger_marker(conn,registry)
            with conn.transaction():
                check_necessary_draft_catalog(conn,binding.role,binding.company,binding.actor)
        finally:
            conn.close()
        entries.append((binding.actor,binding.company,ServerRole(binding.role,opener.open_connection)))
    components=prepare_standalone(entries=tuple(entries),storage_root=registry.storage_root,specs={})
    if type(components) is not StandalonePreparedRuntime:raise ValueError('Draft runtime unavailable')
    def provider(company,actor):
        try:
            _validate(registry)
            _identity_marker(_identity_connection(),registry)
            return components.provider(company,actor)
        except Exception:
            return None
    return StandalonePreparedRuntime(provider,components.ledger)
