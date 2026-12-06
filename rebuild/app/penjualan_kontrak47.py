"""Input boundary for the complete goods-sales package.

No preview total, journal, tax amount, cost or actor supplied by the browser is
accepted here. SQL repeats eligibility, quota and arithmetic checks under lock.
Commercial fields retain the established quote/order contract.
"""
from decimal import Decimal
from . import penawaran as commercial
from .isian_tanggal import parse as parse_date

Invalid = commercial.Invalid
MAX_MINOR = 100000000000000
MAX_ITEMS = commercial.MAX_ITEMS
BASE = '/penjualan/barang'
INVOICE_EXTRA = {'mode', 'gudang', 'akun_piutang', 'akun_pendapatan', 'sumber',
                 'alokasi_dp', 'alasan_penyesuaian', 'tanggal_pajak', 'kejadian_pajak'}
INVOICE_FIELDS = commercial.HEADER | INVOICE_EXTRA
RECEIPT_FIELDS = {'tanggal', 'rekening', 'jumlah', 'referensi', 'alokasi_item'}
ADVANCE_FIELDS = RECEIPT_FIELDS | {'akun_uang_muka'}
ALLOCATION_FIELDS = {'tanggal', 'referensi', 'alokasi_item'}
RETURN_FIELDS = {'tanggal', 'alasan', 'akun_kredit', 'item', 'referensi_pajak',
                 'tanggal_pajak', 'dokumen_pajak_sah'}
REFUND_FIELDS = {'tanggal', 'sumber', 'versi', 'rekening', 'jumlah', 'referensi'}


def _shape(raw, fields, field):
    if type(raw) is not dict or set(raw) != fields:
        raise Invalid(field, 'Isian tidak lengkap atau mempunyai kolom yang tidak dikenal.')


def _rows(raw, field, *, minimum=0):
    if type(raw) is not list or not minimum <= len(raw) <= MAX_ITEMS:
        raise Invalid(field, 'Periksa jumlah baris (maksimal '+str(MAX_ITEMS)+').')
    return raw


def _day(value, field, *, optional=False):
    if optional and value == '':
        return ''
    try:
        return parse_date(value).isoformat()
    except (ValueError, TypeError):
        raise Invalid(field, 'Gunakan tanggal-bulan-tahun yang sah.') from None


def _account(value, field):
    return commercial.text(value, field, 24, required=True)


def _amount(value, field):
    return commercial.normalized_number(commercial.number(
        value, field, 2, Decimal(MAX_MINOR)/100, positive=True))


def _allocation(raw, field):
    """Explicit item attribution; SQL pins the target type, version and company."""
    result = []; known = set()
    for index, row in enumerate(_rows(raw, field, minimum=1), 1):
        label = field+' '+str(index)
        _shape(row, {'item', 'jumlah'}, label)
        item = commercial.ident(row['item'], label+' item')
        if item in known:
            raise Invalid(field, 'Satu item tidak boleh dialokasikan dua kali.')
        known.add(item)
        result.append(dict(item=item, jumlah=_amount(row['jumlah'], label+' jumlah')))
    return result


def _allocation_total(rows, amount, field):
    if sum((Decimal(row['jumlah']) for row in rows), Decimal(0)) != Decimal(amount):
        raise Invalid(field, 'Jumlah alokasi per item harus sama dengan uang yang diterima.')


def normalize_invoice(raw):
    _shape(raw, INVOICE_FIELDS, 'tagihan')
    if type(raw['item']) is list:
        for row in raw['item']:
            if type(row) is dict and 'diskon_jenis' in row and type(row['diskon_jenis']) is not str:
                raise Invalid('diskon_jenis', 'Pilih diskon persen atau nominal.')
    value = commercial.normalize_input({key: raw[key] for key in commercial.HEADER})
    if not value['jatuh_tempo']:
        raise Invalid('jatuh_tempo', 'Isi jatuh tempo tagihan.')
    mode = raw['mode']
    if type(mode) is not str or mode not in ('langsung', 'dari_pengiriman'):
        raise Invalid('mode', 'Pilih tagihan mandiri atau dari Pengiriman.')
    warehouse = commercial.ident(raw['gudang'], 'gudang', optional=mode=='dari_pengiriman')
    if mode == 'dari_pengiriman' and warehouse:
        raise Invalid('gudang', 'Gudang mengikuti sumber Pengiriman; tidak dipilih ulang.')
    ids = {row['id'] for row in value['item']}
    accounts = []; seen = set()
    for index, row in enumerate(_rows(raw['akun_pendapatan'], 'akun_pendapatan', minimum=1), 1):
        _shape(row, {'item', 'akun'}, 'akun_pendapatan')
        item = commercial.ident(row['item'], 'akun_pendapatan item')
        if item not in ids or item in seen:
            raise Invalid('akun_pendapatan', 'Akun pendapatan harus menunjuk setiap item tepat sekali.')
        seen.add(item)
        accounts.append(dict(item=item, akun=_account(row['akun'], 'akun_pendapatan')))
    if seen != ids:
        raise Invalid('akun_pendapatan', 'Isi akun pendapatan setiap item.')
    sources = []; covered = set(); source_ids = set()
    for row in _rows(raw['sumber'], 'sumber'):
        _shape(row, {'item', 'pengiriman', 'jumlah'}, 'sumber')
        item = commercial.ident(row['item'], 'sumber item')
        source = commercial.ident(row['pengiriman'], 'versi Pengiriman')
        quantity = commercial.number(row['jumlah'], 'jumlah sumber', 6,
                                     Decimal('1000000000'), positive=True)
        if item not in ids or item in covered or source in source_ids:
            raise Invalid('sumber', 'Gunakan satu versi Pengiriman yang berbeda untuk setiap item sumber.')
        covered.add(item); source_ids.add(source)
        expected = next(r['jumlah'] for r in value['item'] if r['id'] == item)
        if quantity != Decimal(expected):
            raise Invalid('sumber', 'Jumlah tagihan dan jumlah yang diambil dari Pengiriman harus sama.')
        sources.append(dict(item=item, pengiriman=source,
                            jumlah=commercial.normalized_number(quantity)))
    if mode == 'langsung' and sources:
        raise Invalid('sumber', 'Tagihan mandiri tidak memakai kuota Pengiriman.')
    if mode == 'dari_pengiriman' and covered != ids:
        raise Invalid('sumber', 'Pilih versi Pengiriman untuk setiap item tagihan.')
    advances = []; fund_items = set(); fund_versions = {}
    for row in _rows(raw['alokasi_dp'], 'alokasi_dp'):
        _shape(row, {'sumber', 'versi', 'item', 'jumlah'}, 'alokasi_dp')
        source = commercial.ident(row['sumber'], 'DP sumber')
        version = commercial.ident(row['versi'], 'versi DP')
        item = commercial.ident(row['item'], 'item alokasi DP')
        if item not in ids or (source, item) in fund_items:
            raise Invalid('alokasi_dp', 'Pilih item tagihan yang berbeda untuk setiap alokasi dari satu DP.')
        if source in fund_versions and fund_versions[source] != version:
            raise Invalid('alokasi_dp', 'Satu DP harus memakai versi sumber yang sama.')
        fund_items.add((source, item)); fund_versions[source] = version
        advances.append(dict(sumber=source, versi=version, item=item,
                             jumlah=_amount(row['jumlah'], 'jumlah DP digunakan')))
    tax_day = _day(raw['tanggal_pajak'], 'tanggal_pajak', optional=True)
    event = raw['kejadian_pajak']
    if type(event) is not str or event not in ('', 'penyerahan', 'perubahan_harga'):
        raise Invalid('kejadian_pajak', 'Periksa kejadian pajak yang sebenarnya.')
    reason = commercial.text(raw['alasan_penyesuaian'], 'alasan_penyesuaian', 1000, multiline=True)
    if mode == 'langsung':
        if tax_day != value['tanggal'] or event != 'penyerahan':
            raise Invalid('tanggal_pajak', 'Tagihan mandiri ini untuk penyerahan dan kejadian pajak pada tanggal yang sama. Kejadian lebih awal memerlukan alur tersendiri.')
        if reason:
            raise Invalid('alasan_penyesuaian', 'Tagihan mandiri bukan penyesuaian harga Pengiriman.')
    elif bool(tax_day) != bool(event):
        raise Invalid('tanggal_pajak', 'Tanggal dan alasan kejadian pajak harus diisi bersama.')
    elif event and (event != 'perubahan_harga' or not reason or tax_day != value['tanggal']):
        raise Invalid('alasan_penyesuaian', 'Perubahan kesepakatan harga memerlukan alasan dan tanggal tagihan yang sama. Salah catat sumber dikoreksi dari sumbernya.')
    value.update(mode=mode, gudang=warehouse, akun_piutang=_account(raw['akun_piutang'], 'akun_piutang'),
                 akun_pendapatan=accounts, sumber=sources, alokasi_dp=advances,
                 alasan_penyesuaian=reason, tanggal_pajak=tax_day, kejadian_pajak=event)
    return value


def normalize_receipt(raw):
    _shape(raw, RECEIPT_FIELDS, 'penerimaan')
    amount = _amount(raw['jumlah'], 'jumlah diterima')
    rows = _allocation(raw['alokasi_item'], 'alokasi_item')
    _allocation_total(rows, amount, 'alokasi_item')
    return dict(tanggal=_day(raw['tanggal'], 'tanggal'),
                rekening=_account(raw['rekening'], 'rekening'), jumlah=amount,
                referensi=commercial.text(raw['referensi'], 'referensi', 160), alokasi_item=rows)


def normalize_advance(raw):
    # Here alokasi_item identifies ORDER items; receipt attribution identifies
    # INVOICE items. Their writers use distinct typed foreign keys.
    _shape(raw, ADVANCE_FIELDS, 'uang_muka')
    value = normalize_receipt({key: raw[key] for key in RECEIPT_FIELDS})
    value['akun_uang_muka'] = _account(raw['akun_uang_muka'], 'akun_uang_muka')
    if value['rekening'] == value['akun_uang_muka']:
        raise Invalid('akun_uang_muka', 'Rekening penerimaan dan akun kewajiban uang muka harus berbeda.')
    return value


def normalize_allocation(raw):
    _shape(raw, ALLOCATION_FIELDS, 'alokasi_dp')
    rows = _allocation(raw['alokasi_item'], 'alokasi_item')
    if sum((Decimal(row['jumlah']) for row in rows), Decimal(0)) > Decimal(MAX_MINOR)/100:
        raise Invalid('alokasi_item', 'Jumlah perhitungan DP melebihi batas jurnal.')
    return dict(tanggal=_day(raw['tanggal'], 'tanggal'),
                referensi=commercial.text(raw['referensi'], 'referensi', 160), alokasi_item=rows)


def normalize_return(raw):
    _shape(raw, RETURN_FIELDS, 'retur')
    day = _day(raw['tanggal'], 'tanggal')
    tax_day = _day(raw['tanggal_pajak'], 'tanggal_pajak', optional=True)
    if type(raw['dokumen_pajak_sah']) is not bool:
        raise Invalid('dokumen_pajak_sah', 'Periksa pernyataan dokumen retur pajak.')
    reference = commercial.text(raw['referensi_pajak'], 'referensi_pajak', 160)
    if tax_day and tax_day != day:
        raise Invalid('tanggal_pajak', 'Tanggal retur pajak mengikuti pengembalian barang yang sebenarnya.')
    if raw['dokumen_pajak_sah'] and (not reference or not tax_day):
        raise Invalid('referensi_pajak', 'Isi referensi dan tanggal dokumen retur pajak yang dikonfirmasi.')
    # SQL requires the complete statement for every taxable source treatment,
    # including a zero rate. The browser cannot classify a source as non-taxable.
    rows = []; seen = set()
    for row in _rows(raw['item'], 'item retur', minimum=1):
        _shape(row, {'sumber', 'jumlah', 'gudang', 'kondisi'}, 'item retur')
        source = commercial.ident(row['sumber'], 'sumber penyerahan')
        if source in seen:
            raise Invalid('sumber', 'Satu sumber fisik hanya dipakai sekali dalam satu retur.')
        seen.add(source)
        if row['kondisi'] != 'layak_jual':
            raise Invalid('kondisi', 'Retur barang rusak ditahan sampai penilaian pemulihan dan stok karantina tersedia; jangan masukkan sebagai stok layak jual.')
        quantity = commercial.number(row['jumlah'], 'jumlah retur', 6,
                                     Decimal('1000000000'), positive=True)
        rows.append(dict(sumber=source, jumlah=commercial.normalized_number(quantity),
                         gudang=commercial.ident(row['gudang'], 'gudang tujuan'), kondisi='layak_jual'))
    return dict(tanggal=day, referensi_pajak=reference, tanggal_pajak=tax_day,
                dokumen_pajak_sah=raw['dokumen_pajak_sah'],
                alasan=commercial.text(raw['alasan'], 'alasan', 1000, required=True, multiline=True),
                akun_kredit=commercial.text(raw['akun_kredit'], 'akun_kredit', 24), item=rows)


def normalize_refund(raw):
    _shape(raw, REFUND_FIELDS, 'refund')
    return dict(tanggal=_day(raw['tanggal'], 'tanggal'),
                sumber=commercial.ident(raw['sumber'], 'sumber kewajiban'),
                versi=commercial.ident(raw['versi'], 'versi sumber kewajiban'),
                rekening=_account(raw['rekening'], 'rekening pengembalian'),
                jumlah=_amount(raw['jumlah'], 'jumlah dikembalikan'),
                referensi=commercial.text(raw['referensi'], 'referensi', 160))
