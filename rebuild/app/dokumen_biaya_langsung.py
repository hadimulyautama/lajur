"""Compose the existing audited writers in ONE transaction, never prevalidate a replay."""
from psycopg.types.json import Jsonb
from .biaya_request_family import guard_ordinary


def simpan_dan_posting(conn, company, ident, revision, key, values, day):
    """Caller owns a non-autocommit transaction spanning BOTH writers and rollback."""
    # The HTTP parent + unchanged legacy aliases are locked before either writer
    # takes the root/document lock. The guard never substitutes a replay result.
    save_key,post_key=guard_ordinary(conn,company,key)
    saved = conn.execute("""SELECT lajur.simpan_draf_dokumen_biaya(%s,%s,%s,%s,%s,%s,%s)""",
        (ident, revision, save_key, values['nomor'], day, values['referensi'], Jsonb(values['items']))).fetchone()[0]
    return conn.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',
                        (ident, saved, post_key)).fetchone()[0]
