"""Review-only identity guard seam; requires an owner-supplied fixture function.

This module never selects a role/schema from request data and has no fallback.
The function is not installed by this candidate; hosted startup remains held.
"""
from django.db import DatabaseError, connection
from django.db.models import F
from lajur.security import AccessDenied
from hosted_request_binding import require_binding
from .models import Company, Membership

_DENIED='Akses perusahaan tidak tersedia.'


def lock_company_on_identity_transaction(company, request):
    """Acquire authority lock and re-read local status inside Django atomic()."""
    try:
        if connection.vendor != 'postgresql' or not connection.in_atomic_block:
            raise AccessDenied(_DENIED)
        binding=require_binding(company.pk)
        user=getattr(request,'user',None)
        if user is None or user.is_authenticated is not True or user.is_active is not True:
            raise AccessDenied(_DENIED)
        if binding.user_id != str(user.pk) or binding.company_id != str(company.pk):
            raise AccessDenied(_DENIED)
        # Fixed function, no client-selected arguments. Its authority-owned
        # implementation must lock and return its own session_user binding.
        with connection.cursor() as cursor:
            cursor.execute('SELECT actor_id, company_id FROM lajur_identity.lock_bound_company()')
            rows=cursor.fetchmany(2)
        if len(rows)!=1 or tuple(map(str,rows[0]))!=(binding.user_id,binding.company_id):
            raise AccessDenied(_DENIED)
        if not Company.objects.filter(pk=company.pk,active=True).exists():
            raise AccessDenied(_DENIED)
        if not Membership.objects.filter(user_id=user.pk,company_id=company.pk,active=True,
                user__is_active=True,company__active=True,role__company_id=F('company_id')).exists():
            raise AccessDenied(_DENIED)
    except (DatabaseError,TypeError,ValueError,AttributeError) as exc:
        raise AccessDenied(_DENIED) from exc
