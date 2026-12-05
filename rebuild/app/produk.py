"""Validasi katalog produk dan kontrak akses modul Produk/Satuan."""
from . import role_login_gate
import os
import re
from decimal import Decimal

DIMENSI = {'jumlah': 'Jumlah', 'massa': 'Massa', 'volume': 'Volume', 'panjang': 'Panjang',
           'waktu': 'Waktu', 'luas': 'Luas'}
JENIS = {'barang': 'Barang', 'jasa': 'Jasa'}
FUNGSI = ('lajur.simpan_produk(uuid,integer,text,text,text,text,text,text,boolean,boolean,'
          'numeric,numeric,text,text,boolean,jsonb)')
SATUAN = 'lajur.tambah_satuan(text,text,text)'
KOLOM = ('sku', 'nama', 'jenis', 'kategori', 'deskripsi', 'dasar', 'jual', 'beli',
         'akun_jual', 'akun_beli', 'aktif')
TABEL = ('produk', 'satuan', 'konversi_satuan', 'audit_produk')
KODE_SATUAN = re.compile(r'[a-z0-9][a-z0-9_-]{0,23}')
KODE_AKUN = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,39}')


class IsianTidakValid(ValueError):
    pass


def enabled():
    return os.environ.get('LAJUR_PRODUK_ENABLED') == '1'


def angka(value, *, uang=False):
    """Terima angka desimal polos. Jangan menebak pemisah ribuan atau membulatkan."""
    if not isinstance(value, str):
        raise IsianTidakValid('Gunakan angka desimal dalam bentuk teks.')
    text = value.strip().replace(',', '.')
    pattern = r'[0-9]{1,16}(?:\.[0-9]{1,2})?' if uang else r'[0-9]{1,10}(?:\.[0-9]{1,6})?'
    if not re.fullmatch(pattern, text):
        message = ('Harga menggunakan maksimal dua desimal.' if uang
                   else 'Jumlah konversi menggunakan maksimal enam desimal.')
        raise IsianTidakValid(message)
    result = Decimal(text)
    if not uang and not 0 < result <= 10**9:
        raise IsianTidakValid('Jumlah konversi harus positif dan maksimal satu miliar.')
    return result


def form_values(data):
    values = {}
    for key in KOLOM:
        submitted = data.getlist(key)
        if len(submitted) > 1 or (submitted and not isinstance(submitted[0], str)):
            raise IsianTidakValid('Isian produk tidak valid.')
        values[key] = submitted[0].strip() if submitted else ''
    for key in ('dijual', 'dibeli'):
        submitted = data.getlist(key)
        if submitted not in ([], ['1']):
            raise IsianTidakValid('Pilihan jual atau beli tidak valid.')
        values[key] = bool(submitted)
    columns = [data.getlist(name) for name in ('satuan_alt', 'qty_satuan', 'qty_dasar')]
    if len({len(col) for col in columns}) != 1:
        raise IsianTidakValid('Baris konversi tidak lengkap.')
    if any(not isinstance(value, str) for col in columns for value in col):
        raise IsianTidakValid('Isian konversi tidak valid.')
    from . import produk_persediaan
    produk_persediaan.capture(data,values)
    values['konversi'] = [
        dict(satuan=a.strip(), qty_satuan=b.strip(), qty_dasar=c.strip())
        for a, b, c in zip(*columns) if a.strip() or b.strip() or c.strip()
    ]
    return values


def parameters(values, *, manufacturing=False):
    for key, label, limit in (('sku', 'SKU', 60), ('nama', 'nama produk', 160),
                              ('kategori', 'kategori', 100), ('deskripsi', 'deskripsi', 1000)):
        value = values[key]
        if key != 'deskripsi' and not value:
            raise IsianTidakValid(f'Isi {label}.')
        if len(value) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise IsianTidakValid(f'Periksa {label} (maksimum {limit} karakter).')
    if values['jenis'] not in JENIS or values['aktif'] not in ('1', '0'):
        raise IsianTidakValid('Periksa jenis dan status produk.')
    if not KODE_SATUAN.fullmatch(values['dasar']):
        raise IsianTidakValid('Pilih satuan dasar.')
    if not all(type(values[key]) is bool for key in ('dijual', 'dibeli')):
        raise IsianTidakValid('Pilihan jual atau beli tidak valid.')
    if not (values['dijual'] or values['dibeli']) and not (manufacturing and values['jenis']=='barang'):
        raise IsianTidakValid('Pilih dijual, dibeli, atau keduanya.')

    prices = []
    for flag, price, account in (('dijual', 'jual', 'akun_jual'), ('dibeli', 'beli', 'akun_beli')):
        if not values[flag] and (values[price] or values[account]):
            raise IsianTidakValid('Kosongkan harga dan akun untuk sisi yang dinonaktifkan.')
        if values[account] and not KODE_AKUN.fullmatch(values[account]):
            raise IsianTidakValid('Periksa kode akun yang dipilih.')
        prices.append(None if values[price] == '' else angka(values[price], uang=True))

    if len(values['konversi']) > 20:
        raise IsianTidakValid('Maksimal 20 satuan alternatif.')
    ratios = []
    units = {values['dasar']}
    for row in values['konversi']:
        unit = row['satuan']
        if not KODE_SATUAN.fullmatch(unit):
            raise IsianTidakValid('Pilih satuan alternatif untuk setiap baris konversi.')
        if unit in units:
            raise IsianTidakValid('Setiap satuan produk hanya boleh dipakai satu kali.')
        ratios.append({'satuan': unit, 'qty_satuan': str(angka(row['qty_satuan'])),
                       'qty_dasar': str(angka(row['qty_dasar']))})
        units.add(unit)
    # Dimensi, rasio fisik dan akun aktif/postable diperiksa ulang oleh penulis
    # PostgreSQL di dalam transaksi yang mengikat produk pada perusahaan sesi.
    return (values['sku'], values['nama'], values['jenis'], values['kategori'], values['deskripsi'],
            values['dasar'], values['dijual'], values['dibeli'], *prices, values['akun_jual'] or None,
            values['akun_beli'] or None, values['aktif'] == '1', ratios)


def ready(conn):
    """Periksa relasi dan hak efektif lewat katalog, tanpa membaca data perusahaan."""
    tables = ['lajur.' + name for name in TABEL]
    row = role_login_gate.catalog_row(conn, """
        WITH tables AS (
            SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity, c.relowner
            FROM pg_catalog.pg_class c
            WHERE c.oid IN (SELECT to_regclass(n) FROM unnest(%s::text[]) n)
        ), writers AS (
            SELECT oid, prosecdef, proconfig, proowner FROM pg_catalog.pg_proc
            WHERE oid IN (to_regprocedure(%s), to_regprocedure(%s))
        ), roles AS (
            SELECT * FROM pg_catalog.pg_roles
            WHERE rolname IN ('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b')
        )
        SELECT
            (SELECT count(*)=4 AND bool_and(relrowsecurity AND relforcerowsecurity
                AND relowner='lajur_pilot_owner'::regrole) FROM tables)
                AND EXISTS (SELECT FROM pg_catalog.pg_roles o WHERE o.rolname='lajur_pilot_owner'
                    AND NOT o.rolcanlogin AND NOT o.rolsuper AND NOT o.rolbypassrls),
            (SELECT count(*)=2 AND bool_and(prosecdef AND proowner='lajur_pilot_owner'::regrole
                AND proconfig IS NOT DISTINCT FROM ARRAY['search_path=pg_catalog']::text[]) FROM writers),
            (SELECT current_user='lajur_pilot_identity' AND session_user=current_user
                AND count(*)=3 AND bool_and(__LOGIN_REQUIREMENT__ AND NOT rolsuper AND NOT rolcreatedb
                AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolreplication AND NOT rolinherit
                AND NOT has_schema_privilege(r.oid,'lajur','CREATE')
                AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid)
                AND NOT EXISTS (SELECT FROM writers f WHERE has_function_privilege(r.oid,f.oid,'EXECUTE')
                    <> (r.rolname <> 'lajur_pilot_identity')
                    OR has_function_privilege(r.oid,f.oid,'EXECUTE WITH GRANT OPTION'))
                AND NOT EXISTS (SELECT FROM tables t WHERE
                    has_table_privilege(r.oid,t.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                    OR has_any_column_privilege(r.oid,t.oid,'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')
                    OR CASE WHEN r.rolname='lajur_pilot_identity' OR t.relname='audit_produk'
                        THEN has_any_column_privilege(r.oid,t.oid,'SELECT')
                        ELSE NOT has_table_privilege(r.oid,t.oid,'SELECT') END))
             FROM roles r)
    """, (tables, FUNGSI, SATUAN))
    return row == (True, True, True)
