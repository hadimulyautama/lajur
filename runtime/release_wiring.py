"""Review-only application wiring. No hosted dependency is assumed ready."""
from django.http import JsonResponse
from proxy_settings_candidate import build_security_settings
from storage_preflight import load_storage_config

class UnreadyBoundary:
    """Stop business traffic before auth, provider, storage or ledger access."""
    def __init__(self,get_response): self.get_response=get_response
    def __call__(self,request):
        live=request.method=='GET' and request.path=='/live'
        response=JsonResponse({'status':'alive' if live else 'not ready'},status=200 if live else 503)
        response['Cache-Control']='no-store'
        return response

def candidate_settings(server_values):
    config=build_security_settings(server_values)
    load_storage_config(server_values)  # Configuration only; not persistence proof.
    middleware=list(config['MIDDLEWARE'])
    if not middleware or middleware[0]!='canonical_browser_boundary.CanonicalBrowserBoundary':
        raise ValueError('unverified_ingress')
    guard='hosted_feature_guard.HostedFeatureGuard'
    if guard in middleware: raise ValueError('feature_guard_invalid')
    middleware.insert(1,guard)
    boundary='django_runtime.middleware.CompanyBoundaryMiddleware'
    if middleware.count(boundary)!=1: raise ValueError('company_boundary_unavailable')
    middleware.insert(middleware.index(boundary)+1,'hosted_request_binding.HostedRequestBindingMiddleware')
    middleware.insert(1,'release_wiring.UnreadyBoundary')
    return {**config,'MIDDLEWARE':middleware}
