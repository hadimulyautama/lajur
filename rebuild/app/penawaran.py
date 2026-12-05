"""Commercial quote input contract. No stock, journal or payment side effects."""
from decimal import Decimal, InvalidOperation
import os
import re
from uuid import UUID
from .isian_tanggal import parse as parse_date

BASE = '/penjualan/penawaran'
MAX_ITEMS = 40
STATES = {'draf': 'Draf', 'terkirim': 'Terkirim', 'diterima': 'Diterima pelanggan',
          'ditolak': 'Ditolak pelanggan'}
# A linked order/invoice will own a separate transition; it is not a manual status.
HEADER = {'pelanggan', 'tanggal', 'jatuh_tempo', 'termin', 'referensi',
          'harga_termasuk_pajak', 'pesan', 'item'}
ITEM = {'id', 'produk', 'produk_revisi', 'deskripsi', 'jumlah', 'satuan',
        'harga', 'diskon_jenis', 'diskon', 'versi_ppn'}

class Invalid(ValueError):
    def __init__(self, field, message):
        self.field = field
        super().__init__(message)

def enabled():
    return os.environ.get('LAJUR_PENAWARAN_ENABLED') == '1'

def text(value, field, limit, *, required=False, multiline=False):
    if type(value) is not str:
        raise Invalid(field, 'Periksa isian teks.')
    value = value.replace('\r\n', '\n').replace('\r', '\n').strip()
    if len(value) > limit or (required and not value) or any(
            (ord(c) < 32 and not (multiline and c in '\n\t')) or 127 <= ord(c) <= 159 for c in value):
        raise Invalid(field, 'Periksa isian '+field+' (maksimal '+str(limit)+' karakter).')
    return value

def ident(value, field, *, optional=False):
    if optional and value == '':
        return ''
    try:
        if type(value) is not str: raise ValueError()
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise Invalid(field, 'Pilih data '+field+' yang sah.') from None

def number(value, field, scale, limit, *, positive=False):
    if type(value) is not str or not re.fullmatch(r'[0-9]{1,16}(?:[.][0-9]{1,'+str(scale)+r'})?', value):
        raise Invalid(field, 'Periksa '+field+' (maksimal '+str(scale)+' desimal, tanpa pemisah ribuan).')
    try: amount = Decimal(value)
    except InvalidOperation: raise Invalid(field, 'Angka tidak sah.') from None
    if amount > limit or (positive and amount <= 0):
        raise Invalid(field, field+' harus '+('lebih dari nol dan ' if positive else '')+'tidak melebihi '+str(limit)+'.')
    return amount

def normalized_number(value):
    return format(value, 'f').rstrip('0').rstrip('.') if '.' in format(value, 'f') else format(value, 'f')

def normalize_input(raw):
    """Normalize input without consulting mutable masters or trusting totals."""
    if type(raw) is not dict or set(raw) != HEADER:
        raise Invalid('dokumen', 'Isian Penawaran tidak lengkap atau mempunyai kolom yang tidak dikenal.')
    customer = ident(raw['pelanggan'], 'pelanggan')
    dates = {}
    for field in ('tanggal', 'jatuh_tempo'):
        if type(raw[field]) is not str:
            raise Invalid(field, 'Gunakan tanggal-bulan-tahun yang sah.')
        try: dates[field] = None if field=='jatuh_tempo' and raw[field]=='' else parse_date(raw[field])
        except (ValueError, TypeError):
            raise Invalid(field, 'Gunakan tanggal-bulan-tahun yang sah.') from None
    day, due = dates['tanggal'], dates['jatuh_tempo']
    if due is not None and due < day:
        raise Invalid('jatuh_tempo', 'Jatuh tempo tidak boleh mendahului tanggal transaksi.')
    if type(raw['harga_termasuk_pajak']) is not bool:
        raise Invalid('harga_termasuk_pajak', 'Periksa pilihan harga termasuk pajak.')
    if type(raw['item']) is not list or not 1 <= len(raw['item']) <= MAX_ITEMS:
        raise Invalid('item', 'Isi 1 sampai '+str(MAX_ITEMS)+' produk.')
    rows = []; keys = set()
    for index, row in enumerate(raw['item'], 1):
        prefix = 'item '+str(index)+' '
        if type(row) is not dict or set(row) != ITEM:
            raise Invalid(prefix, 'Periksa kelengkapan baris '+str(index)+'.')
        key = ident(row['id'], prefix+'identitas')
        if key in keys: raise Invalid(prefix, 'Identitas baris tidak boleh berulang.')
        keys.add(key)
        if type(row['produk_revisi']) is not str or not re.fullmatch('[1-9][0-9]{0,8}', row['produk_revisi']):
            raise Invalid(prefix+'produk', 'Pilih versi produk yang sah.')
        quantity = number(row['jumlah'], prefix+'jumlah', 6, Decimal('1000000000'), positive=True)
        price = number(row['harga'], prefix+'harga', 2, Decimal('9999999999999.99'))
        if row['diskon_jenis'] not in ('persen', 'nominal'):
            raise Invalid(prefix+'diskon', 'Pilih diskon persen atau nominal.')
        discount = number(row['diskon'], prefix+'diskon', 2, Decimal('100') if row['diskon_jenis']=='persen' else Decimal('9999999999999.99'))
        unit = text(row['satuan'], prefix+'satuan', 24, required=True)
        if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,23}', unit):
            raise Invalid(prefix+'satuan', 'Pilih satuan produk yang sah.')
        rows.append(dict(id=key, produk=ident(row['produk'], prefix+'produk'),
            produk_revisi=row['produk_revisi'], deskripsi=text(row['deskripsi'], prefix+'deskripsi', 1000, multiline=True),
            jumlah=normalized_number(quantity), satuan=unit, harga=normalized_number(price),
            diskon_jenis=row['diskon_jenis'], diskon=normalized_number(discount),
            versi_ppn=ident(row['versi_ppn'], prefix+'PPN', optional=True)))
    return dict(pelanggan=customer, tanggal=day.isoformat(), jatuh_tempo=due.isoformat() if due else '',
        termin=text(raw['termin'], 'termin', 80), referensi=text(raw['referensi'], 'referensi', 160),
        harga_termasuk_pajak=raw['harga_termasuk_pajak'], pesan=text(raw['pesan'], 'pesan', 2000, multiline=True), item=rows)
