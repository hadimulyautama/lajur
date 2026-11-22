"""Unregistered server-only standalone composition. Never accepts request inputs.

Call only after dedicated-target and authority ACL attestation. This constructor
is inert: hosted bootstrap and readiness remain closed until those gates exist.
"""
from dataclasses import dataclass,field
from pathlib import Path
from uuid import UUID
from django_runtime.hosted_access_candidate_nov16 import StandaloneEntitlementSnapshot
from django_runtime.local_membership_standalone import eligible
from django_runtime.shared_ledger_service import make_bound_ledger
from django_runtime.standalone_manual_fence_review import StandaloneManualFence
from server_role_resolver import ServerRole,make_server_role_resolver
@dataclass(frozen=True,repr=False)
class StandalonePreparedRuntime:
    provider: object = field(repr=False)
    ledger: object = field(repr=False)


def prepare_standalone(*, entries, storage_root, specs):
    """Construct the actual admission reader and existing fenced ledger factory.

    Each entry is (actor UUID, company UUID, ServerRole) sourced from fixed,
    server-owned configuration. The resolver rechecks role/tenant on the real
    PG connection; it does not prove DB-target provenance or owner writer ACLs.
    """
    if type(entries) is not tuple or not entries or type(specs) is not dict or not isinstance(storage_root,Path) or not storage_root.is_absolute():
        raise ValueError('Standalone configuration unavailable')
    pairs={}; roles=set()
    try:
        for actor,company,entry in entries:
            if (type(actor) is not str or str(UUID(actor))!=actor or type(company) is not str
                or str(UUID(company))!=company or type(entry) is not ServerRole
                or (actor,company) in pairs or entry.role in roles):raise ValueError
            pairs[(actor,company)]=entry.role;roles.add(entry.role)
        def active(actor,company):
            return (actor,company) in pairs and eligible(company,actor) is True
        resolver=make_server_role_resolver(entries,active)
        def provider(company,actor):
            if active(actor,company):
                return StandaloneEntitlementSnapshot(company,'lajur',True,None,actor)
            return None
        ledger=make_bound_ledger(resolver,frozenset(roles),storage_root,specs,provider,fence=StandaloneManualFence())
        return StandalonePreparedRuntime(provider,ledger)
    except Exception:
        raise ValueError('Standalone configuration unavailable') from None


def prepare_standalone_dedicated(*, target, bindings, storage_root, specs):
    """Construct all pair openers from one fixed authenticated target.

    Values come solely from reviewed server assembly. This factory does not
    attest that the target is new or grant permission to provision it.
    """
    from standalone_target_registry import server_role
    if type(bindings) is not tuple or not bindings:
        raise ValueError('Standalone configuration unavailable')
    try:
        from pilot_catalog_guard import check_necessary_catalog
        def guarded_role(actor, company, role, secret):
            raw_role=server_role(target,role,secret)
            def open_catalog_checked():
                conn=None
                try:
                    conn=raw_role.open_connection()
                    evidence=check_necessary_catalog(conn,role,company,actor)
                    if evidence.necessary_checks_passed is not True or evidence.readiness is not False:
                        raise ValueError
                    return conn
                except Exception:
                    if conn is not None:
                        try:conn.close()
                        except Exception:pass
                    raise ValueError('Standalone configuration unavailable') from None
            return ServerRole(role,open_catalog_checked)
        entries=tuple((actor,company,guarded_role(actor,company,role,secret))
                      for actor,company,role,secret in bindings)
        return prepare_standalone(entries=entries,storage_root=storage_root,specs=specs)
    except Exception:
        raise ValueError('Standalone configuration unavailable') from None
