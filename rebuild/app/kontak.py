"""Validasi formulir dan kontrak akses direktori kontak."""
import os
import re

TIPE = {'pelanggan': 'Pelanggan', 'pemasok': 'Pemasok', 'pegawai': 'Pegawai', 'lainnya': 'Lainnya'}
BIDANG = (('nama', 'Nama kontak', 160), ('organisasi', 'Nama organisasi', 160),
          ('email', 'Email', 254), ('telepon', 'Telepon', 50), ('alamat', 'Alamat', 500))
FUNGSI = 'lajur.simpan_kontak(uuid,integer,text[],text,text,text,text,text,jsonb,text,boolean)'


class IsianTidakValid(ValueError):
    pass


def enabled():
    return os.environ.get('LAJUR_KONTAK_ENABLED') == '1'


def validate(values):
    if not values['tipe'] or not set(values['tipe']).issubset(TIPE):
        raise IsianTidakValid('Pilih tipe kontak.')
    if not values['nama'].strip():
        raise IsianTidakValid('Masukkan nama kontak.')
    for key, label, limit in BIDANG:
        value = values[key]
        if len(value) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise IsianTidakValid(f'Periksa isian {label.lower()} (maksimum {limit} karakter).')
    if values['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+', values['email']):
        raise IsianTidakValid('Periksa alamat email.')
    if values['status'] not in ('aktif', 'arsip'):
        raise IsianTidakValid('Pilih status kontak.')


def ready(connection):
    # Check via catalog only. Identity never reads contact data.
    rows = connection.execute("""SELECT
        (SELECT count(*)=4 AND bool_and(relrowsecurity AND relforcerowsecurity)
         FROM pg_catalog.pg_class WHERE oid IN (to_regclass('lajur.kontak'),to_regclass('lajur.audit_kontak'),to_regclass('lajur.grup_kontak'),to_regclass('lajur.audit_grup_kontak'))),
        count(*)=2 AND bool_and(has_function_privilege(oid,%s,'EXECUTE')
            AND has_function_privilege(oid,'lajur.kelola_grup_kontak(uuid,text,text,text)','EXECUTE')
            AND has_table_privilege(oid,'lajur.grup_kontak','SELECT')
            AND NOT has_table_privilege(oid,'lajur.grup_kontak','INSERT,UPDATE,DELETE,TRUNCATE')
            AND NOT has_table_privilege(oid,'lajur.audit_grup_kontak','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
            AND has_table_privilege(oid,'lajur.kontak','SELECT')
            AND NOT has_table_privilege(oid,'lajur.kontak','INSERT,UPDATE,DELETE,TRUNCATE')
            AND NOT has_table_privilege(oid,'lajur.audit_kontak','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')),
        NOT has_table_privilege(current_user,'lajur.kontak','SELECT,INSERT,UPDATE,DELETE,TRUNCATE')
            AND NOT has_function_privilege(current_user,'lajur.kelola_grup_kontak(uuid,text,text,text)','EXECUTE')
            AND NOT has_function_privilege(current_user,%s,'EXECUTE')
        FROM pg_catalog.pg_roles WHERE rolname IN ('lajur_pilot_a','lajur_pilot_b')""", (FUNGSI,FUNGSI)).fetchone()
    return rows == (True, True, True)


# (field, label, HTML type, max characters). Repeated addresses and accounts
# are ordered lists, so users can select different destinations on later documents.
PROFIL = (('nomor','Nomor kontak','text',80), ('sapaan','Sapaan','text',40),
          ('sekunder','Telepon sekunder','tel',50), ('fax','Fax','tel',50))
WILAYAH = tuple((k,n,'text',100) for k,n in (
    ('negara','Negara'),('provinsi','Provinsi'),('kota','Kota / kabupaten'),
    ('kecamatan','Kecamatan'),('kelurahan','Kelurahan'),('kode_pos','Kode pos')))
PAJAK = (('jenis_id','Tipe kartu identitas','text',40), ('nomor_id','Nomor kartu identitas','text',60),
         ('npwp','NPWP','text',32))
JAM = (('jam_buka','Jam buka','time',5), ('jam_tutup','Jam tutup','time',5))
KIRIM = (('alamat','Alamat','text',500),) + WILAYAH + (
    ('lintang','Lintang','text',24),('bujur','Bujur','text',24))
BANK = (('bank','Nama bank','text',100), ('cabang','Cabang','text',100),
        ('pemilik','Nama pemilik rekening','text',160), ('nomor','Nomor rekening','text',60))
BATAS = (('maks_utang','Batas utang (Rp)','text',20), ('maks_piutang','Batas piutang (Rp)','text',20))
LAIN = (('lahir','Tanggal lahir','date',10), ('deskripsi','Catatan','text',1000))
TUNGGAL = PROFIL + WILAYAH + PAJAK + JAM + BATAS + LAIN
BERULANG = (('kirim','Alamat pengiriman',KIRIM), ('bank','Rekening bank',BANK))


def read_form(form):
    values = {key:str(form.get(key,'')) for key,_,_ in BIDANG}
    values.update(tipe=list(dict.fromkeys(form.getlist('tipe'))), grup=str(form.get('grup','')),
                  status=str(form.get('status','aktif')))
    detail = {key:str(form.get(key,'')) for key,_,_,_ in TUNGGAL}
    for key in ('akun_utang','akun_piutang','pajak','foto'):
        detail[key] = str(form.get(key,''))
    for group,_,fields in BERULANG:
        lists = [form.getlist(group+'_'+key) for key,_,_,_ in fields]
        if len({len(v) for v in lists})!=1:
            raise IsianTidakValid('Bagian berulang tidak lengkap.')
        detail[group] = [dict(zip((key for key,*_ in fields), row)) for row in zip(*lists) if any(row)]
    values['detail'] = detail
    return values


def validate_detail(values):
    photo_pixels(values['detail']['foto'])
    from datetime import date, time
    from decimal import Decimal
    detail = values['detail']
    def valid_fields(row, fields):
        for key,label,kind,limit in fields:
            value = row[key]
            if len(value)>limit or any(ord(c)<32 or ord(c)==127 for c in value):
                raise IsianTidakValid(f'Periksa {label.lower()}.')
            if value:
                try:
                    if kind=='date': date.fromisoformat(value)
                    if kind=='time': time.fromisoformat(value)
                except ValueError:
                    raise IsianTidakValid(f'Periksa {label.lower()}.') from None
    valid_fields(detail,TUNGGAL)
    if len(values['grup'])>100 or any(ord(c)<32 for c in values['grup']):
        raise IsianTidakValid('Periksa nama grup.')
    if detail['npwp'] and not re.fullmatch(r'[0-9]+', detail['npwp']):
        raise IsianTidakValid('Gunakan angka untuk NPWP.')
    if detail['pajak'] not in ('','1'):
        raise IsianTidakValid('Status pajak tidak valid.')
    for key, label, _, _ in BATAS:
        if detail[key] and not re.fullmatch(r'[0-9]{1,16}(?:[.,][0-9]{1,2})?', detail[key]):
            raise IsianTidakValid(f'Periksa {label.lower()}.')
    for group,label,fields in BERULANG:
        if len(detail[group])>20:
            raise IsianTidakValid(f'Maksimal 20 entri untuk {label.lower()}.')
        for row in detail[group]:
            valid_fields(row,fields)
            if group=='bank' and not (row['bank'].strip() and row['nomor'].strip()):
                raise IsianTidakValid('Lengkapi nama bank dan nomor rekening.')
            if group=='kirim':
                if not row['alamat'].strip():
                    raise IsianTidakValid('Lengkapi alamat pengiriman.')
                for key,limit in (('lintang',90),('bujur',180)):
                    value=row[key]
                    if value and (not re.fullmatch(r'-?[0-9]{1,3}(?:\.[0-9]+)?',value) or abs(Decimal(value))>limit):
                        raise IsianTidakValid(f'Periksa {key} alamat pengiriman.')


PHOTO_SIDE = 96


def photo_pixels(encoded):
    import base64
    import binascii
    if not encoded:
        return b''
    if len(encoded)!=PHOTO_SIDE*PHOTO_SIDE*4:
        raise IsianTidakValid('Format foto kontak tidak valid.')
    try:
        decoded=base64.b64decode(encoded,validate=True)
        if len(decoded)!=PHOTO_SIDE*PHOTO_SIDE*3:
            raise IsianTidakValid('Format foto kontak tidak valid.')
        return decoded
    except (ValueError,binascii.Error):
        raise IsianTidakValid('Format foto kontak tidak valid.') from None


def photo_url(encoded):
    """Encode a fixed RGB thumbnail. Source files and their metadata are never stored."""
    import base64
    import struct
    import zlib
    pixels=photo_pixels(encoded)
    if not pixels:
        return ''
    def chunk(kind, data):
        return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data))
    stride=PHOTO_SIDE*3
    scans=b''.join(b'\x00'+pixels[i:i+stride] for i in range(0,len(pixels),stride))
    png=(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',PHOTO_SIDE,PHOTO_SIDE,8,2,0,0,0))
         +chunk(b'IDAT',zlib.compress(scans))+chunk(b'IEND',b''))
    return 'data:image/png;base64,'+base64.b64encode(png).decode('ascii')
