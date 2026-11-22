"""Manual-only pilot bootstrap; remains fail closed without trusted provider."""
import os
from pathlib import Path
from django.conf import settings
from django.core.wsgi import get_wsgi_application
from django_runtime.hosted_settings_candidate_nov16 import candidate_identity_settings
from django_runtime import runtime_services
from release_wiring import candidate_settings
from manual_pilot_trusted_source import load_server_registry,identity_database_options


def start(values):
    # Validate proxy and storage plus DB, origin and secrets. Values are read by
    # the process, never selected by an HTTP request or an import path string.
    if any(str(key).upper().startswith(('LAJUR_MIGRATOR_', 'MIGRATOR_', 'DB_MIGRATOR_')) for key in values):
        raise RuntimeError('Migrator credentials prohibited in web process')
    if settings.configured:
        raise RuntimeError('Hosted settings already configured')
    security = candidate_settings(values)
    identity = candidate_identity_settings(values)
    middleware = list(security['MIDDLEWARE'])
    if middleware.count('release_wiring.UnreadyBoundary') != 1:
        raise RuntimeError('Hosted boundary unavailable')
    middleware[middleware.index('release_wiring.UnreadyBoundary')] = 'manual_pilot_health.ManualPilotHealth'
    binding='hosted_request_binding.HostedRequestBindingMiddleware'
    if middleware.count(binding)!=1:raise RuntimeError('Request binding unavailable')
    middleware.insert(middleware.index(binding)+1,'manual_pilot_boundary.ManualPilotBoundary')
    middleware.insert(middleware.index('manual_pilot_boundary.ManualPilotBoundary'), 'qa_draft_only_boundary.DraftOnlyBoundary')
    # This intercepts only the opaque Railway health host and never admits a
    # business route or treats Host / forwarding headers as authentication.
    middleware.insert(0,'railway_health_gate.RailwayHealthGate')
    registry=load_server_registry()
    if (security.get('ALLOWED_HOSTS')!=[registry.public_host]
        or security.get('CSRF_TRUSTED_ORIGINS')!=['https://'+registry.public_host]):
        raise RuntimeError('Trusted origin unavailable')
    database = dict(identity['DATABASES']['default'])
    database['OPTIONS'] = identity_database_options(registry,database)
    config = {**identity, **security, 'DATABASES': {'default': database}, 'MIDDLEWARE': middleware,
              'INSTALLED_APPS': ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django_runtime'],
              'ROOT_URLCONF': 'draft_urls', 'AUTH_USER_MODEL': 'django_runtime.User', 'LAJUR_CANONICAL_MANUAL_PROFILE': True,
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
    from standalone_release_composition import StandalonePreparedRuntime
    from draft_runtime import prepare_draft_runtime
    components = prepare_draft_runtime(registry)
    if not type(components) is StandalonePreparedRuntime or not callable(components.provider) or not callable(components.ledger):
        raise RuntimeError('Trusted runtime unavailable')
    from draft_catalog_guard import check_necessary_draft_catalog
    from standalone_target_registry import server_role
    for entry in registry.bindings:
        conn = server_role(registry.target,entry.role,entry.secret).open_connection()
        try:
            with conn.transaction():
                check_necessary_draft_catalog(conn,entry.role,entry.company,entry.actor)
        finally:
            conn.close()
    from draft_views import configure_registry
    configure_registry(registry)
    from draft_readiness import install as install_readiness
    install_readiness(registry)
    runtime_services.configure(components.provider, components.ledger)
    return get_wsgi_application()


def start_process():
    return start(dict(os.environ))
