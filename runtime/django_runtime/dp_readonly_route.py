"""Server-composed DP GET; hosted startup remains held independently.

No environment, request header, URL parameter or client supplies a provider.
A provider must hold authority/profile evidence through its context and return
an already scoped dedicated connection. This interface has no fixture fallback.
"""
from abc import ABC,abstractmethod
from threading import Lock
from urllib.parse import parse_qs,urlsplit
from uuid import UUID
from django.http import HttpResponse,HttpResponseForbidden,HttpResponseRedirect
from django.shortcuts import render
from lajur.security import AccessDenied
from .dp_get_readonly_review import authorize_dp_form_get
from .dp_snapshot_review import render_dp_get

class DPReadOnlyProvider(ABC):
    @abstractmethod
    def open_scoped(self,permit):
        """Context returns (dedicated ledger connection, trusted profile evidence)."""

_lock=Lock()
_provider=None

def configure_dp_provider(provider):
    """Server composition only, one installation per process; never request data."""
    global _provider
    with _lock:
        if _provider is not None or not isinstance(provider,DPReadOnlyProvider):
            raise ValueError('Komponen tidak tersedia.')
        _provider=provider

def _redirect_is_scoped(target,request):
    if not isinstance(target,str):return False
    try:
        p=urlsplit(target)
        if p.scheme or p.netloc or p.fragment or not p.path.startswith('/') or p.path.startswith('//'):return False
        if p.path==request.path:
            q=parse_qs(p.query,keep_blank_values=True,max_num_fields=2)
            return set(q)=={'intent'} and len(q['intent'])==1 and 16<=len(q['intent'][0])<=100 and all(c.isascii() and (c.isalnum() or c in '_-') for c in q['intent'][0])
        parts=p.path.strip('/').split('/')
        return len(parts)==2 and parts[0]=='contracts' and not p.query and str(UUID(parts[1]))==parts[1]
    except (ValueError,TypeError):return False

def dp_readonly_response(request):
    try:permit=authorize_dp_form_get(request)
    except AccessDenied:return HttpResponseForbidden('Akses perusahaan tidak tersedia.')
    provider=_provider
    if provider is None:return HttpResponse('Formulir belum tersedia.',status=503,headers={'Cache-Control':'no-store'})
    try:
        with provider.open_scoped(permit) as (connection,evidence):
            result=render_dp_get(request,connection,evidence)
        if result.redirect is not None:
            if not _redirect_is_scoped(result.redirect,request):raise ValueError('redirect')
            response=HttpResponseRedirect(result.redirect)
        else:
            if result.status!='200 OK' or not isinstance(result.content,str):raise ValueError('result')
            response=render(request,'django_runtime/dp_readonly.html',{'title':result.title,'fragment':result.content,'landing_url':'/companies'})
        response['Cache-Control']='no-store'
        return response
    except Exception:
        return HttpResponse('Formulir belum tersedia.',status=503,headers={'Cache-Control':'no-store'})
