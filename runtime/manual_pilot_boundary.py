"""Unregistered allowlist for a manual-only pilot; not an auth/CSRF bypass.

Enable only after proving a new manual-only database, Admin admission,
ledger fence and current-company binding. Other middleware must still run.
"""
import re
from django.http import HttpResponseNotFound,HttpResponseRedirect

_STATIC=frozenset({'/static/manifest.webmanifest','/static/lajur-icon-180.png','/static/lajur-icon-192.png','/static/lajur-icon-512.png','/static/favicon.svg','/static/layouts.css','/static/app.css','/static/app.js','/static/django_runtime/native.css','/static/django_runtime/htmx.min.js'})
_DRAFT=re.compile(r'/manual-drafts/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z')
_PUBLIC=frozenset({'/login','/companies','/account/profile'})
_DETAIL=re.compile(r'/documents/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z')

def permitted(request):
 path=request.path_info;method=request.method
 if method in {'GET','HEAD'}:
  if path in _STATIC or path in _PUBLIC or path in {'/live','/ready'}:return True
  if path=='/documents/new':return request.GET.getlist('kind')==['manual']
  if path=='/documents':return request.GET.getlist('kind')==['manual']
  if _DETAIL.fullmatch(path) or path=='/manual-drafts' or _DRAFT.fullmatch(path):return True
  return False
 if method=='POST':
  if path in {'/login','/logout','/companies/switch'}:return True
  if path=='/documents':return request.POST.getlist('kind')==['manual'] and not request.FILES
  if (path=='/manual-drafts' or _DRAFT.fullmatch(path)) and not request.FILES:return True
 return False

class ManualPilotBoundary:
 def __init__(self,get_response):self.get_response=get_response
 def __call__(self,request):
  if request.method in {'GET','HEAD'} and request.path_info=='/':
   response=HttpResponseRedirect('/documents?kind=manual')
   response['Cache-Control']='no-store'
   return response
  if permitted(request):return self.get_response(request)
  response=HttpResponseNotFound('Fitur belum tersedia untuk uji coba.')
  response['Cache-Control']='no-store'
  return response
