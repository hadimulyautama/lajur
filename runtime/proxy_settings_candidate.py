"""Fixed canonical-browser pilot profile, not a general proxy trust setting."""
from django_runtime.hosted_settings_candidate_nov16 import candidate_security_settings

def build_security_settings(server_values):
 config=candidate_security_settings(server_values)
 if (config.get('SECURE_PROXY_SSL_HEADER') is not None or config.get('USE_X_FORWARDED_HOST') is not False
     or config.get('SESSION_COOKIE_SECURE') is not True or config.get('CSRF_COOKIE_SECURE') is not True
     or config.get('SESSION_COOKIE_HTTPONLY') is not True or config.get('SECURE_SSL_REDIRECT') is not True):
  raise ValueError('canonical_configuration_unavailable')
 middleware=list(config['MIDDLEWARE']);gate='canonical_browser_boundary.CanonicalBrowserBoundary'
 if gate in middleware:raise ValueError('canonical_configuration_unavailable')
 middleware.insert(0,gate)
 # Railway's documented HTTP edge redirect must be verified on the exact target.
 # Do not set a proxy scheme or rewrite wsgi.url_scheme; public launch is held
 # until transport confidentiality and direct-private isolation are proved.
 return {**config,'MIDDLEWARE':middleware,'SECURE_SSL_REDIRECT':False,'CSRF_COOKIE_HTTPONLY':True}
