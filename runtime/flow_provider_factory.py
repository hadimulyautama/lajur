"""Provider composition only; does not create trust, credentials or transport.

Callers must inject an authenticated Flow reader and authoritative mappings.
This is not registered at startup and has no default source or network path.
"""
from django_runtime.hosted_console_binding_candidate_nov16 import resolve_grant


def make_repository_provider(repository, read_permission):
    """Use the local binding reader; it cannot supply the Flow decision."""
    from django_runtime.console_mapping_repository import MappingRepository
    if not isinstance(repository,MappingRepository) or not callable(read_permission):
        raise ValueError('Authority dependencies unavailable')
    def provider(tenant_id,user_id):
        return repository.entitlement(tenant_id,user_id,read_permission)
    return provider


def make_provider(*, company_bindings, user_bindings, read_permission, read_admin_assignment):
    if not all(callable(item) for item in (company_bindings,user_bindings,read_permission,read_admin_assignment)):
        raise ValueError("All authority dependencies are required")

    def provider(tenant_id, user_id):
        try:
            companies=list(company_bindings())
            users=list(user_bindings())
            return resolve_grant(tenant_id,user_id,companies,users,read_permission,read_admin_assignment)
        except Exception:
            return None
    return provider
