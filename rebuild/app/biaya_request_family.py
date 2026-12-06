"""HTTP-only family guard for ordinary and recurring expense request aliases.

Legacy and new ordinary saves keep canonical UUID5 save/post tokens unchanged.
Raw HTTP keys are locked alongside both aliases before any document/root lock.
This is NOT a global SQL guarantee for historical raw aliases: those raw keys
were never persisted by the ordinary composer. SQL canonical tokens retain
all existing validation. Callers bind company to the authenticated session,
use a fresh READ COMMITTED write transaction, and always invoke their writer.
No receipt payload validation or manual successful replay happens here.
"""
from uuid import UUID,uuid5
from . import biaya_berulang58_gate as recurring


class RequestFamilyConflict(RuntimeError):
    """A raw HTTP request key already belongs to the other expense family."""


class RequestFamilyUnavailable(RuntimeError):
    """Recurring footprint/readiness cannot be established exactly."""


FRESH_SQL="""SELECT current_setting('transaction_isolation'),
    current_setting('transaction_read_only'),
    pg_current_xact_id_if_assigned() IS NULL,
    NOT EXISTS(SELECT FROM pg_locks l
      WHERE l.pid=pg_backend_pid() AND l.locktype='advisory' AND l.granted
      AND ((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092,7146093,7146095,7146101))
        OR (l.objsubid=1 AND l.mode='ExclusiveLock')))"""


def lock_family(conn,company,key):
    """Return unchanged canonical save/post keys after ordered family locks."""
    if getattr(conn,'autocommit',None)is not False:
        raise RequestFamilyUnavailable('Penyimpanan Biaya memerlukan satu transaksi yang belum autocommit.')
    if conn.execute(FRESH_SQL).fetchone()!=('read committed','off',True,True):
        raise RequestFamilyUnavailable('Penyimpanan Biaya memerlukan transaksi READ COMMITTED baru sebelum mengunci dokumen.')
    company=UUID(str(company));key=UUID(str(key))
    if conn.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchall()!=[(company,)]:
        raise RequestFamilyConflict('Perusahaan permintaan tidak sesuai dengan sesi aktif.')
    save_key=uuid5(key,'lajur/biaya/simpan')
    post_key=uuid5(key,'lajur/biaya/posting')
    conn.execute('SELECT pg_advisory_xact_lock_shared(714602983771::bigint)')
    hashes=conn.execute('''SELECT DISTINCT hashtext(%s::text || '/' || k::text) AS n
        FROM unnest(%s::uuid[]) k ORDER BY n''',(company,[key,save_key,post_key])).fetchall()
    for (number,)in hashes:
        conn.execute('SELECT pg_advisory_xact_lock(7146071,%s)',(number,))
    return save_key,post_key


def _present(conn):
    row=conn.execute(recurring.FOOTPRINT).fetchone()
    if row==(False,):return False
    if row!=(True,):
        raise RequestFamilyUnavailable('Kapabilitas Biaya Berulang belum dapat dipastikan.')
    if not recurring.ready(conn):
        raise RequestFamilyUnavailable('Metadata Biaya Berulang belum terverifikasi.')
    return True


def _exists(conn,query,params):
    row=conn.execute(query,params).fetchone()
    if row==(True,):return True
    if row==(False,):return False
    raise RequestFamilyUnavailable('Bukti kunci permintaan belum dapat dipastikan.')


def guard_ordinary(conn,company,key):
    """Check the recurring raw parent; canonical ordinary writers still run."""
    keys=lock_family(conn,company,key)
    if _present(conn)and _exists(conn,'''SELECT
        EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58
          WHERE perusahaan_id=%s AND permintaan_id=%s)
        OR EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58
          WHERE perusahaan_id=%s AND permintaan_id=%s)''',(company,key,company,key)):
        raise RequestFamilyConflict('Kunci permintaan sudah digunakan oleh Biaya Berulang.')
    return keys


def guard_recurring(conn,company,key):
    """Unknown recurring requests cannot reuse an ordinary compound HTTP key.

    Own known schedule receipt is only a hint to let the canonical RPC validate
    actor, version and payload. It never returns a transaction result itself.
    """
    keys=lock_family(conn,company,key)
    if not _present(conn):
        raise RequestFamilyUnavailable('Biaya Berulang belum terpasang.')
    known=_exists(conn,'''SELECT EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58
        WHERE perusahaan_id=%s AND permintaan_id=%s)''',(company,key))
    if not known and _exists(conn,'''SELECT EXISTS(SELECT FROM lajur.posting_dokumen_biaya
        WHERE perusahaan_id=%s AND permintaan_id=%s)''',(company,keys[1])):
        raise RequestFamilyConflict('Kunci permintaan sudah digunakan oleh Biaya.')
    return keys
