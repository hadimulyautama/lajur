"""Canonical browser pilot boundary. HTTPS edge proof is still required.

No forwarding header or peer selects identity, host, origin, or scheme. This
component never changes wsgi.url_scheme and never substitutes a CSRF token.
"""
import re
from urllib.parse import urlsplit
from django.conf import settings
from django.http import HttpResponse

_BAD=re.compile(r'[\\\x00-\x20\x7f]|%2f|%5c|%0[0-9a-f]|%1[0-9a-f]|%7f',re.I)
_DNS=re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+\Z')

def _reply(status,host_valid):
 response=HttpResponse('Request unavailable',status=status)
 response['Cache-Control']='no-store'
 if host_valid:response['Strict-Transport-Security']='max-age=31536000'
 return response

def _referer_ok(value,host):
 try:
  if type(value) is not str or ',' in value or _BAD.search(value) or len(value)>4096:return False
  p=urlsplit(value)
  return p.scheme=='https' and p.netloc==host and p.hostname==host and not p.username and not p.password and not p.fragment
 except Exception:return False

def _redirect(location,origin,host):
 if type(location) is not str or not location or len(location)>8192 or _BAD.search(location):raise ValueError
 p=urlsplit(location)
 if p.fragment or p.username or p.password:raise ValueError
 if location.startswith('/') and not location.startswith('//') and not p.scheme and not p.netloc:
  return origin+location
 if p.scheme=='https' and p.netloc==host and p.hostname==host and location.startswith(origin+'/'):
  return location
 raise ValueError

class CanonicalBrowserBoundary:
 def __init__(self,get_response):
  self.get_response=get_response
  hosts=settings.ALLOWED_HOSTS;origins=settings.CSRF_TRUSTED_ORIGINS
  if (type(hosts) is not list or len(hosts)!=1 or type(hosts[0]) is not str or not _DNS.fullmatch(hosts[0])
      or hosts[0]=='healthcheck.railway.app' or origins!=['https://'+hosts[0]]
      or settings.SECURE_PROXY_SSL_HEADER is not None or settings.USE_X_FORWARDED_HOST is not False):
   raise ValueError('Canonical boundary unavailable')
  self.host=hosts[0];self.origin='https://'+self.host
 def __call__(self,request):
  if request.META.get('HTTP_HOST')!=self.host:return _reply(400,False)
  if request.method not in ('GET','HEAD'):
   origin=request.META.get('HTTP_ORIGIN')
   if origin is not None:
    if origin!=self.origin:return _reply(403,True)
   elif not _referer_ok(request.META.get('HTTP_REFERER'),self.host):return _reply(403,True)
  response=self.get_response(request)
  if 300<=response.status_code<400 and 'Location' in response:
   try:response['Location']=_redirect(response['Location'],self.origin,self.host)
   except Exception:return _reply(409,True)
  response['Strict-Transport-Security']='max-age=31536000'
  response['Cache-Control']='no-store'
  return response
