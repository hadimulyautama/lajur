"""Isolated hosted Django security settings candidate, not wired to startup.

These dictionaries are not complete Django settings. Identity configuration is
prepared without importing local settings; tenant ledger, proxy trust, storage
and recovery remain unresolved. Never log the result or its database settings.
"""
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from .hosted_inputs_nov16 import HostedInputs, parse_inputs


def candidate_admission_settings() -> dict[str, Any]:
    """Register the deny-by-default guard; not a complete runtime config."""
    return {
        'LAJUR_HOSTED_ACCESS_ENFORCED': True,
        'CSRF_FAILURE_VIEW': 'django_runtime.views.csrf_failure',
        'MIDDLEWARE': [
            'django.middleware.security.SecurityMiddleware',
            # Wrap admission denials too; session/report responses must never
            # become cacheable merely because middleware short-circuited.
            'django_runtime.middleware.ResponsePolicyMiddleware',
            'django_runtime.middleware.BodyLimitMiddleware',
            'django.contrib.sessions.middleware.SessionMiddleware',
            'django.middleware.csrf.CsrfViewMiddleware',
            'django.contrib.auth.middleware.AuthenticationMiddleware',
            'django_runtime.hosted_gate_candidate_nov16.HostedAdmissionMiddleware',
            'django_runtime.middleware.CompanyBoundaryMiddleware',
        ],
    }


def _security_settings(config: HostedInputs) -> dict[str, Any]:
    return {
        **candidate_admission_settings(),
        'SECRET_KEY': config.secret_key,
        'DEBUG': False,
        'ALLOWED_HOSTS': [config.host],
        'CSRF_TRUSTED_ORIGINS': [config.origin],
        'SESSION_COOKIE_SECURE': True,
        'SESSION_COOKIE_HTTPONLY': True,
        'SESSION_COOKIE_SAMESITE': 'Strict',
        'CSRF_COOKIE_SECURE': True,
        'CSRF_COOKIE_SAMESITE': 'Strict',
        # No proxy trust assumed. Behind TLS termination this requires a
        # separately verified proxy boundary; otherwise redirect may loop.
        'SECURE_PROXY_SSL_HEADER': None,
        'USE_X_FORWARDED_HOST': False,
        'SECURE_SSL_REDIRECT': True,
        'LAJUR_LOCAL_JOBS_ENABLED': False,
    }


def candidate_security_settings(values: Mapping[str, str]) -> dict[str, Any]:
    return _security_settings(parse_inputs(values))


def candidate_identity_settings(values: Mapping[str, str]) -> dict[str, Any]:
    """Construct a Django identity DB settings fragment; do not log its result.

    No connection, schema, local file, tenant routing, or trusted proxy is set up.
    The caller must not treat this as application readiness.
    """
    config = parse_inputs(values)
    result = _security_settings(config)
    result['DATABASES'] = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'HOST': config.database_host,
        'PORT': config.database_port,
        'NAME': config.database_name,
        'USER': config.database_user,
        'PASSWORD': config.database_password,
        'CONN_MAX_AGE': 0,
    }}
    return result
