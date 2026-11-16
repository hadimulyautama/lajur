"""Local native Django configuration, with explicit PostgreSQL opt-in/configuration."""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
LAJUR_STATE_DIR = Path(os.environ.get("LAJUR_DJANGO_STATE_DIR", str(BASE_DIR / ".local"))).resolve()
LAJUR_STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
_secret_file = LAJUR_STATE_DIR / "django-secret.key"
try:
    descriptor = os.open(_secret_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    pass
else:
    with os.fdopen(descriptor, "w") as handle:
        handle.write(secrets.token_urlsafe(64))
SECRET_KEY = _secret_file.read_text().strip()
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Kunci Django lokal tidak valid.")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
if "test" in sys.argv or os.environ.get("LAJUR_DJANGO_TESTING") == "1":
    ALLOWED_HOSTS.append("testserver")
ROOT_URLCONF = "django_runtime.urls"
WSGI_APPLICATION = "django_runtime.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django_runtime.apps.RuntimeConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django_runtime.middleware.BodyLimitMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_runtime.middleware.CompanyBoundaryMiddleware",
    "django_runtime.middleware.ResponsePolicyMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.csrf",
            ]
        },
    }
]
AUTH_USER_MODEL = "django_runtime.User"
AUTHENTICATION_BACKENDS = ["django_runtime.auth.EmailBackend"]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django_runtime.auth.LegacyScryptHasher",
]
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django_runtime.auth.PasswordLengthValidator"}]
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_NAME = "lajur_django_session"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_SECURE = False  # loopback HTTP only; production TLS setting is required separately.
CSRF_COOKIE_NAME = "lajur_django_csrf"
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = False
CSRF_FAILURE_VIEW = "django_runtime.views.csrf_failure"
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024 + 65536
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 700
USE_TZ = True
TIME_ZONE = "UTC"
LANGUAGE_CODE = "id"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
APPEND_SLASH = False
LOGIN_URL = "/login"


def _database() -> dict:
    url = os.environ.get("LAJUR_IDENTITY_DATABASE_URL")
    private_file = LAJUR_STATE_DIR / "django-database.json"
    if url:
        parts = urlsplit(url)
        if parts.scheme not in {"postgres", "postgresql"}:
            raise ImproperlyConfigured("Database identity harus PostgreSQL eksplisit.")
        query = parse_qs(parts.query)
        host = unquote(parts.hostname or query.get("host", [""])[0])
        port = parts.port or query.get("port", [""])[0]
        name = unquote(parts.path.lstrip("/"))
        user = unquote(parts.username or query.get("user", [""])[0])
        if (
            not host
            or not port
            or not name
            or not user
            or (not Path(host).is_absolute() and host not in {"127.0.0.1", "localhost"})
        ):
            raise ImproperlyConfigured(
                "Database lokal wajib host/socket, port, nama, dan user eksplisit; koneksi default/eksternal ditolak."
            )
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": name,
            "USER": user,
            "PASSWORD": unquote(parts.password or ""),
            "HOST": host,
            "PORT": port,
            "CONN_MAX_AGE": 0,
        }
    if private_file.exists():
        value = json.loads(private_file.read_text())
        if value.get("ENGINE") != "django.db.backends.postgresql":
            raise ImproperlyConfigured("Konfigurasi database native tidak valid.")
        if not all(value.get(key) for key in ["NAME", "USER", "HOST", "PORT"]) or (
            not Path(value["HOST"]).is_absolute() and value["HOST"] not in {"127.0.0.1", "localhost"}
        ):
            raise ImproperlyConfigured(
                "Konfigurasi database lokal harus eksplisit, tanpa koneksi default/eksternal."
            )
        return value
    if (LAJUR_STATE_DIR / "postgres-runtime.json").exists():
        from lajur.postgres_store import connection_config

        return connection_config(LAJUR_STATE_DIR)
    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": LAJUR_STATE_DIR / "django-identity.sqlite3",
        "OPTIONS": {"timeout": 15},
    }


DATABASES = {"default": _database()}

# Access grants remain disabled until an explicit action-time operational approval.
LAJUR_API_GRANTS_ENABLED = False
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"api_query_redaction": {"()": "django_runtime.api_logging.APIQueryRedaction"}},
    "handlers": {"local_console": {"class": "logging.StreamHandler", "filters": ["api_query_redaction"]}},
    "loggers": {"django.server": {"handlers": ["local_console"], "level": "INFO", "propagate": False}},
}
