"""Unregistered manual-only bridge validation; no per-request ledger writes."""
import hashlib
import json
import re
from uuid import UUID
from lajur.security import AccessDenied
from lajur import document_snapshots
from hosted_request_binding import require_binding

_DRAFT=re.compile(r'/manual-drafts/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z')
_DETAIL=re.compile(r'/documents/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z')
_FIELDS=('name','email','phone','billing_address','shipping_address','country','tax_number')

def validate_locked(conn,request,member):
 """Recheck actor and pre-provisioned profile while ledger authority is held.

 Caller owns the surrounding bound transaction. It must also ensure every
 profile/identity writer participates in the same lock; this review candidate
 does not establish that database-wide contract or hosted readiness.
 """
 try:
  actor=str(request.user.pk);company=str(member.company_id)
  if (not conn.in_transaction or request.user.is_authenticated is not True or request.user.is_active is not True
      or member.active is not True or member.company.active is not True
      or str(member.user_id)!=actor or str(member.role.company_id)!=company
      or str(UUID(actor))!=actor or str(UUID(company))!=company
      or request.session.get('active_company')!=company or member.role.base_role not in ('owner','accountant')):raise ValueError
  binding=require_binding(company)
  if (binding.user_id,binding.company_id)!=(actor,company):raise ValueError
  path=request.path;method=request.method
  if method=='GET' and path in ('/documents','/documents/new'):
   if request.GET.getlist('kind')!=['manual']:raise ValueError
  elif method=='GET' and _DETAIL.fullmatch(path):
   row=conn.execute('SELECT kind FROM documents WHERE id=?',(path.rsplit('/',1)[1],)).fetchone()
   if row is None or row[0]!='manual':raise ValueError
  elif method in ('GET','POST') and (path=='/manual-drafts' or _DRAFT.fullmatch(path)):
   if method=='POST' and (request.FILES or not getattr(request,'csrf_processing_done',False)):raise ValueError
  elif method=='POST' and path=='/documents':
   if request.POST.getlist('kind')!=['manual'] or request.FILES or not getattr(request,'csrf_processing_done',False):raise ValueError
  else:raise ValueError
  row=conn.execute('SELECT id,email,name,role,active FROM users WHERE id=? AND active=1',(actor,)).fetchone()
  if row is None or tuple(row)!=(actor,request.user.email,request.user.name,member.role.base_role,1):raise ValueError
  # This read compares the projection to an authoritative native payload; it
  # never creates or updates company/profile/logo rows in response to a request.
  from .company_profile_services import projection_payload
  p=projection_payload(member.company)
  if p.get('company_id')!=company or type(p.get('revision')) is not int or p['revision']<0:raise ValueError
  expected={k:p.get(k,'') for k in _FIELDS}
  expected.update(company_id=company,revision=p['revision'],profile_version_id=p.get('profile_version_id'),
   origin='native_company_profile',logo_id=p.get('logo_id'),logo_sha256=p.get('logo_sha256'),logo_content_type=p.get('logo_content_type'))
  if p.get('logo_id'):
   blob=p.get('logo_bytes')
   if not isinstance(blob,bytes) or not 1<=len(blob)<=1048576 or hashlib.sha256(blob).hexdigest()!=p.get('logo_sha256'):raise ValueError
  elif any(p.get(k) for k in ('logo_bytes','logo_sha256','logo_content_type','logo_width','logo_height')):raise ValueError
  _,digest=document_snapshots._encoded(expected)
  actual=document_snapshots.current_company(conn)
  if actual!={**expected,'projection_sha256':digest}:raise ValueError
  conn._verify_binding()
  return {'id':actor,'email':request.user.email,'name':request.user.name,'role':member.role.base_role,'active':1}
 except Exception:
  raise AccessDenied('Akses perusahaan tidak tersedia.') from None
