"""Compose the existing audited writers in ONE transaction, never prevalidate a replay."""
from uuid import uuid5
from psycopg.types.json import Jsonb


def simpan_dan_posting(conn, company, ident, revision, key, values, day):
    """Caller owns a non-autocommit transaction spanning BOTH writers and rollback."""
    save_key = uuid5(key, 'lajur/biaya/simpan')
    post_key = uuid5(key, 'lajur/biaya/posting')
    # Same authority -> request -> document ordering as both canonical writers.
    # Prelock BOTH request keys before either writer can acquire the document lock.
    conn.execute('SELECT pg_advisory_xact_lock_shared(714602983771::bigint)')
    hashes = conn.execute("""SELECT DISTINCT hashtext(%s::text || '/' || k::text) AS n
        FROM unnest(%s::uuid[]) k ORDER BY n""", (company, [save_key, post_key])).fetchall()
    for (number,) in hashes:
        conn.execute('SELECT pg_advisory_xact_lock(7146071,%s)', (number,))
    saved = conn.execute("""SELECT lajur.simpan_draf_dokumen_biaya(%s,%s,%s,%s,%s,%s,%s)""",
        (ident, revision, save_key, values['nomor'], day, values['referensi'], Jsonb(values['items']))).fetchone()[0]
    return conn.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',
                        (ident, saved, post_key)).fetchone()[0]
