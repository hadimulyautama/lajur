"""Server-bound PostgreSQL connection factory; no credential source or fallback.

This does not initialize schemas, install privileges or establish trust in the
resolver. Until reviewed real dependencies and guards are available, hosted
entry remains closed and this factory is an integration candidate only.
"""
from dataclasses import dataclass,field
from pathlib import Path
import re
from uuid import UUID
from hosted_request_binding import require_binding
from lajur.shared_ledger_scoped import open_shared_ledger
from lajur.authority_fence import AuthorityFence
from lajur.security import AccessDenied

@dataclass(frozen=True,repr=False)
class BoundRole:
    user_id: str
    company_id: str
    role: str
    active: bool
    open_dedicated: object=field(repr=False)


def _canonical(value):
    return isinstance(value,str) and str(UUID(value))==value


def _sync_bound_profile(conn,binding,company_id):
    # Re-read identity records; never use a profile supplied by the request.
    from .models import Membership
    membership=Membership.objects.select_related('company','role','user').get(
        company_id=company_id,user_id=binding.user_id,active=True,
        company__active=True,user__is_active=True,role__company_id=company_id)
    if str(membership.company_id)!=company_id or str(membership.user_id)!=binding.user_id:
        raise ValueError('identity changed')
    from .company_profile_services import projection_payload
    from lajur.document_snapshots import sync_company_projection
    payload=projection_payload(membership.company)
    if payload.get('company_id')!=company_id: raise ValueError('profile tenant mismatch')
    sync_company_projection(conn,payload)


def make_bound_ledger(resolve_authorized,allowed_roles,storage_root,specs,entitlement_provider,*,fence):
    if (not callable(resolve_authorized) or type(allowed_roles) is not frozenset or not allowed_roles
        or any(not isinstance(role,str) or not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}',role) for role in allowed_roles)
        or not isinstance(storage_root,Path) or not storage_root.is_absolute() or not isinstance(specs,dict)
        or not callable(entitlement_provider) or not isinstance(fence,AuthorityFence)):
        raise ValueError('Ledger configuration unavailable')
    def open_bound(company):
        conn=None
        try:
            company_id=str(company.id)
            if not _canonical(company_id): raise ValueError('invalid company')
            binding=require_binding(company_id)
            if not _canonical(binding.user_id): raise ValueError('invalid user')
            # Fresh remote decision plus local identity snapshot; do not open a
            # ledger when the decision has already been revoked or unavailable.
            # Cross-service revoke can still race after this check; it is not a lock.
            entitlement=entitlement_provider(company_id,binding.user_id)
            from .hosted_access_candidate_nov16 import EntitlementSnapshot
            if (not isinstance(entitlement,EntitlementSnapshot) or entitlement.enabled is not True
                or entitlement.company_id!=company_id or entitlement.application!='lajur'):
                raise ValueError('entitlement unavailable')
            grant=resolve_authorized(binding.user_id,company_id)
            if (not isinstance(grant,BoundRole) or grant.active is not True or grant.user_id!=binding.user_id
                or grant.company_id!=company_id or grant.role not in allowed_roles or not callable(grant.open_dedicated)):
                raise ValueError('binding unavailable')
            conn=open_shared_ledger(company_id,grant.role,grant.open_dedicated,storage_root,specs,fence=fence)
            row=conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
            if not row or row[0]!=company_id: raise ValueError('ledger tenant mismatch')
            # The isolated manual bridge validates its pre-provisioned profile
            # inside the same ledger transaction; never write it on open.
            from .standalone_manual_fence_review import StandaloneManualFence
            if type(fence) is not StandaloneManualFence:
                _sync_bound_profile(conn,binding,company_id)
            return conn
        except Exception as exc:
            if conn is not None: conn.close()
            raise AccessDenied('Penyimpanan tidak tersedia.') from exc
    return open_bound
