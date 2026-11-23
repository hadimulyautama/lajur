"""Resolve company and draft UI rights from the authenticated server session.

This is not an authority fence for a database write. Mutations remain disabled
until the database rechecks the same actor and company in its transaction.
"""
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import F
from django_runtime.models import HostedAdminAdmission, Membership


def active_membership(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    try:
        raw = request.session.get("active_company", "")
        company_id = UUID(raw)
        if str(company_id) != raw:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise PermissionDenied from None
    member = (Membership.objects.select_related("user", "company", "role")
              .filter(user_id=user.pk, active=True, user__is_active=True,
                      company_id=company_id, company__active=True,
                      role__company_id=F("company_id")).first())
    if member is None or member.role.base_role not in {"owner", "accountant", "viewer"}:
        raise PermissionDenied
    return member


def draft_access(member):
    """Return (can_view, can_edit) for display; the DB must enforce writes."""
    permissions = member.role.permissions
    if type(permissions) is not dict:
        return False, False
    def permits(name):
        value = permissions.get(name)
        return type(value) is list and all(type(item) is str for item in value) and bool({"*", "accounting"}.intersection(value))
    view = permits("read")
    if member.role.base_role == "viewer":
        return view, False
    # The database fence requires an explicit active admission for both owner
    # and accountant. A UI decision must not promise a write it will refuse.
    allowed_role = (member.role.base_role in {"owner", "accountant"} and
        HostedAdminAdmission.objects.filter(membership_id=member.pk, active=True).exists())
    return view, bool(view and allowed_role and permits("write"))
