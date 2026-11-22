"""Minimal health-host response, never a business authentication mechanism."""
from django.http import JsonResponse
from draft_readiness import ready

class RailwayHealthGate:
 def __init__(self,get_response):self.get_response=get_response
 def __call__(self,request):
  if request.META.get('HTTP_HOST','').lower()=='healthcheck.railway.app':
   if request.method=='GET' and request.path_info=='/ready' and not request.META.get('QUERY_STRING',''):
    state=ready();response=JsonResponse({'status':'ready' if state else 'not ready'},status=200 if state else 503)
   else:response=JsonResponse({'status':'not found'},status=404)
   response['Cache-Control']='no-store';return response
  return self.get_response(request)
