"""Read-only disposable pilot target inspection; never authorizes installation.

Release-owned pins intentionally absent. Platform attestation, separate secrets,
TLS setup, role provisioning and the installer are separate mandatory gates.
This module does not call SQL that mutates data or creates a database.
"""
import os
from dataclasses import dataclass

PROJECT = None
ENVIRONMENT = None
SERVICE = None
VOLUME = None
PGDATA = '/var/lib/postgresql/18/docker'
SOCKET = '/var/run/postgresql'

@dataclass(frozen=True)
class Observation:
    local_checks_passed: bool
    platform_attested: bool = False
    installation_authorized: bool = False


def _validate_environment(values):
    pins = (PROJECT, ENVIRONMENT, SERVICE, VOLUME)
    if any(type(pin) is not str or not pin for pin in pins):
        raise ValueError('disposable target unavailable')
    names = ('RAILWAY_PROJECT_ID', 'RAILWAY_ENVIRONMENT_ID', 'RAILWAY_SERVICE_ID', 'RAILWAY_VOLUME_NAME')
    if tuple(values.get(name) for name in names) != pins:
        raise ValueError('disposable target unavailable')


def _validate_snapshot(row):
    # A cluster exclusively reserved for the disposable pilot, not an existing
    # company database. PostgreSQL predefined roles are intentionally ignored.
    expected = ('postgres', 'postgres', 'postgres', True, '180007', '', PGDATA, 0, 0, 0, 0, 0)
    if tuple(row or ()) != expected:
        raise ValueError('disposable target unavailable')


def inspect(connection):
    """Observe only the pinned local socket; result is not platform attestation."""
    import psycopg
    _validate_environment(os.environ)
    if not isinstance(connection, psycopg.Connection):
        raise ValueError('disposable target unavailable')
    info = connection.info
    if info.host != SOCKET or info.port != 5432:
        raise ValueError('disposable target unavailable')
    try:
        with connection.transaction():
            connection.execute('SET TRANSACTION READ ONLY')
            row = connection.execute('''SELECT current_database(),session_user,current_user,
              inet_server_addr() IS NULL,current_setting('server_version_num'),
              current_setting('listen_addresses'),current_setting('data_directory'),
              (SELECT count(*) FROM pg_catalog.pg_database WHERE datname NOT IN ('postgres','template0','template1')),
              (SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\'),
              (SELECT count(*) FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema') AND nspname NOT LIKE 'pg\\_%' ESCAPE '\\'),
              (SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')),
              (SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public')''').fetchone()
            _validate_snapshot(row)
        return Observation(True)
    except Exception:
        raise ValueError('disposable target unavailable') from None
