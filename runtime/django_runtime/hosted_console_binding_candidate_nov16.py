"""Candidate identity-binding contract, not an authenticated Console adapter.

The caller and resolver must ultimately be trusted server-side sources. No
HTTP payload, email, company display name, bearer or process-global role is an
identity binding. This module is not connected to production or startup.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from .hosted_access_candidate_nov16 import EntitlementSnapshot, HostedAdminAssignment


@dataclass(frozen=True)
class CompanyBinding:
    console_company_id: int
    lajur_tenant_id: str
    active: bool


@dataclass(frozen=True)
class UserBinding:
    console_user_id: int
    lajur_user_id: str
    active: bool


def _valid_integer(value: object) -> bool:
    return type(value) is int and 0 < value <= 2147483647


def _valid_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def _unique(records, local_key: str, external_key: str, local_id: str):
    matches = [row for row in records if getattr(row, local_key, None) == local_id]
    if len(matches) != 1:
        return None
    row = matches[0]
    remote = getattr(row, external_key, None)
    if (getattr(row, 'active', None) is not True or not _valid_integer(remote)
            or sum(getattr(x, external_key, None) == remote for x in records) != 1):
        return None
    return remote


def resolve_grant(tenant_id: str, user_id: str, companies: list[CompanyBinding],
                  users: list[UserBinding], read_permission, read_admin_assignment=None) -> EntitlementSnapshot | None:
    """Only explicit one-to-one bindings can reach a server-supplied reader.

    read_permission is a synchronous boundary around a future authenticated,
    current source. Its response must match the minimal v1 contract; no role,
    company or user is inferred from the body. The source must independently
    bind the verified service to the requested company/user pair. This does not
    authenticate that reader or change Lajur role/action permissions.
    """
    if not _valid_uuid(tenant_id) or not _valid_uuid(user_id):
        return None
    try:
        company = _unique(companies, 'lajur_tenant_id', 'console_company_id', tenant_id)
        user = _unique(users, 'lajur_user_id', 'console_user_id', user_id)
        if company is None or user is None:
            return None
        response = read_permission(company, user)
        if type(response.status) is not int or response.status != 200:
            return None
        body = response.body()
        if (type(body) is not dict or set(body) != {'version', 'allowed'}
                or body['version'] != 'hmu.lajur.permission.v1' or body['allowed'] is not True):
            return None
        assignment = read_admin_assignment(company, user, tenant_id, user_id) if read_admin_assignment else None
        if assignment is not None and (
            not isinstance(assignment, HostedAdminAssignment)
            or assignment.console_company_id != company or type(assignment.console_company_id) is not int
            or assignment.console_user_id != user or type(assignment.console_user_id) is not int
            or assignment.tenant_id != tenant_id or assignment.user_id != user_id
        ):
            return None
        return EntitlementSnapshot(tenant_id, 'lajur', True, assignment)
    except Exception:
        return None
