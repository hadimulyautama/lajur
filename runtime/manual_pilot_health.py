"""Fail-closed health wrapper for the unregistered manual pilot candidate."""
from django.http import JsonResponse
from draft_readiness import ready,business_ready

class ManualPilotHealth:
 def __init__(self,get_response):self.get_response=get_response
 def __call__(self,request):
  if request.method=='GET' and request.path=='/live':response=JsonResponse({'status':'alive'},status=200)
  elif request.method=='GET' and request.path=='/ready':
   available=ready();response=JsonResponse({'status':'ready' if available else 'not ready'},status=200 if available else 503)
  elif business_ready():return self.get_response(request)
  else:response=JsonResponse({'status':'not ready'},status=503)
  response['Cache-Control']='no-store'
  return response
