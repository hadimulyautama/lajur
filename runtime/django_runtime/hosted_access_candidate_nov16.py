"""Unwired hosted admission prototype; caller-supplied fixtures are not auth.

This does not perform login, query membership, protect routes or enable startup.
Real request integration must fetch current membership and entitlement from
trusted sources. No Console connection or verification is implemented here.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class MembershipSnapshot:
    user_id: str
    company_id: str
    role_company_id: str
    base_role: str
    user_active: bool
    membership_active: bool
    company_active: bool


@dataclass(frozen=True)
class HostedAdminAssignment:
    """Explicit, independently supplied admission assignment; never an owner role."""
    console_company_id: int
    console_user_id: int
    tenant_id: str
    user_id: str
    active: bool


@dataclass(frozen=True)
class EntitlementSnapshot:
    company_id: str
    application: str
    enabled: bool
    admin_assignment: HostedAdminAssignment | None = None


@dataclass(frozen=True)
class StandaloneEntitlementSnapshot(EntitlementSnapshot):
    """Server-issued local pilot snapshot; posting still needs the ledger fence."""
    user_id: str = ""


def _canonical_id(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def company_allowed(user_id: str, company_id: str, membership: MembershipSnapshot | None,
                    entitlement: EntitlementSnapshot | None) -> bool:
    """Default deny unless both role and company application grant are present."""
    return bool(
        isinstance(membership, MembershipSnapshot) and isinstance(entitlement, EntitlementSnapshot)
        and _canonical_id(user_id) and _canonical_id(company_id)
        and membership.user_id == user_id and membership.company_id == company_id
        and membership.role_company_id == company_id
        and membership.user_active is True and membership.membership_active is True
        and membership.company_active is True
        and entitlement.company_id == company_id and entitlement.application == "lajur"
        and entitlement.enabled is True
        and (
            (type(entitlement) is StandaloneEntitlementSnapshot
             and entitlement.user_id == user_id
             and membership.base_role in {'owner', 'accountant'})
            or (type(entitlement) is EntitlementSnapshot and (membership.base_role == 'owner'
            or (membership.base_role == 'accountant'
                and isinstance(entitlement.admin_assignment, HostedAdminAssignment)
                and entitlement.admin_assignment.active is True
                and entitlement.admin_assignment.tenant_id == company_id
                and entitlement.admin_assignment.user_id == user_id
                and type(entitlement.admin_assignment.console_company_id) is int
                and 0 < entitlement.admin_assignment.console_company_id <= 2147483647
                and type(entitlement.admin_assignment.console_user_id) is int
                and 0 < entitlement.admin_assignment.console_user_id <= 2147483647)))
        )
    )


def login_allowed(user_id: str, entries: list[tuple[MembershipSnapshot, EntitlementSnapshot | None]]) -> bool:
    return any(company_allowed(user_id, member.company_id, member, entitlement)
               for member, entitlement in entries)
