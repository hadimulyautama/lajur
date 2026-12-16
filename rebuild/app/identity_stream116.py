"""One identity connection for the non-yielding private stream load step.

Bounded identity-only read leases, no cached session/role verdict, tenant
connection reuse or write connection reuse. Each authorization query runs in autocommit with a fresh
statement timestamp. The context is entered/exited between two stream yields:
it never moves a connection or ContextVar token across thread-pool steps.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from . import db
from .identity_pool118 import lease

SESSION = "SELECT s.pengguna_id,s.perusahaan_id,s.csrf_hash FROM lajur.sesi s JOIN lajur.pengguna u ON u.id=s.pengguna_id WHERE s.id_hash=%s AND s.berakhir_pada>now() AND u.aktif AND coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'"
PRINCIPAL = "SELECT p.role_name FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON (m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id) JOIN lajur.perusahaan c ON c.id=m.perusahaan_id WHERE p.pengguna_id=%s AND p.perusahaan_id=%s AND m.aktif AND c.aktif AND m.peran='admin'"
_ALLOWED = frozenset((SESSION, PRINCIPAL))
_CURRENT = ContextVar('identity_stream_read116', default=None)
_LOGIN = " AND EXISTS(SELECT FROM pg_roles r WHERE r.rolname=current_user AND r.rolcanlogin AND (r.rolvaliduntil IS NULL OR r.rolvaliduntil>statement_timestamp()))"


class _Reader:
    def __init__(self, connection):
        self._connection = connection

    def execute(self, query, params=None):
        if query not in _ALLOWED:
            raise ValueError('Identity stream reads must use the pinned queries')
        # A reused connection must still reject a disabled/expired database
        # identity. Human/session/company/membership predicates run unchanged.
        return self._connection.execute(query + _LOGIN, params)


class _Lease:
    def __init__(self):
        self.connection = None
        self.scope = None

    def reader(self):
        if self.connection is None:
            scope = lease()
            connection = scope.__enter__()
            self.scope = scope
            try:
                connection.autocommit = True
            except BaseException:
                scope.__exit__(*__import__('sys').exc_info())
                self.scope = None
                raise
            self.connection = connection
        return _Reader(self.connection)

    def close(self):
        if self.connection is not None:
            self.scope.__exit__(None, None, None)


@contextmanager
def reader():
    current = _CURRENT.get()
    if current is not None:
        yield current.reader()
    else:
        with lease() as connection:
            yield _Reader(connection)


@contextmanager
def stream_reads():
    if _CURRENT.get() is not None:
        raise RuntimeError('Identity stream scope cannot be nested')
    lease = _Lease()
    token = _CURRENT.set(lease)
    try:
        yield
    finally:
        _CURRENT.reset(token)
        lease.close()
