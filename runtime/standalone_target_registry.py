"""Server-owned PG target registry; no DSN, client values or fixture fallback.

A caller must separately attest that the configured logical database is the
new dedicated Lajur database and that its authority writer is exclusive.
Do not register this module with hosted until these external gates are met.
"""
from dataclasses import dataclass,field
from pathlib import Path
import hashlib,os,re,stat,tempfile
from psycopg import connect
from psycopg.pq import TransactionStatus
from server_role_resolver import ServerRole

_HOST=re.compile(r'[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?\Z')
_NAME=re.compile(r'[a-z_][a-z0-9_]{0,62}\Z')
_HEX=re.compile(r'[0-9a-f]{64}\Z')

@dataclass(frozen=True,repr=False)
class DedicatedTarget:
    host: str=field(repr=False)
    port: int=field(repr=False)
    database: str=field(repr=False)
    ca_path: Path=field(repr=False)
    ca_sha256: str=field(repr=False)


def _validate(target):
    if (type(target) is not DedicatedTarget or not isinstance(target.host,str)
        or not _HOST.fullmatch(target.host) or '..' in target.host or '.' not in target.host
        or type(target.port) is not int or not 1<=target.port<=65535
        or not isinstance(target.database,str) or not _NAME.fullmatch(target.database)
        or not isinstance(target.ca_path,Path) or not target.ca_path.is_absolute()
        or not isinstance(target.ca_sha256,str) or not _HEX.fullmatch(target.ca_sha256)):
        raise ValueError
    flags=os.O_RDONLY | getattr(os,'O_NOFOLLOW',0)
    fd=os.open(target.ca_path,flags)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022 or target.ca_path.is_symlink():raise ValueError
        with os.fdopen(fd,'rb') as source:
            fd=-1
            data=source.read(1024*1024+1)
        if not data or len(data)>1024*1024 or hashlib.sha256(data).hexdigest()!=target.ca_sha256:raise ValueError
        return data
    finally:
        if fd!=-1:os.close(fd)


def server_role(target,role,secret_supplier):
    """Return one fixed role opener; credentials never appear in its repr/errors."""
    try:
        _validate(target)
        if not isinstance(role,str) or not _NAME.fullmatch(role) or not callable(secret_supplier):raise ValueError
    except Exception:raise ValueError('Dedicated target unavailable') from None
    def open_checked():
        conn=None
        try:
            ca_bytes=_validate(target)
            password=secret_supplier()
            if not isinstance(password,str) or not password:raise ValueError
            # libpq consumes a private verified copy during the handshake. The
            # source path may change afterwards without changing this trust root.
            with tempfile.TemporaryDirectory(prefix='lajur-ca-') as directory:
                root=Path(directory)/'root.crt'
                fd=os.open(root,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,'wb') as out:out.write(ca_bytes)
                conn=connect(host=target.host,port=target.port,dbname=target.database,user=role,
                             password=password,sslmode='verify-full',sslrootcert=str(root),
                             connect_timeout=5,autocommit=True,options='-c search_path=pg_catalog,lajur_ledger,pg_temp')
            del password
            if conn.info.transaction_status!=TransactionStatus.IDLE:raise ValueError
            row=conn.execute("SELECT current_database(), session_user, current_user, (SELECT ssl FROM pg_catalog.pg_stat_ssl WHERE pid=pg_catalog.pg_backend_pid())").fetchone()
            if tuple(row or ())!=(target.database,role,role,True):raise ValueError
            # Canonical formatting is an invariant checked by the existing resolver.
            conn.execute('SET search_path TO pg_catalog, lajur_ledger, pg_temp')
            return conn
        except Exception:
            if conn is not None:
                try:conn.close()
                except Exception:pass
            raise ValueError('Dedicated target unavailable') from None
    return ServerRole(role,open_checked)


def inspect_empty_for_review(target,role,secret_supplier):
    """Read-only emptiness check; never an authorization to provision a DB.

    Correct TLS/name/emptiness is necessary but cannot prove operator ownership
    or distinguish an empty legacy DB. Owner attestation is a separate gate.
    """
    conn=None
    try:
        conn=server_role(target,role,secret_supplier).open_connection()
        conn.execute('BEGIN READ ONLY')
        schemas=conn.execute("SELECT nspname FROM pg_catalog.pg_namespace WHERE nspname <> 'public' AND nspname <> 'information_schema' AND nspname NOT LIKE 'pg\\_%' ESCAPE '\\' ORDER BY nspname").fetchall()
        public_objects=conn.execute("SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'").fetchone()
        public_functions=conn.execute("SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'").fetchone()
        if schemas or tuple(public_objects or ())!=(0,) or tuple(public_functions or ())!=(0,):raise ValueError
        conn.execute('ROLLBACK')
        return True
    except Exception:
        raise ValueError('Dedicated target unavailable') from None
    finally:
        if conn is not None:
            try:
                if conn.info.transaction_status!=TransactionStatus.IDLE:conn.execute('ROLLBACK')
            except Exception:pass
            try:conn.close()
            except Exception:pass
