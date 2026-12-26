"""Fresh allowlisted authorization statements on short identity-only leases.

The connection is returned before tenant loading starts and before streamed
yields. No session, role verdict or tenant connection is cached or pooled.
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

class _Row:
    def __init__(self, row):
        self.row = row
    def fetchone(self):
        row, self.row = self.row, None
        return row

class _Reader:
    def execute(self, query, params=None):
        if query not in _ALLOWED:
            raise ValueError('Identity stream reads must use the pinned queries')
        with lease() as connection:
            row = connection.execute(query + _LOGIN, params).fetchone()
        return _Row(row)

@contextmanager
def reader():
    yield _Reader()

@contextmanager
def stream_reads():
    if _CURRENT.get() is not None:
        raise RuntimeError('Identity stream scope cannot be nested')
    token = _CURRENT.set(True)
    try:
        yield
    finally:
        _CURRENT.reset(token)
