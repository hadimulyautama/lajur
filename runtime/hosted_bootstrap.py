"""Hosted bootstrap candidate: server-owned configuration; fail closed."""
import os
from pathlib import Path
from django.conf import settings
from django.core.wsgi import get_wsgi_application
from django_runtime.hosted_settings_candidate_nov16 import candidate_identity_settings
from django_runtime import runtime_services
from hosted_composition import PreparedRuntime
from release_wiring import candidate_settings
from trusted_runtime_source import load_trusted_runtime


def start(values):
    # Validate proxy and storage plus DB, origin and secrets. Values are read by
    # the process, never selected by an HTTP request or an import path string.
    if settings.configured:
        raise RuntimeError('Hosted settings already configured')
    security = candidate_settings(values)
    identity = candidate_identity_settings(values)
    middleware = list(security['MIDDLEWARE'])
    if middleware.count('release_wiring.UnreadyBoundary') != 1:
        raise RuntimeError('Hosted boundary unavailable')
    middleware[middleware.index('release_wiring.UnreadyBoundary')] = 'hosted_health_boundary.HostedHealthBoundary'
    database = dict(identity['DATABASES']['default'])
    database['OPTIONS'] = {'options': '-c search_path=lajur_identity,pg_catalog'}
    config = {**identity, **security, 'DATABASES': {'default': database}, 'MIDDLEWARE': middleware,
              'INSTALLED_APPS': ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django_runtime'],
              'ROOT_URLCONF': 'release_urls', 'AUTH_USER_MODEL': 'django_runtime.User',
              'AUTHENTICATION_BACKENDS': ['django_runtime.auth.EmailBackend'],
              'DEFAULT_AUTO_FIELD': 'django.db.models.BigAutoField', 'USE_TZ': True,
              'TEMPLATES': [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'APP_DIRS': True,
                             'OPTIONS': {'context_processors': ['django.template.context_processors.request',
                                         'django.contrib.auth.context_processors.auth', 'django.template.context_processors.csrf']}}],
              'BASE_DIR': Path(__file__).resolve().parent}
    settings.configure(**config)
    # Repository-backed provider uses Django models. Initialize the registry
    # before assembly; any failure stops this process rather than retrying with
    # partially configured state or accepting requests.
    import django
    django.setup()
    components = load_trusted_runtime(values)
    if not isinstance(components, PreparedRuntime) or not callable(components.provider) or not callable(components.ledger):
        raise RuntimeError('Trusted runtime unavailable')
    runtime_services.configure(components.provider, components.ledger)
    return get_wsgi_application()


def start_process():
    return start(dict(os.environ))
