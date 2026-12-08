"""Nonposting supplier-document input, independent of individual asset identity.

Normalization is pure. Explicit store calls only the nonposting document RPC.
No register, journal, stock movement, payment or schedule is created here.
"""
from decimal import Decimal, ROUND_HALF_UP
from .penawaran import Invalid, text, ident, number as strict_number, normalized_number
from .isian_tanggal import parse as parse_date

MAX_ITEMS = 40
MAX_TOTAL_MINOR = Decimal('100000000000000')
HEADER = frozenset(('pemasok', 'tanggal', 'berlaku_sampai', 'nomor_pemasok',
                    'termin', 'referensi', 'pesan', 'item'))
ITEM = frozenset(('id', 'produk', 'nama', 'jenis', 'merek', 'model',
                  'spesifikasi', 'deskripsi', 'jumlah', 'satuan', 'harga'))


def number(value, field, scale, limit, *, positive=False):
    # Native forms accept Indonesian decimal commas; the DB payload stays canonical.
    if type(value) is str:
        value = value.replace(',', '.')
    return strict_number(value, field, scale, limit, positive=positive)


def normalize_input(raw):
    if type(raw) is not dict or set(raw) != HEADER:
        raise Invalid('dokumen', 'Isian Penawaran tidak lengkap atau berisi kolom yang tidak tersedia.')
    supplier = ident(raw['pemasok'], 'pemasok')
    if type(raw['tanggal']) is not str or type(raw['berlaku_sampai']) is not str:
        raise Invalid('tanggal', 'Tanggal dokumen dan masa berlaku harus berupa teks tanggal yang sah.')
    try:
        day = parse_date(raw['tanggal'])
        until = parse_date(raw['berlaku_sampai']) if raw['berlaku_sampai'] else None
        if until and until < day:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise Invalid('tanggal', 'Periksa tanggal dokumen dan masa berlaku.') from None
    if type(raw['item']) is not list or not 1 <= len(raw['item']) <= MAX_ITEMS:
        raise Invalid('item', 'Isi 1 sampai 40 baris barang yang ditawarkan.')
    result = []
    keys = set()
    total = Decimal(0)
    for ordinal, row in enumerate(raw['item'], 1):
        field = 'item.' + str(ordinal-1) + '.'
        if type(row) is not dict or set(row) != ITEM:
            raise Invalid(field+'nama', 'Baris '+str(ordinal)+' — kolom barang tidak sesuai.')
        key = ident(row['id'], field+'id')
        if key in keys:
            raise Invalid(field+'id', 'Identitas baris berulang; muat ulang formulir tanpa mengulangi Simpan.')
        keys.add(key)
        qty = number(row['jumlah'], field+'jumlah', 6, Decimal('1000000000'), positive=True)
        price = number(row['harga'], field+'harga', 2, Decimal('9999999999999.99'))
        total += (qty * price * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        if total > MAX_TOTAL_MINOR:
            raise Invalid(field+'harga', 'Total Penawaran melebihi batas dokumen.')
        item = dict(id=key, produk=ident(row['produk'], field+'produk', optional=True),
                    jumlah=normalized_number(qty), harga=normalized_number(price))
        for key, limit in (('nama',160), ('jenis',80), ('merek',80), ('model',80),
                           ('satuan',40), ('spesifikasi',1000), ('deskripsi',1000)):
            item[key] = text(row[key], field+key, limit,
                             required=key in ('nama','satuan'),
                             multiline=key in ('spesifikasi','deskripsi'))
        result.append(item)
    return dict(pemasok=supplier, tanggal=day.isoformat(),
                berlaku_sampai=until.isoformat() if until else '',
                nomor_pemasok=text(raw['nomor_pemasok'], 'nomor_pemasok', 160),
                termin=text(raw['termin'], 'termin', 80),
                referensi=text(raw['referensi'], 'referensi', 160),
                pesan=text(raw['pesan'], 'pesan', 2000, multiline=True), item=result)


def commercial_totals(normalized):
    """Quote amounts only; not a tax or capitalization basis."""
    rows = [int((Decimal(row['jumlah']) * Decimal(row['harga']) * 100)
                .quantize(Decimal(1), rounding=ROUND_HALF_UP))
            for row in normalized['item']]
    return dict(item_minor=rows, total_minor=sum(rows),
                pembulatan='half_up_minor_per_item',
                dasar='harga_penawaran_bukan_penetapan_pajak_atau_kapitalisasi')


BASES=dict.fromkeys(('penawaran','pesanan','pembelian'),'/pembelian-aset')
CONVERSION_LIMIT = ('Konversi ke Pesanan saat ini memindahkan seluruh jumlah setiap baris. '
                    'Pemesanan dan penerimaan sebagian belum tersedia; jumlah tidak akan diubah otomatis.')


STATES={'tercatat':'Tercatat','disetujui':'Disetujui','ditolak':'Ditolak',
        'dibatalkan':'Dibatalkan','dihapus':'Dihapus'}


def store(conn,doc,values,raw,action,*,source=None):
    from uuid import UUID
    from psycopg.types.json import Jsonb
    return conn.execute('SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (doc,UUID(values['event']),UUID(values['permintaan']),int(values['revisi']),
         action,values['jenis'],Jsonb(raw),source,values.get('alasan',''))).fetchone()[0]


READ='''SELECT d.id,d.jenis,d.nomor,v.id,v.revisi,v.status,v.tanggal,v.total_minor,v.snapshot,
 s.pesanan_id,src.penawaran_id,src.versi_penawaran
 FROM lajur.dokumen_pembelian65 d
 JOIN LATERAL(SELECT * FROM lajur.versi_dokumen_pembelian65 x
 WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY revisi DESC LIMIT 1)v ON true
 LEFT JOIN lajur.asal_pesanan_pembelian65 s ON(s.perusahaan_id,s.penawaran_id)=(d.perusahaan_id,d.id)
 LEFT JOIN lajur.asal_pesanan_pembelian65 src ON(src.perusahaan_id,src.pesanan_id)=(d.perusahaan_id,d.id)'''
ASSET_PURPOSE="EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 purpose WHERE(purpose.perusahaan_id,purpose.dokumen_id,purpose.revisi)=(d.perusahaan_id,d.id,1)AND NOT(purpose.snapshot?'tujuan'))"
NAMES=('id','jenis','nomor','versi','revisi','status','tanggal','total_minor','snapshot',
       'pesanan','penawaran','versi_penawaran')


def get(conn,doc):
    row=conn.execute(READ+' WHERE d.id=%s AND '+ASSET_PURPOSE,(doc,)).fetchone()
    return dict(zip(NAMES,row))if row else None


def listing(conn,kind,*,q='',status='semua',page=1,size=20):
    if kind not in BASES or status not in('semua',*STATES)or type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100)or type(q)is not str or len(q)>160:
        raise Invalid('filter','Filter atau halaman dokumen tidak sah.')
    where=" WHERE "+ASSET_PURPOSE+" AND d.jenis=%s AND strpos(lower(d.nomor||' '||coalesce(v.snapshot->'pemasok'->>'nama','')||' '||(v.snapshot->'isian'->'item')::text),lower(%s))>0 AND(%s='semua'OR v.status=%s)"
    rows=conn.execute(READ+where+' ORDER BY v.tanggal DESC,d.id LIMIT %s OFFSET %s',(kind,q,status,status,size+1,(page-1)*size)).fetchall()
    return dict(items=[dict(zip(NAMES,row))for row in rows[:size]],more=len(rows)>size)


def history(conn,doc,*,page=1,size=20):
    if type(page)is not int or page<1 or size not in(10,20,50,100):raise Invalid('riwayat','Halaman riwayat tidak sah.')
    return conn.execute('SELECT revisi,aksi,status,pengguna_id,waktu,payload FROM lajur.versi_dokumen_pembelian65 WHERE dokumen_id=%s ORDER BY revisi DESC LIMIT %s OFFSET %s',(doc,size+1,(page-1)*size)).fetchall()
