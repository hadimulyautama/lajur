"""Read-only local membership review, NOT a hosted authority or commit fence."""
from uuid import UUID
from django.db import DatabaseError
from django_runtime.models import HostedAdminAdmission, Membership

def _canonical(value):
 try:return isinstance(value,str) and str(UUID(value))==value
 except (ValueError,TypeError,AttributeError):return False

def eligible(tenant_id,user_id):
 """Conservative review predicate: owner, or accountant with explicit admission."""
 if not _canonical(tenant_id) or not _canonical(user_id):return False
 try:
  m=Membership.objects.select_related('company','user','role').get(company_id=tenant_id,user_id=user_id)
  if not (m.active is True and m.user.is_active is True and m.company.active is True
          and str(m.role.company_id)==tenant_id):return False
  if m.role.base_role=='owner':return True
  if m.role.base_role!='accountant':return False
  return HostedAdminAdmission.objects.filter(membership_id=m.id,active=True).count()==1
 except (DatabaseError,ValueError,TypeError,Membership.DoesNotExist,Membership.MultipleObjectsReturned):
  return False
