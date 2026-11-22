"""Local identity bindings; Console remains authoritative for product access."""
from dataclasses import dataclass
from uuid import UUID
from django.db import DatabaseError
from .hosted_access_candidate_nov16 import MembershipSnapshot,HostedAdminAssignment,company_allowed
from .hosted_console_binding_candidate_nov16 import CompanyBinding,UserBinding,resolve_grant
from .models import ConsoleCompanyBinding,ConsoleUserBinding,HostedAdminAdmission,Membership


@dataclass(frozen=True)
class LocalSnapshot:
    membership: MembershipSnapshot
    console_company_id: int
    console_user_id: int
    explicit_admin: bool


def _canonical(value):
    try:return isinstance(value,str) and str(UUID(value))==value
    except (ValueError,TypeError,AttributeError):return False


class MappingRepository:
    """Read only locally-scoped identity rows; never infer from names or email."""
    def snapshot(self,tenant_id,user_id):
        if not _canonical(tenant_id) or not _canonical(user_id):return None
        try:
            member=Membership.objects.select_related('company','user','role').get(company_id=tenant_id,user_id=user_id)
            cb=ConsoleCompanyBinding.objects.get(company_id=tenant_id,active=True)
            ub=ConsoleUserBinding.objects.get(user_id=user_id,active=True)
            if (ConsoleCompanyBinding.objects.filter(console_id=cb.console_id).count()!=1
                or ConsoleUserBinding.objects.filter(console_id=ub.console_id).count()!=1):return None
            membership=MembershipSnapshot(str(member.user_id),str(member.company_id),str(member.role.company_id),
                member.role.base_role,member.user.is_active,member.active,member.company.active)
            if (membership.user_id!=user_id or membership.company_id!=tenant_id
                or membership.role_company_id!=tenant_id or membership.user_active is not True
                or membership.membership_active is not True or membership.company_active is not True):return None
            is_admin=HostedAdminAdmission.objects.filter(membership_id=member.id,active=True).count()==1
            return LocalSnapshot(membership,cb.console_id,ub.console_id,is_admin)
        except (DatabaseError,ValueError,TypeError,Membership.DoesNotExist,Membership.MultipleObjectsReturned,
                ConsoleCompanyBinding.DoesNotExist,ConsoleCompanyBinding.MultipleObjectsReturned,
                ConsoleUserBinding.DoesNotExist,ConsoleUserBinding.MultipleObjectsReturned):
            return None

    def membership_active(self,user_id,tenant_id):
        """Local status only; never represents a Console product grant."""
        return self.snapshot(tenant_id,user_id) is not None

    def entitlement(self,tenant_id,user_id,read_permission):
        if not callable(read_permission):return None
        before=self.snapshot(tenant_id,user_id)
        if before is None:return None
        try:
            result=read_permission(before.console_company_id,before.console_user_id)
            after=self.snapshot(tenant_id,user_id)
            if before!=after:return None
            assignment=(HostedAdminAssignment(before.console_company_id,before.console_user_id,tenant_id,user_id,True)
                        if before.explicit_admin else None)
            grant=resolve_grant(tenant_id,user_id,
                [CompanyBinding(before.console_company_id,tenant_id,True)],
                [UserBinding(before.console_user_id,user_id,True)],lambda _c,_u:result,
                lambda *_:assignment)
            return grant if company_allowed(user_id,tenant_id,before.membership,grant) else None
        except Exception:
            return None
