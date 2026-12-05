"""Biaya pemasok, pelunasan, dan rekonsiliasi per tanggal melalui principal perusahaan."""
from . import role_login_gate
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from datetime import date, datetime
import os
import re
from uuid import UUID
from zoneinfo import ZoneInfo

from .jurnal import JurnalTidakValid, nilai_minor
from .kas_bank import rupiah
from .produk import KODE_AKUN

PAGE_SIZE = 40
STATUS = {'draf': 'Draf', 'terbuka': 'Belum dibayar', 'sebagian': 'Dibayar sebagian',
          'lunas': 'Lunas', 'dibalik': 'Dibalik'}
AGE_LABELS = {'belum': 'Belum jatuh tempo', 'jatuh_hari_ini': 'Jatuh tempo hari ini',
              '1_30': '1–30 hari', '31_60': '31–60 hari', '61_90': '61–90 hari',
              'lebih_90': 'Lebih dari 90 hari'}

TABEL = ('biaya_terutang', 'pembayaran_biaya_terutang', 'pembalikan_biaya_terutang', 'audit_biaya_terutang')
PENULIS = (
    'lajur.simpan_biaya_terutang(uuid,integer,uuid,uuid,date,date,text,bigint,text)',
    'lajur.posting_biaya_terutang(uuid,integer,uuid)',
    'lajur.bayar_biaya_terutang(uuid,uuid,date,text,bigint)',
    'lajur.balik_biaya_terutang(uuid,uuid,date,text)',
)


INTERNAL = (
    'lajur.kunci_biaya_terutang(uuid,uuid)',
    'lajur.hasil_biaya_terutang(uuid,uuid,uuid,uuid,text,jsonb)',
    'lajur.akun_biaya_terutang_sesuai(uuid,text,text)',
    'lajur.jurnal_biaya_terutang(uuid,uuid,uuid,date,text,text,text,bigint)',
)


class IsianTidakValid(ValueError):
    pass


def enabled():
    return all(os.environ.get(name) == '1' for name in
               ('LAJUR_BIAYA_TERUTANG_ENABLED', 'LAJUR_POSTING_ENABLED', 'LAJUR_KONTAK_ENABLED'))


def hari_ini():
    return datetime.now(ZoneInfo('Asia/Jakarta')).date()


def tanggal_iso(value):
    if type(value) is date:
        return value
    if type(value) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise IsianTidakValid('Isi tanggal kalender yang sah.')


def _jumlah(value):
    if type(value) is str and value.isascii() and len(value) <= 16:
        try:
            minor = nilai_minor(value.replace(',', '.'))
        except JurnalTidakValid:
            pass
        else:
            if minor > 0:
                return minor
    raise IsianTidakValid('Isi jumlah rupiah positif, tanpa pemisah ribuan, maksimal dua desimal.')


def _akun(value):
    if not isinstance(value, str) or not KODE_AKUN.fullmatch(value):
        raise IsianTidakValid('Pilih kode akun yang tersedia.')
    return value


def _catatan(value):
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= 420 or
            any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)):
        raise IsianTidakValid('Isi keterangan atau alasan hingga 420 karakter tanpa karakter kendali.')
    return value.strip()


def _uuid(value):
    if isinstance(value, UUID):
        return value
    if isinstance(value, str) and len(value) == 36:
        try:
            parsed = UUID(value)
        except ValueError:
            pass
        else:
            if str(parsed) == value.lower():
                return parsed
    raise IsianTidakValid('Identitas dokumen, permintaan, atau pemasok tidak valid.')


def _revisi(value, minimum):
    if type(value) is not int or not minimum <= value < 2147483647:
        raise IsianTidakValid('Versi dokumen tidak valid.')
    return value


def simpan(conn, ident, revisi, kunci, values):
    tanggal = tanggal_iso(values.get('tanggal'))
    jatuh_tempo = tanggal_iso(values.get('jatuh_tempo'))
    if jatuh_tempo < tanggal:
        raise IsianTidakValid('Jatuh tempo harus pada atau setelah tanggal biaya.')
    args = (_uuid(ident), _revisi(revisi, 0), _uuid(kunci), _uuid(values.get('pemasok_id')),
            tanggal, jatuh_tempo, _akun(values.get('akun_beban')), _jumlah(values.get('jumlah')),
            _catatan(values.get('keterangan')))
    return conn.execute('SELECT lajur.simpan_biaya_terutang(%s,%s,%s,%s,%s,%s,%s,%s,%s)', args).fetchone()[0]


def posting(conn, ident, revisi, kunci):
    return conn.execute('SELECT lajur.posting_biaya_terutang(%s,%s,%s)',
                        (_uuid(ident), _revisi(revisi, 1), _uuid(kunci))).fetchone()[0]


def bayar(conn, ident, kunci, values):
    args = (_uuid(ident), _uuid(kunci), tanggal_iso(values.get('tanggal')),
            _akun(values.get('akun_kas')), _jumlah(values.get('jumlah')))
    return conn.execute('SELECT lajur.bayar_biaya_terutang(%s,%s,%s,%s,%s)', args).fetchone()[0]


def balik(conn, ident, kunci, values):
    args = (_uuid(ident), _uuid(kunci), tanggal_iso(values.get('tanggal')), _catatan(values.get('alasan')))
    return conn.execute('SELECT lajur.balik_biaya_terutang(%s,%s,%s,%s)', args).fetchone()[0]


def _records(cursor):
    names = [item.name for item in cursor.description]
    return [dict(zip(names, row)) for row in cursor]


def _page(page):
    if type(page) is not int or not 1 <= page <= 100000:
        raise IsianTidakValid('Halaman tidak tersedia.')
    return list_offset(page)


def pilihan(conn, q='', pemasok_id=None):
    """Batas pemilih pemasok per pencarian; sertakan juga pilihan aktif yang sudah dibuat."""
    if not isinstance(q, str) or len(q) > 100:
        raise IsianTidakValid('Kata pencarian pemasok terlalu panjang.')
    selected = _uuid(pemasok_id) if pemasok_id else None
    suppliers = conn.execute("""
        SELECT id::text,nama FROM lajur.kontak
        WHERE aktif AND 'pemasok'=ANY(tipe)
          AND (strpos(lower(nama),lower(%s)) > 0 OR id=%s)
        ORDER BY (id IS NOT DISTINCT FROM %s) DESC, lower(nama),id LIMIT 40
    """, (q, selected, selected)).fetchall()
    accounts = conn.execute("""
        WITH RECURSIVE kas(perusahaan_id,kode) AS (
            SELECT perusahaan_id,kode FROM lajur.rekening WHERE kode='1100' AND kategori='aset'
            UNION
            SELECT r.perusahaan_id,r.kode FROM lajur.rekening r JOIN kas k
            ON (r.perusahaan_id,r.induk_kode)=(k.perusahaan_id,k.kode) WHERE r.kategori='aset'
        )
        SELECT r.kode,r.nama,r.kategori FROM lajur.rekening r WHERE r.aktif AND saldo_normal='debit'
        AND NOT EXISTS (SELECT FROM lajur.rekening c
            WHERE c.perusahaan_id=r.perusahaan_id AND c.induk_kode=r.kode AND c.aktif)
        AND (r.kategori='beban' OR (r.kode<>'1100' AND EXISTS (
            SELECT FROM kas k WHERE (k.perusahaan_id,k.kode)=(r.perusahaan_id,r.kode))))
        ORDER BY r.kode
    """).fetchall()
    return {'pemasok': suppliers,
            'beban': [(code, name) for code, name, category in accounts if category == 'beban'],
            'kas': [(code, name) for code, name, category in accounts if category == 'aset']}


# One row per document. A document draft has no AP position, even though its nominal is known.
_RINGKAS = """
    SELECT d.id,d.kontak_id AS pemasok_id,d.nama_pemasok,d.tanggal,d.jatuh_tempo,d.akun_beban,
           d.akun_utang,d.keterangan,d.jumlah,d.jurnal_id,d.revisi,
           r.jurnal_id AS jurnal_balik_id,r.tanggal AS tanggal_balik,r.alasan AS alasan_balik,
           bayar.dibayar,
           CASE WHEN d.jurnal_id IS NULL OR r.jurnal_id IS NOT NULL THEN 0
                ELSE d.jumlah-bayar.dibayar END AS sisa,
           CASE WHEN d.jurnal_id IS NULL THEN 'draf' WHEN r.jurnal_id IS NOT NULL THEN 'dibalik'
                WHEN bayar.dibayar=d.jumlah THEN 'lunas' WHEN bayar.dibayar>0 THEN 'sebagian'
                ELSE 'terbuka' END AS status
    FROM lajur.biaya_terutang d
    CROSS JOIN LATERAL (SELECT coalesce(sum(p.jumlah),0) AS dibayar
        FROM lajur.pembayaran_biaya_terutang p
        WHERE (p.perusahaan_id,p.biaya_id)=(d.perusahaan_id,d.id)) bayar
    LEFT JOIN lajur.pembalikan_biaya_terutang r ON (r.perusahaan_id,r.biaya_id)=(d.perusahaan_id,d.id)
"""


def daftar(conn, q='', page=1):
    if not isinstance(q, str) or len(q) > 100:
        raise IsianTidakValid('Kata pencarian terlalu panjang.')
    return _records(conn.execute(_RINGKAS + """
        WHERE strpos(lower(d.nama_pemasok),lower(%s))>0 OR strpos(lower(d.keterangan),lower(%s))>0
        ORDER BY d.tanggal DESC,d.id LIMIT %s OFFSET %s""", (q, q, list_size() + 1, _page(page))))


def detail(conn, ident):
    rows = _records(conn.execute(_RINGKAS + ' WHERE d.id=%s', (_uuid(ident),)))
    if not rows:
        return None
    row = rows[0]
    row['pembayaran'] = _records(conn.execute("""
        SELECT id,tanggal,akun_kas,jumlah,jurnal_id FROM lajur.pembayaran_biaya_terutang
        WHERE biaya_id=%s ORDER BY tanggal,id""", (ident,)))
    return row


# Both recognition and settlement use their canonical journal dates. Contact edits and subsequent
# settlements cannot remove an open document from an earlier cutoff. Preaggregate each side so
# two payments never duplicate the original expense. All queries share the caller's read snapshot.
_POSISI = """
    cutoff AS (SELECT %s::date AS akhir),
    bayar AS (
        SELECT p.perusahaan_id,p.biaya_id,sum(p.jumlah) AS dibayar
        FROM lajur.pembayaran_biaya_terutang p
        JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
        WHERE j.tanggal <= (SELECT akhir FROM cutoff) GROUP BY p.perusahaan_id,p.biaya_id
    ), posisi AS (
        SELECT d.id,d.perusahaan_id,d.kontak_id AS pemasok_id,d.nama_pemasok,j.tanggal,d.jatuh_tempo,
               d.akun_utang,d.keterangan,d.jumlah,coalesce(b.dibayar,0) AS dibayar,
               CASE WHEN jb.tanggal <= (SELECT akhir FROM cutoff) THEN 0
                    ELSE d.jumlah-coalesce(b.dibayar,0) END AS sisa,
               (SELECT akhir FROM cutoff)-d.jatuh_tempo AS umur_hari
        FROM lajur.biaya_terutang d JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(d.perusahaan_id,d.jurnal_id)
        LEFT JOIN bayar b ON (b.perusahaan_id,b.biaya_id)=(d.perusahaan_id,d.id)
        LEFT JOIN lajur.pembalikan_biaya_terutang r ON (r.perusahaan_id,r.biaya_id)=(d.perusahaan_id,d.id)
        LEFT JOIN lajur.jurnal jb ON (jb.perusahaan_id,jb.id)=(r.perusahaan_id,r.jurnal_id)
        WHERE j.tanggal <= (SELECT akhir FROM cutoff)
    ), terbuka AS (
        SELECT posisi.*,CASE WHEN umur_hari<0 THEN 'belum' WHEN umur_hari=0 THEN 'jatuh_hari_ini'
            WHEN umur_hari<=30 THEN '1_30' WHEN umur_hari<=60 THEN '31_60'
            WHEN umur_hari<=90 THEN '61_90' ELSE 'lebih_90' END AS kategori
        FROM posisi WHERE sisa>0
    )
"""

_KONTROL = """
    , kelompok(perusahaan_id,kode) AS (
        SELECT perusahaan_id,kode FROM lajur.rekening WHERE kode='2100' AND kategori='liabilitas'
        UNION
        SELECT r.perusahaan_id,r.kode FROM lajur.rekening r JOIN kelompok k
          ON (r.perusahaan_id,r.induk_kode)=(k.perusahaan_id,k.kode) WHERE r.kategori='liabilitas'
    ), kontrol AS (
        SELECT perusahaan_id,kode FROM kelompok
        UNION SELECT perusahaan_id,akun_utang FROM posisi
        UNION SELECT c.perusahaan_id,r.kode FROM lajur.kontak c JOIN lajur.rekening r
              ON r.perusahaan_id=c.perusahaan_id AND r.kode=c.detail->>'akun_utang'
              WHERE 'pemasok'=ANY(c.tipe) AND r.kategori='liabilitas' AND r.saldo_normal='kredit'
                AND NOT EXISTS (SELECT FROM lajur.rekening child WHERE child.perusahaan_id=r.perusahaan_id
                    AND child.induk_kode=r.kode AND child.aktif)
    ), buku AS (
        SELECT b.perusahaan_id,b.akun,sum(b.kredit-b.debit) AS jumlah
        FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
        JOIN kontrol k ON (k.perusahaan_id,k.kode)=(b.perusahaan_id,b.akun)
        WHERE j.tanggal <= (SELECT akhir FROM cutoff) GROUP BY b.perusahaan_id,b.akun
    ), pembantu AS (
        SELECT perusahaan_id,akun_utang,sum(sisa) AS jumlah FROM posisi GROUP BY perusahaan_id,akun_utang
    )
    SELECT k.kode AS akun_utang,r.nama,coalesce(b.jumlah,0) AS buku_besar,
           coalesce(p.jumlah,0) AS pembantu,coalesce(b.jumlah,0)-coalesce(p.jumlah,0) AS selisih
    FROM kontrol k JOIN lajur.rekening r ON (r.perusahaan_id,r.kode)=(k.perusahaan_id,k.kode)
    LEFT JOIN buku b ON (b.perusahaan_id,b.akun)=(k.perusahaan_id,k.kode)
    LEFT JOIN pembantu p ON (p.perusahaan_id,p.akun_utang)=(k.perusahaan_id,k.kode)
    ORDER BY k.kode
"""


def laporan(conn, per_tanggal, page=1):
    cutoff = tanggal_iso(per_tanggal)
    offset = _page(page)
    docs = _records(conn.execute('WITH ' + _POSISI + """
        SELECT id,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,keterangan,jumlah,dibayar,sisa,umur_hari,kategori,akun_utang
        FROM terbuka ORDER BY jatuh_tempo,tanggal,id LIMIT %s OFFSET %s""",
        (cutoff, list_size() + 1, offset)))
    umur = dict.fromkeys(AGE_LABELS, 0)
    umur.update(conn.execute('WITH ' + _POSISI + ' SELECT kategori,sum(sisa) FROM terbuka GROUP BY kategori',
                            (cutoff,)).fetchall())
    # Keep a single balance per supplier UUID even when names on successive documents differ.
    suppliers = _records(conn.execute('WITH ' + _POSISI + """
        , nama AS (SELECT DISTINCT ON (pemasok_id) pemasok_id,nama_pemasok
                   FROM posisi ORDER BY pemasok_id,tanggal DESC,id DESC)
        SELECT t.pemasok_id,n.nama_pemasok,sum(t.sisa) AS sisa
        FROM terbuka t JOIN nama n ON n.pemasok_id=t.pemasok_id
        GROUP BY t.pemasok_id,n.nama_pemasok ORDER BY lower(n.nama_pemasok),t.pemasok_id""", (cutoff,)))
    accounts = _records(conn.execute('WITH RECURSIVE ' + _POSISI + _KONTROL, (cutoff,)))
    return {'dokumen': docs, 'pemasok': suppliers, 'umur': umur,
            'total_sisa': sum(umur.values()), 'kontrol': accounts}


def ready(conn):
    """Verify effective grants via identity's catalog access without reading company data."""
    tables = ['lajur.' + name for name in TABEL]
    row = role_login_gate.catalog_row(conn, """
        WITH tables AS (
            SELECT oid,relname,relowner,relrowsecurity,relforcerowsecurity FROM pg_catalog.pg_class
            WHERE oid IN (SELECT to_regclass(n) FROM unnest(%s::text[]) n) AND relkind='r'
        ), writers AS (
            SELECT oid,prosecdef,proowner,proconfig FROM pg_catalog.pg_proc
            WHERE oid IN (SELECT to_regprocedure(n) FROM unnest(%s::text[]) n)
        ), internals AS (
            SELECT oid,proname,proowner,proconfig FROM pg_catalog.pg_proc
            WHERE oid IN (SELECT to_regprocedure(n) FROM unnest(%s::text[]) n)
        ), roles AS (
            SELECT * FROM pg_catalog.pg_roles
            WHERE rolname IN ('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b')
        )
        SELECT (SELECT count(*)=4 AND bool_and(relowner='lajur_pilot_owner'::regrole
                        AND relrowsecurity AND relforcerowsecurity) FROM tables)
                AND EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname='lajur_pilot_owner'
                            AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls),
               (SELECT count(*)=4 AND bool_and(prosecdef AND proowner='lajur_pilot_owner'::regrole
                       AND proconfig IS NOT DISTINCT FROM ARRAY['search_path=pg_catalog']::text[]) FROM writers)
                AND (SELECT count(*)=4 AND bool_and(proowner='lajur_pilot_owner'::regrole
                     AND proconfig IS NOT DISTINCT FROM CASE WHEN proname='kunci_biaya_terutang'
                       AND to_regclass('lajur.koreksi_penerimaan_jasa') IS NOT NULL
                       THEN ARRAY['search_path=pg_catalog','lajur.penerimaan_reader_required=1']::text[]
                       ELSE ARRAY['search_path=pg_catalog']::text[] END) FROM internals),
               (SELECT current_user='lajur_pilot_identity' AND session_user=current_user AND count(*)=3
                AND bool_and(__LOGIN_REQUIREMENT__ AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreatedb
                AND NOT rolcreaterole AND NOT rolreplication AND NOT rolinherit
                AND NOT has_schema_privilege(r.oid,'lajur','CREATE')
                AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid)
                AND NOT EXISTS (SELECT FROM internals f WHERE has_function_privilege(r.oid,f.oid,'EXECUTE'))
                AND NOT EXISTS (SELECT FROM writers w WHERE has_function_privilege(r.oid,w.oid,'EXECUTE')
                    <> (r.rolname<>'lajur_pilot_identity') OR has_function_privilege(r.oid,w.oid,'EXECUTE WITH GRANT OPTION'))
                AND NOT EXISTS (SELECT FROM tables t WHERE
                    has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                    OR has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')
                    OR CASE WHEN r.rolname='lajur_pilot_identity' OR t.relname='audit_biaya_terutang'
                        THEN has_any_column_privilege(r.oid,t.oid,'SELECT')
                        ELSE NOT has_table_privilege(r.oid,t.oid,'SELECT') END)) FROM roles r)
        """, (tables, list(PENULIS), list(INTERNAL)))
    return row == (True, True, True)
