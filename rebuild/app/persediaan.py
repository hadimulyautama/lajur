"""Company-owned inventory configuration. This module never posts stock or money."""
import re
from uuid import UUID
from .produk import KODE_AKUN

WAREHOUSE_FIELDS=('kode','nama','lokasi_fisik','catatan','aktif')
PROFILE_FIELDS=('produk_id','akun_persediaan','akun_hpp','aktif')
MAPPING_MESSAGE='Akun persediaan dan HPP terkunci karena barang sudah memiliki histori stok'
TYPE_MESSAGE='Barang ini sudah memiliki profil persediaan. Jenisnya harus tetap Barang.'


class IsianTidakValid(ValueError):
    pass


def form_values(data, fields):
    values={}
    for name in (*fields,'revisi','csrf','company'):
        submitted=data.getlist(name)
        if len(submitted)!=1 or not isinstance(submitted[0],str):
            raise IsianTidakValid('Isian formulir tidak lengkap atau berulang. Tidak ada perubahan disimpan.')
        values[name]=submitted[0].strip()
    if not re.fullmatch(r'0|[1-9][0-9]{0,9}',values['revisi']) or int(values['revisi'])>=2147483647:
        raise IsianTidakValid('Revisi tidak valid.')
    if values['aktif'] not in ('0','1'):
        raise IsianTidakValid('Pilih status aktif atau diarsipkan.')
    return values


def plain(value,label,limit,required=True):
    if (required and not value) or len(value)>limit or any(ord(c)<32 or ord(c)==127 for c in value):
        raise IsianTidakValid(f'Periksa {label} (maksimum {limit} karakter).')
    return value


def warehouse_parameters(values):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,31}',values['kode']):
        raise IsianTidakValid('Kode gudang memakai 1–32 huruf, angka, titik, garis bawah atau tanda hubung.')
    return (values['kode'],plain(values['nama'],'nama gudang',120),
            plain(values['lokasi_fisik'],'lokasi fisik',240),plain(values['catatan'],'catatan',500,False),values['aktif']=='1')


def profile_parameters(values):
    try: UUID(values['produk_id'])
    except (ValueError,TypeError,AttributeError):
        raise IsianTidakValid('Pilih barang milik perusahaan.') from None
    for field in ('akun_persediaan','akun_hpp'):
        if not KODE_AKUN.fullmatch(values[field]):
            raise IsianTidakValid('Pilih kode akun persediaan dan akun HPP.')
    return values['akun_persediaan'],values['akun_hpp'],values['aktif']=='1'


def profile_exists(conn,ident):
    # Also protects catalog editing while the inventory UI flag is paused.
    if conn.execute("SELECT to_regclass('lajur.profil_persediaan') IS NOT NULL").fetchone()!=(True,):
        return False
    return conn.execute('SELECT EXISTS(SELECT FROM lajur.profil_persediaan WHERE produk_id=%s)',(ident,)).fetchone()==(True,)


def profile_has_history(conn,ident):
    if conn.execute("SELECT to_regclass('lajur.akar_saldo_awal_stok') IS NOT NULL").fetchone()!=(True,):return False
    return conn.execute('SELECT EXISTS(SELECT FROM lajur.akar_saldo_awal_stok WHERE produk_id=%s)',(ident,)).fetchone()==(True,)


# Exact selected codes are included even after archival; suggestions never silently
# replace a submitted selection. Codes beyond the bounded suggestions remain valid.
def choices(conn,values,q='',page=1):
    selected=values.get('produk_id','')
    try: selected=UUID(selected)
    except (ValueError,TypeError,AttributeError): selected=None
    goods=conn.execute("""SELECT id,sku,nama,dasar FROM lajur.produk p WHERE p.id=%s OR(jenis='barang' AND aktif
        AND (strpos(lower(sku),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0)
        AND NOT EXISTS(SELECT FROM lajur.profil_persediaan s WHERE (s.perusahaan_id,s.produk_id)=(p.perusahaan_id,p.id)))
        ORDER BY lower(nama),id LIMIT 101 OFFSET %s""",(selected,q,q,(page-1)*100)).fetchall()
    if selected:
        exact=conn.execute('SELECT id,sku,nama,dasar FROM lajur.produk WHERE id=%s',(selected,)).fetchall()
        goods=exact+[row for row in goods if row[0]!=selected]
    accounts=conn.execute("""SELECT r.kode,r.nama,r.kategori,r.aktif FROM lajur.rekening r
        WHERE r.kode IN(%s,%s) OR (r.aktif AND r.saldo_normal='debit' AND r.kategori IN('aset','beban')
        AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=r.perusahaan_id AND c.induk_kode=r.kode AND c.aktif))
        ORDER BY r.kode LIMIT 202""",(values.get('akun_persediaan',''),values.get('akun_hpp',''))).fetchall()
    # Fetch selected labels separately so a large chart of accounts cannot cut them off.
    selected=conn.execute('SELECT kode,nama,kategori,aktif FROM lajur.rekening WHERE kode IN(%s,%s)',
                         (values.get('akun_persediaan',''),values.get('akun_hpp',''))).fetchall()
    return goods, list({row[0]:row for row in [*accounts,*selected]}.values())


MAPPING_VALID="""NOT EXISTS(SELECT FROM (VALUES(s.akun_persediaan,'aset'),(s.akun_hpp,'beban'))v(kode,kategori)
 WHERE NOT EXISTS(SELECT FROM lajur.rekening r WHERE r.perusahaan_id=s.perusahaan_id AND r.kode=v.kode
 AND r.aktif AND r.kategori=v.kategori AND r.saldo_normal='debit'
 AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=r.perusahaan_id AND c.induk_kode=r.kode AND c.aktif)))"""
