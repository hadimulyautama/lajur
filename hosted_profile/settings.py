"""Hosted identity-only candidate; never import local settings or run migrations."""
import os
import re
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured


def required(name):
    value = os.environ.get(name, "")
    if not value or value != value.strip():
        raise ImproperlyConfigured("Missing or invalid hosted configuration: " + name)
    return value


HOST = required("LAJUR_HOSTED_HOST")
if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", HOST) or "." not in HOST or ".." in HOST:
    raise ImproperlyConfigured("Invalid canonical HTTPS host")
SECRET_KEY = required("LAJUR_HOSTED_DJANGO_SECRET")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Invalid Django secret")
DB_HOST = required("LAJUR_HOSTED_IDENTITY_HOST")
if not re.fullmatch(r"[a-z0-9-]+\.railway\.internal", DB_HOST):
    raise ImproperlyConfigured("Invalid private identity host")
DB_NAME = required("LAJUR_HOSTED_IDENTITY_DB")
DB_USER = required("LAJUR_HOSTED_IDENTITY_USER")
if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", DB_NAME) or not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", DB_USER) or DB_USER in {"postgres", "root"}:
    raise ImproperlyConfigured("Invalid identity database or role")
CA = required("LAJUR_HOSTED_IDENTITY_CA")
if not Path(CA).is_absolute() or not Path(CA).is_file():
    raise ImproperlyConfigured("Missing identity CA")
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "HOST": DB_HOST, "PORT": "5432", "NAME": DB_NAME, "USER": DB_USER, "PASSWORD": required("LAJUR_HOSTED_IDENTITY_PASSWORD"), "CONN_MAX_AGE": 0, "OPTIONS": {"sslmode": "verify-full", "sslrootcert": CA, "connect_timeout": 5, "options": "-c search_path=lajur_identity,pg_catalog"}}}
DEBUG = False
ALLOWED_HOSTS = [HOST]
ROOT_URLCONF = "hosted_profile.urls"
WSGI_APPLICATION = "hosted_profile.wsgi.application"
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "django_runtime.apps.RuntimeConfig"]
MIDDLEWARE = ["hosted_profile.security.CanonicalOrigin", "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware"]
AUTH_USER_MODEL = "django_runtime.User"
AUTHENTICATION_BACKENDS = ["django_runtime.auth.EmailBackend"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher", "django_runtime.auth.LegacyScryptHasher"]
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_NAME = "lajur_django_session"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_TRUSTED_ORIGINS = ["https://" + HOST]
USE_X_FORWARDED_HOST = False
SECURE_PROXY_SSL_HEADER = None
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/login"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True}]
