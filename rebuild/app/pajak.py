"""Katalog referensi PPN per perusahaan. Modul ini tidak menghitung atau memposting pajak."""
from . import role_login_gate
import os
import re
from datetime import date
from decimal import Decimal

from .produk import KODE_AKUN

ARAH = {'jual': 'Penjualan', 'beli': 'Pembelian'}
PERLAKUAN = {
    'terutang': 'Terutang',
    'nol': 'Tarif nol',
    'dibebaskan': 'Dibebaskan',
    'tidak_dipungut': 'Tidak dipungut',
    'bukan_objek': 'Bukan objek',
    'belum_ditetapkan': 'Belum ditetapkan',
}
METODE = {
    'umum': 'DPP umum',
    'nilai_lain': 'DPP nilai lain dengan faktor',
    'khusus': 'Metode khusus (referensi saja)',
    'tidak_berlaku': 'Tidak berlaku',
    'belum_ditetapkan': 'Belum ditetapkan',
}
KOLOM = ('kode', 'nama', 'arah', 'mulai', 'sampai', 'perlakuan', 'tarif', 'metode',
         'pembilang', 'penyebut', 'akun', 'referensi', 'pasal')
TABEL = ('pajak', 'versi_pajak', 'audit_pajak')
FUNGSI = ('lajur.tambah_versi_pajak(uuid,integer,text,text,text,uuid,date,date,text,'
          'numeric,text,bigint,bigint,text,text,text,boolean)')
STATUS = 'lajur.status_pajak(uuid,integer,boolean)'
VERIFIKASI_AKUN = 'lajur.akun_pajak_sesuai(uuid,text,text)'
DOKUMEN_JDIH = re.compile(
    r'https://(?:www\.)?jdih\.kemenkeu\.go\.id/dok/[a-z0-9][a-z0-9-]*(?:/(?:summary|overview|files))?'
)


class IsianTidakValid(ValueError):
    pass


def enabled():
    return os.environ.get('LAJUR_PAJAK_ENABLED') == '1'


def form_values(data):
    values = {}
    for name in KOLOM:
        items = data.getlist(name)
        if len(items) > 1 or (items and not isinstance(items[0], str)):
            raise IsianTidakValid('Setiap isian pajak harus berupa satu nilai teks.')
        value = items[0] if items else ''
        if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
            raise IsianTidakValid('Isian pajak memuat karakter kendali.')
        values[name] = value.strip()
    confirm = data.getlist('gantikan_terbuka')
    if confirm not in ([], ['1']):
        raise IsianTidakValid('Periksa konfirmasi pengganti versi terbuka.')
    values['gantikan_terbuka'] = bool(confirm)
    return values


def _tanggal(text):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', text):
        raise IsianTidakValid('Gunakan tanggal kalender dengan tahun, bulan, dan hari.')
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise IsianTidakValid('Tanggal kalender tidak valid.') from None


def _faktor(text):
    if not re.fullmatch(r'[0-9]{1,10}', text) or not 1 <= int(text) <= 1_000_000_000:
        raise IsianTidakValid('Pembilang dan penyebut harus bilangan bulat positif, paling besar satu miliar.')
    return int(text)


def _dasar(values):
    treatment, method = values['perlakuan'], values['metode']
    if treatment not in PERLAKUAN or method not in METODE:
        raise IsianTidakValid('Pilih perlakuan dan metode DPP.')
    rate = numerator = denominator = None
    if treatment in ('terutang', 'nol'):
        if method not in ('umum', 'nilai_lain', 'khusus'):
            raise IsianTidakValid('Pilih metode DPP untuk perlakuan ini.')
        if not re.fullmatch(r'[0-9]{1,3}(?:[.,][0-9]{1,6})?', values['tarif']):
            raise IsianTidakValid('Isi tarif nominal dengan persentase hingga enam desimal.')
        rate = Decimal(values['tarif'].replace(',', '.'))
        if rate > 100 or (rate == 0) != (treatment == 'nol'):
            raise IsianTidakValid('Tarif nol hanya untuk perlakuan tarif nol. Tarif terutang harus lebih dari 0 hingga 100.')
    else:
        expected = 'belum_ditetapkan' if treatment == 'belum_ditetapkan' else 'tidak_berlaku'
        if method != expected or values['tarif']:
            raise IsianTidakValid('Periksa metode DPP dan kosongkan tarif untuk perlakuan ini.')

    if method in ('umum', 'nilai_lain'):
        numerator, denominator = _faktor(values['pembilang']), _faktor(values['penyebut'])
        if method == 'umum' and (numerator, denominator) != (1, 1):
            raise IsianTidakValid('Metode umum memakai faktor 1/1.')
    elif values['pembilang'] or values['penyebut']:
        raise IsianTidakValid('Kosongkan faktor untuk metode yang dipilih.')

    account = values['akun'] or None
    if account and (method not in ('umum', 'nilai_lain') or not KODE_AKUN.fullmatch(account)):
        raise IsianTidakValid('Periksa kode akun dan apakah pemetaan berlaku untuk metode ini.')
    return rate, numerator, denominator, account


def parameters(values):
    """Kembalikan nilai bertipe untuk penulis yang mengikat ulang akun, tenant, revisi, dan periode."""
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9._-]{0,39}', values['kode']):
        raise IsianTidakValid('Gunakan kode 1–40 karakter berupa huruf besar, angka, titik, garis bawah atau tanda hubung.')
    if not 1 <= len(values['nama']) <= 100:
        raise IsianTidakValid('Isi nama aturan hingga 100 karakter.')
    if values['arah'] not in ARAH:
        raise IsianTidakValid('Pilih arah penjualan atau pembelian.')
    start = _tanggal(values['mulai'])
    end = _tanggal(values['sampai']) if values['sampai'] else None
    if end is not None and end < start:
        raise IsianTidakValid('Tanggal akhir harus sama dengan atau sesudah tanggal mulai.')
    rate, numerator, denominator, account = _dasar(values)
    reference, citation = values['referensi'], values['pasal']
    if reference or citation or values['perlakuan'] != 'belum_ditetapkan':
        if len(reference) > 512 or not DOKUMEN_JDIH.fullmatch(reference):
            raise IsianTidakValid('Isi tautan HTTPS dokumen JDIH Kementerian Keuangan.')
        if not 1 <= len(citation) <= 240:
            raise IsianTidakValid('Isi pasal atau bagian rujukan hingga 240 karakter.')
    return (values['kode'], values['nama'], values['arah'], start, end, values['perlakuan'],
            rate, values['metode'], numerator, denominator, account, reference or None,
            citation or None, values['gantikan_terbuka'])


def ready(conn):
    """Periksa hak efektif ketiga login tetap melalui katalog tanpa membuka data perusahaan."""
    tables = ['lajur.' + name for name in TABEL]
    row = role_login_gate.catalog_row(conn, """
        WITH tables AS (
            SELECT oid, relname, relrowsecurity, relforcerowsecurity, relowner FROM pg_catalog.pg_class
            WHERE relkind='r' AND oid IN (SELECT to_regclass(n) FROM unnest(%s::text[]) n)
        ), writers AS (
            SELECT oid, prosecdef, proconfig, proowner FROM pg_catalog.pg_proc
            WHERE oid IN (to_regprocedure(%s),to_regprocedure(%s))
        ), internal_function AS (
            SELECT oid, proowner, prosecdef FROM pg_catalog.pg_proc WHERE oid=to_regprocedure(%s)
        ), internal_sequence AS (
            SELECT oid, relowner FROM pg_catalog.pg_class
            WHERE oid=to_regclass('lajur.pajak_nomor_seq') AND relkind='S'
        ), roles AS (
            SELECT * FROM pg_catalog.pg_roles
            WHERE rolname IN ('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b')
        )
        SELECT
            (SELECT count(*)=3 AND bool_and(relrowsecurity AND relforcerowsecurity
                AND relowner='lajur_pilot_owner'::regrole) FROM tables)
                AND EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname='lajur_pilot_owner'
                    AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls),
            (SELECT count(*)=2 AND bool_and(prosecdef AND proowner='lajur_pilot_owner'::regrole
                AND proconfig IS NOT DISTINCT FROM ARRAY['search_path=pg_catalog']::text[]) FROM writers)
                AND EXISTS (SELECT FROM internal_function WHERE proowner='lajur_pilot_owner'::regrole AND NOT prosecdef)
                AND EXISTS (SELECT FROM internal_sequence WHERE relowner='lajur_pilot_owner'::regrole),
            (SELECT current_user='lajur_pilot_identity' AND session_user=current_user
                AND count(*)=3 AND bool_and(__LOGIN_REQUIREMENT__ AND NOT rolsuper AND NOT rolcreatedb
                AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolreplication AND NOT rolinherit
                AND NOT has_schema_privilege(r.oid,'lajur','CREATE')
                AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid)
                AND NOT EXISTS (SELECT FROM internal_function f WHERE has_function_privilege(r.oid,f.oid,'EXECUTE'))
                AND NOT EXISTS (SELECT FROM internal_sequence s WHERE has_sequence_privilege(r.oid,s.oid,'USAGE,SELECT,UPDATE'))
                AND NOT EXISTS (SELECT FROM writers f WHERE has_function_privilege(r.oid,f.oid,'EXECUTE')
                    <> (r.rolname <> 'lajur_pilot_identity')
                    OR has_function_privilege(r.oid,f.oid,'EXECUTE WITH GRANT OPTION'))
                AND NOT EXISTS (SELECT FROM tables t WHERE
                    has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                    OR has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')
                    OR CASE WHEN r.rolname='lajur_pilot_identity' OR t.relname='audit_pajak'
                        THEN has_any_column_privilege(r.oid,t.oid,'SELECT')
                        ELSE NOT has_table_privilege(r.oid,t.oid,'SELECT') END))
             FROM roles r)
    """, (tables, FUNGSI, STATUS, VERIFIKASI_AKUN))
    return row == (True, True, True)
