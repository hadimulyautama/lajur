"""Unwired server-only DP config validation; never a trust/readiness attestation.

No connection, secret, environment or request is accepted or opened here. UUID
references must be resolved by an independently reviewed server-only source.
Fresh authority/profile and catalog/fence checks remain caller obligations.
"""
from dataclasses import dataclass,field
from types import MappingProxyType
from uuid import UUID
import re
from hosted_request_binding import RequestBinding,require_binding
from lajur.security import AccessDenied
from .hosted_access_candidate_nov16 import EntitlementSnapshot,MembershipSnapshot,company_allowed
from .console_mapping_repository import LocalSnapshot
from .dp_snapshot_review import TrustedProfileEvidence

_ROLE=re.compile(r'[a-z][a-z0-9_]{0,62}\Z')
_HASH=re.compile(r'[0-9a-f]{64}\Z')
_SEAL=object()

def _uuid(value):
    try:return type(value) is str and str(UUID(value))==value
    except (TypeError,ValueError,AttributeError):return False

def _role(value):
    return (type(value) is str and bool(_ROLE.fullmatch(value)) and not value.startswith('pg_')
            and value not in {'postgres','public','root'})

def _console_id(value):return type(value) is int and 0<value<=2147483647

@dataclass(frozen=True,repr=False)
class ServerDPBinding:
    actor_id: str=field(repr=False)
    company_id: str=field(repr=False)
    console_company_id: int=field(repr=False)
    console_user_id: int=field(repr=False)
    target_ref: str=field(repr=False)
    reader_role: str=field(repr=False)
    writer_role: str=field(repr=False)
    reader_credential_ref: str=field(repr=False)
    writer_credential_ref: str=field(repr=False)

@dataclass(frozen=True,repr=False)
class ValidatedDPPlan:
    _bindings: object=field(repr=False)
    _seal: object=field(repr=False)


def validate_server_plan(bindings, approved_targets, approved_roles):
    """Validate typed, immutable server configuration; no external side effects.

    Target and credential references are UUID handles, not DSNs or secret values.
    Role/target approval sets are supplied by trusted server composition. Neither
    a parsed plan nor these sets prove a real DB role, identity, grant or lock.
    """
    try:
        if type(bindings) is not tuple or not bindings or type(approved_targets) is not frozenset or not approved_targets or type(approved_roles) is not frozenset or not approved_roles:raise ValueError()
        if any(not _uuid(x) for x in approved_targets) or any(not _role(x) for x in approved_roles):raise ValueError()
        pinned={};roles=set();credentials=set();company_ids={};user_ids={}
        for b in bindings:
            if type(b) is not ServerDPBinding or not all(_uuid(x) for x in (b.actor_id,b.company_id,b.target_ref,b.reader_credential_ref,b.writer_credential_ref)):raise ValueError()
            if not _console_id(b.console_company_id) or not _console_id(b.console_user_id) or b.target_ref not in approved_targets:raise ValueError()
            if not _role(b.reader_role) or not _role(b.writer_role) or b.reader_role not in approved_roles or b.writer_role not in approved_roles:raise ValueError()
            if b.reader_role==b.writer_role or b.reader_credential_ref==b.writer_credential_ref or b.reader_role in roles or b.writer_role in roles or b.reader_credential_ref in credentials or b.writer_credential_ref in credentials:raise ValueError()
            key=(b.actor_id,b.company_id)
            if key in pinned:raise ValueError()
            if (b.company_id in company_ids and company_ids[b.company_id]!=b.console_company_id) or (b.actor_id in user_ids and user_ids[b.actor_id]!=b.console_user_id):raise ValueError()
            if any(k!=b.company_id and v==b.console_company_id for k,v in company_ids.items()) or any(k!=b.actor_id and v==b.console_user_id for k,v in user_ids.items()):raise ValueError()
            company_ids[b.company_id]=b.console_company_id;user_ids[b.actor_id]=b.console_user_id
            roles.update((b.reader_role,b.writer_role));credentials.update((b.reader_credential_ref,b.writer_credential_ref));pinned[key]=b
        return ValidatedDPPlan(MappingProxyType(pinned),_SEAL)
    except Exception:raise AccessDenied('Konfigurasi layanan tidak tersedia.') from None


def validate_current_binding(plan,binding,local,entitlement,authoritative_profile,ledger_profile):
    """Reject inconsistent current server snapshots; never obtain or attest them.

    The caller must fetch current Flow authorization and lock authoritative
    profile itself, hold that lock, and verify DB catalog/role/fence on the
    actual connection. Equal value objects alone cannot prove freshness or lock.
    """
    try:
        if type(plan) is not ValidatedDPPlan or plan._seal is not _SEAL or type(binding) is not RequestBinding or type(local) is not LocalSnapshot or type(entitlement) is not EntitlementSnapshot:raise ValueError()
        if require_binding(binding.company_id)!=binding:raise ValueError()
        b=plan._bindings.get((binding.user_id,binding.company_id))
        if type(b) is not ServerDPBinding or local.console_company_id!=b.console_company_id or local.console_user_id!=b.console_user_id or type(local.membership) is not MembershipSnapshot:raise ValueError()
        if not company_allowed(binding.user_id,binding.company_id,local.membership,entitlement):raise ValueError()
        if local.membership.base_role=='accountant':
            assignment=entitlement.admin_assignment
            if local.explicit_admin is not True or assignment is None or (assignment.console_company_id,assignment.console_user_id)!=(b.console_company_id,b.console_user_id):raise ValueError()
        for p in (authoritative_profile,ledger_profile):
            if type(p) is not TrustedProfileEvidence or p.company_id!=binding.company_id or type(p.revision) is not int or p.revision<0 or type(p.sha256) is not str or not _HASH.fullmatch(p.sha256):raise ValueError()
        if authoritative_profile!=ledger_profile:raise ValueError()
        return b
    except Exception:raise AccessDenied('Akses perusahaan tidak tersedia.') from None
