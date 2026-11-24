"""Transactional migration primitive; never called by the web process.

The caller must already have verified a dedicated target and hold an owner
connection. This helper is not an installer or a target-identity verifier.
"""
import hashlib


def terapkan(connection, source: bytes) -> bool:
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
            return True
        if exists != (True,) or connection.execute("SELECT pg_catalog.to_regclass('lajur.migrasi') IS NOT NULL").fetchone() != (True,):
            raise ValueError('Keadaan migrasi tidak dikenal.')
        rows = connection.execute('SELECT versi,sha256 FROM lajur.migrasi').fetchall()
        if rows != [('0001_draf', digest)]:
            raise ValueError('Versi migrasi tidak sesuai.')
        return False
