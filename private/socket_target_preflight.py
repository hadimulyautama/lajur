"""Read-only checks for the existing Railway QA volume; never authorizes writes.

These local facts are necessary only: Railway-provided environment values and
volume markers are not independent operator attestation. No connection is made,
no bootstrap password is opened, and no PGDATA path is created or changed.
"""
import os
import stat
from dataclasses import dataclass
from pathlib import Path

ROOT=Path('/var/lib/postgresql')
PGDATA=ROOT/'18/docker'
PROJECT=None
ENVIRONMENT=None
SERVICE=None
VOLUME=None
VOLUME_ID=None


@dataclass(frozen=True)
class Evidence:
    local_checks_passed: bool
    target_attested: bool = False
    apply_allowed: bool = False


@dataclass(frozen=True)
class SocketEvidence:
    socket_checks_passed: bool
    pilot_database_exists: bool
    target_attested: bool = False
    apply_allowed: bool = False


def _validate_admin_snapshot(row):
    if tuple(row or ()) != ('postgres','postgres','postgres',True,'180007',
                             '/var/lib/postgresql/18/docker',''):
        raise ValueError('QA socket target unavailable')


def inspect_existing_socket(connection):
    """Read a real, caller-owned local admin connection; no DB creation or SQL writes.

    Run only after inspect_local_target() and an independently authorized local
    connection. A name collision is reported, never treated as a safe target.
    """
    import psycopg
    if not isinstance(connection,psycopg.Connection):raise ValueError('QA socket target unavailable')
    try:
        with connection.transaction():
            row=connection.execute("""SELECT current_database(),session_user,current_user,
              inet_server_addr() IS NULL,current_setting('server_version_num'),
              current_setting('data_directory'),current_setting('listen_addresses')""").fetchone()
            _validate_admin_snapshot(row)
            rows=connection.execute("SELECT datname FROM pg_catalog.pg_database WHERE datname=%s",('lajur_pilot_qa',)).fetchall()
            if len(rows)>1:raise ValueError
            return SocketEvidence(True,bool(rows))
    except Exception:
        raise ValueError('QA socket target unavailable') from None


def _regular(path, expected_owner, expected_mode):
    item=path.lstat()
    if not stat.S_ISREG(item.st_mode) or item.st_uid!=expected_owner or stat.S_IMODE(item.st_mode)!=expected_mode:
        raise ValueError('QA socket target unavailable')


def inspect_local_target():
    """Observe exact live-container metadata only; never opens a DB or password."""
    try:
        if not all(type(x) is str and x for x in (PROJECT,ENVIRONMENT,SERVICE,VOLUME,VOLUME_ID)):raise ValueError('QA socket target unavailable')
        expected={'RAILWAY_PROJECT_ID':PROJECT,'RAILWAY_ENVIRONMENT_ID':ENVIRONMENT,
                  'RAILWAY_SERVICE_ID':SERVICE,'RAILWAY_VOLUME_NAME':VOLUME,
                  'RAILWAY_VOLUME_MOUNT_PATH':str(ROOT)}
        if os.geteuid()!=0 or any(os.environ.get(k)!=v for k,v in expected.items()):raise ValueError
        for path in (ROOT,ROOT/'.lajur-bootstrap',ROOT/'18',PGDATA,PGDATA/'global'):
            item=path.lstat()
            if not stat.S_ISDIR(item.st_mode) or path.resolve()!=path:raise ValueError
        st=PGDATA.lstat()
        if st.st_uid!=999 or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
        st=(PGDATA/'global').lstat()
        if st.st_uid!=999 or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
        mountinfo=Path('/proc/self/mountinfo').read_text()
        if not any(len(fields:=line.split())>4 and fields[4]==str(ROOT) for line in mountinfo.splitlines()):raise ValueError
        boot=ROOT/'.lajur-bootstrap';st=boot.lstat()
        if st.st_uid!=0 or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
        # A marker is required in addition to, not instead of, independently
        # signed platform evidence. This candidate never creates the marker.
        markers=((boot/'target',('fixture:'+SERVICE+':'+VOLUME_ID+':postgresql-18\n').encode()),
                 (boot/'pgdata-target-beta',b'18/docker\n'))
        for path,expected_bytes in markers:
            _regular(path,0,0o600)
            if path.read_bytes()!=expected_bytes:raise ValueError
        _regular(PGDATA/'PG_VERSION',999,0o600)
        if (PGDATA/'PG_VERSION').read_bytes()!=b'18\n':raise ValueError
        control=PGDATA/'global'/'pg_control';_regular(control,999,0o600)
        return Evidence(True)
    except (OSError,ValueError,UnicodeError):
        raise ValueError('QA socket target unavailable') from None
