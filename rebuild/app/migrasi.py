"""Transactional migration primitive; never called by the web process.

The caller must already have verified a dedicated target and hold an owner
connection. This helper is not an installer or a target-identity verifier.
"""
import hashlib


def terapkan(connection, source: bytes, berikut: bytes | None = None) -> bool:
    if type(source) is not bytes or not source:
        raise ValueError('Migrasi tidak tersedia.')
    digest = hashlib.sha256(source).hexdigest()
    with connection.transaction():
        connection.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (714602983772,))
        exists = connection.execute("SELECT pg_catalog.to_regnamespace('lajur') IS NOT NULL").fetchone()
        if exists == (False,):
            connection.execute(source.decode('utf-8'))
            connection.execute('CREATE TABLE lajur.migrasi (versi text PRIMARY KEY, sha256 text NOT NULL)')
            connection.execute('INSERT INTO lajur.migrasi VALUES (%s,%s)', ('0001_draf', digest))
            changed = True
        else:
            changed = False
        if exists not in ((True,), (False,)) or connection.execute("SELECT pg_catalog.to_regclass('lajur.migrasi') IS NOT NULL").fetchone() != (True,):
            raise ValueError('Keadaan migrasi tidak dikenal.')
        rows = connection.execute('SELECT versi,sha256 FROM lajur.migrasi ORDER BY versi').fetchall()
        if not rows or rows[0] != ('0001_draf', digest) or len(rows) > 2:
            raise ValueError('Versi migrasi tidak sesuai.')
        if berikut is None:
            if len(rows) != 1: raise ValueError('Versi migrasi tidak sesuai.')
            return changed
        if type(berikut) is not bytes or not berikut: raise ValueError('Migrasi tidak tersedia.')
        next_digest = hashlib.sha256(berikut).hexdigest()
        if len(rows) == 2:
            if rows[1] != ('0002_sesi_rekening', next_digest): raise ValueError('Versi migrasi tidak sesuai.')
        else:
            connection.execute(berikut.decode('utf-8'))
            connection.execute('INSERT INTO lajur.migrasi VALUES (%s,%s)', ('0002_sesi_rekening', next_digest))
            changed = True
        return changed


def terapkan_jurnal(connection, source: bytes, berikut: bytes, jurnal: bytes) -> bool:
    """Add journal migration only after exact draft migrations are present."""
    parts = (source, berikut, jurnal)
    if any(type(value) is not bytes or not value for value in parts):
        raise ValueError('Migrasi tidak tersedia.')
    digests = [hashlib.sha256(value).hexdigest() for value in parts]
    expected = [('0001_draf', digests[0]), ('0002_sesi_rekening', digests[1])]
    with connection.transaction():
        connection.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (714602983772,))
        if connection.execute("SELECT pg_catalog.to_regclass('lajur.migrasi') IS NOT NULL").fetchone() != (True,):
            raise ValueError('Keadaan migrasi tidak dikenal.')
        rows = connection.execute('SELECT versi,sha256 FROM lajur.migrasi ORDER BY versi').fetchall()
        if rows[:2] != expected or len(rows) not in (2, 3):
            raise ValueError('Versi migrasi tidak sesuai.')
        if len(rows) == 3:
            if rows[2] != ('0003_jurnal', digests[2]):
                raise ValueError('Versi migrasi tidak sesuai.')
            return False
        connection.execute(jurnal.decode('utf-8'))
        connection.execute('INSERT INTO lajur.migrasi VALUES (%s,%s)', ('0003_jurnal', digests[2]))
        return True
