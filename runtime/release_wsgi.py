"""WSGI adapter; callers must provide explicitly reviewed Django settings."""
from django.core.wsgi import get_wsgi_application
application=get_wsgi_application()
