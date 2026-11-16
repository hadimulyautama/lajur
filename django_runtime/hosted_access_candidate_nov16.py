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
class EntitlementSnapshot:
    company_id: str
    application: str
    enabled: bool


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
        and membership.company_active is True and membership.base_role == "owner"
        and entitlement.company_id == company_id and entitlement.application == "lajur"
        and entitlement.enabled is True
    )


def login_allowed(user_id: str, entries: list[tuple[MembershipSnapshot, EntitlementSnapshot | None]]) -> bool:
    return any(company_allowed(user_id, member.company_id, member, entitlement)
               for member, entitlement in entries)
