"""Unwired admission precheck for one DP form GET; not a renderer or DB grant.

The existing hosted entrypoint does not call this module. A successful result
is necessary, never sufficient, for a read-only path: a separately verified
server-owned read-only connection, matching profile and safe renderer are still
required. No request-supplied principal, schema or role is trusted here.
"""
from dataclasses import dataclass
import re
from uuid import UUID
from hosted_request_binding import require_binding
from lajur.security import AccessDenied
from .hosted_gate_candidate_nov16 import allowed_memberships

@dataclass(frozen=True)
class DPGetPermit:
    actor_id: str
    company_id: str
    stage_id: str
    intent: str | None


def authorize_dp_form_get(request):
    """Admit only server-bound Admin+ with sales read/write on one GET path."""
    try:
        if request.method != 'GET':raise ValueError()
        match=re.fullmatch(r'/contract-stages/([0-9a-f-]{36})/receive',request.path)
        if not match:raise ValueError()
        stage=match.group(1)
        if str(UUID(stage))!=stage:raise ValueError()
        query=request.GET
        if set(query.keys())-{'intent'}:raise ValueError()
        intents=query.getlist('intent')
        if len(intents)>1 or (intents and not re.fullmatch(r'[a-zA-Z0-9_-]{16,100}',intents[0])):raise ValueError()
        user=request.user;member=request.company_membership
        if user.is_authenticated is not True or user.is_active is not True or member.active is not True or member.company.active is not True:raise ValueError()
        actor,company=str(user.pk),str(member.company_id)
        if str(UUID(actor))!=actor or str(UUID(company))!=company:raise ValueError()
        binding=require_binding(company)
        if (binding.user_id,binding.company_id)!=(actor,company):raise ValueError()
        if str(member.user_id)!=actor or str(member.role.company_id)!=company or request.session.get('active_company')!=company:raise ValueError()
        if member.role.base_role not in {'owner','accountant'}:raise ValueError()
        permissions=member.role.permissions
        for mode in ('read','write'):
            values=permissions.get(mode,[])
            if not isinstance(values,list) or not all(isinstance(x,str) for x in values) or not ({'sales','*'} & set(values)):raise ValueError()
        matches=[m for m in allowed_memberships(user) if m.pk==member.pk and str(m.company_id)==company and str(m.user_id)==actor]
        if len(matches)!=1:raise ValueError()
        return DPGetPermit(actor,company,stage,intents[0] if intents else None)
    except Exception as exc:
        raise AccessDenied('Akses perusahaan tidak tersedia.') from exc
