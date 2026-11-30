"""Goods invoice input/adapter. PostgreSQL owns posting, stock and source cost."""
from fractions import Fraction
from psycopg.types.json import Jsonb
import re
from . import saldo_awal as stock,persediaan
from .isian_persediaan import baca_form

IsianTidakValid=stock.IsianTidakValid
MAX_ITEMS=20  # Generic pure parser retained; first posting contract is one SKU.
POSTED_MAX_ITEMS=1
BASE='/penjualan/barang'
MAX_MINOR=stock.MAX_MINOR
FIELDS=('csrf','company','permintaan','gudang','pelanggan','tanggal','jatuh_tempo','akun_piutang','referensi','fingerprint')
ITEM_FIELDS=('produk','satuan','jumlah','harga','pendapatan')
MAX_CONTROLS=len(FIELDS)+MAX_ITEMS*len(ITEM_FIELDS)+1


def form_values(data):
    values=baca_form(data,FIELDS,ITEM_FIELDS,MAX_ITEMS,IsianTidakValid)
    if values['aksi'] not in ('simpan','hitung'):
        raise IsianTidakValid('Aksi formulir tidak dikenali.')
    return values


def _day(value,label):
    try:return stock.day(value)
    except IsianTidakValid:
        raise IsianTidakValid(label+' harus berupa tanggal DD-MM-YYYY yang valid.') from None


def unit_price(raw):
    """Price is per entered unit, not per base unit or the whole line."""
    value=raw.strip().replace(',','.')
    if not re.fullmatch(r'[0-9]{1,13}(?:[.][0-9]{1,2})?',value):
        raise IsianTidakValid('Harga per satuan dalam Rupiah, maksimal dua desimal tanpa pemisah ribuan.')
    minor=Fraction(value)*100
    if minor.denominator!=1 or not 0<=minor<=MAX_MINOR:
        raise IsianTidakValid('Harga per satuan melebihi batas yang didukung.')
    return value


def sale_items(rows):
    """Quantities and unit prices remain exact; round each sale line only once."""
    if not 1<=len(rows)<=MAX_ITEMS:
        raise IsianTidakValid('Isi satu sampai 20 baris barang.')
    result=[];seen=set();total=0
    for number,row in enumerate(rows,1):
        try:
            product=stock.uuid(row['produk'],'barang');unit=row['satuan']
            if product in seen:raise IsianTidakValid('Barang yang sama hanya boleh satu baris per gudang.')
            if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,23}',unit):raise IsianTidakValid('Pilih satuan input.')
            quantity=stock.quantity(row['jumlah']);price=unit_price(row['harga'])
            account=row['pendapatan']
            if not persediaan.KODE_AKUN.fullmatch(account):raise IsianTidakValid('Pilih akun pendapatan barang.')
            amount=Fraction(quantity)*Fraction(price)*100
            whole,remainder=divmod(amount.numerator,amount.denominator)
            minor=whole+(2*remainder>=amount.denominator)
            if not 1<=minor<=MAX_MINOR:
                raise IsianTidakValid('Nilai penjualan baris setelah pembulatan minimal Rp0,01 dan dalam batas jurnal.')
            total+=minor;seen.add(product)
            result.append(dict(produk=str(product),satuan=unit,jumlah=quantity,harga=price,pendapatan=account,nilai=minor))
        except IsianTidakValid as exc:
            raise IsianTidakValid(f'Barang {number}: {exc}') from None
    if total>MAX_MINOR:
        raise IsianTidakValid('Total penjualan melebihi batas jurnal.')
    return result,total


def parameters(values):
    warehouse=stock.uuid(values['gudang'],'gudang');customer=stock.uuid(values['pelanggan'],'pelanggan')
    day=_day(values['tanggal'],'Tanggal penyerahan dan faktur')
    due=_day(values['jatuh_tempo'],'Jatuh tempo') if values['jatuh_tempo'] else None
    if due is not None and due<day:
        raise IsianTidakValid('Jatuh tempo tidak boleh sebelum tanggal penyerahan dan faktur.')
    account=values['akun_piutang'];reference=values['referensi']
    if not persediaan.KODE_AKUN.fullmatch(account):raise IsianTidakValid('Pilih akun piutang pelanggan.')
    if len(reference)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in reference):
        raise IsianTidakValid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    items,total=sale_items(values['items'])
    # This is sale-value validation only. Combined sale+HPP journal limits, stock
    # conversion and account classification belong to the future locked snapshot.
    return dict(gudang=warehouse,pelanggan=customer,tanggal=day,jatuh_tempo=due,
                akun_piutang=account,referensi=reference,item=items,total=total)


def posted_parameters(values):
    """First release is one SKU and explicit due date; no hidden aging default."""
    result=parameters(values)
    if len(result['item'])!=POSTED_MAX_ITEMS:
        raise IsianTidakValid('Faktur Barang tahap ini memuat tepat satu barang dari satu gudang.')
    if result['jatuh_tempo'] is None:
        raise IsianTidakValid('Isi jatuh tempo agar piutang masuk daftar umur piutang.')
    return result


def _snapshot_args(ident,values):
    p=posted_parameters(values)
    # Send only sale inputs. SQL independently recomputes line value and HPP.
    items=[{k:row[k] for k in ITEM_FIELDS} for row in p['item']]
    return (ident,p['gudang'],p['pelanggan'],p['tanggal'],p['jatuh_tempo'],
            p['akun_piutang'],p['referensi'],Jsonb(items))


def preview(conn,ident,values):
    return conn.execute("""WITH x AS(SELECT lajur.snapshot_faktur_barang31(%s,%s,%s,%s,%s,%s,%s,%s) s)
        SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x""",
        _snapshot_args(ident,values)).fetchone()


def store(conn,ident,values):
    args=_snapshot_args(ident,values)
    key=stock.uuid(values['permintaan'],'identitas permintaan');fp=values['fingerprint']
    if not re.fullmatch(r'[0-9a-f]{64}',fp):
        raise IsianTidakValid('Hitung dampak terbaru sebelum menyimpan faktur barang.')
    return conn.execute('SELECT lajur.simpan_faktur_barang31(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (ident,key,fp,*args[1:])).fetchone()[0]


money=stock.money
text_number=stock.text_number
today=stock.today


def current_policy(conn):
    row=conn.execute('SELECT metode,tanggal FROM lajur.kebijakan_biaya_stok').fetchone()
    return dict(zip(('metode','tanggal'),row,strict=True)) if row else None


def receipt(conn,key,actor):
    return conn.execute('SELECT id FROM lajur.faktur_barang_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()


def source(conn,ident):
    row=conn.execute('SELECT id,nomor,gudang_id,pelanggan_id,tanggal,jatuh_tempo,akun_piutang,referensi,total,total_hpp,jurnal_id,snapshot,waktu FROM lajur.faktur_barang_stok WHERE id=%s',(ident,)).fetchone()
    return dict(zip(('id','nomor','gudang','pelanggan','tanggal','jatuh_tempo','akun_piutang','referensi','total','total_hpp','jurnal','snapshot','waktu'),row,strict=True)) if row else None


def choices(conn,kind,q='',selected=None,page=1):
    if len(q)>160 or not 1<=page<=100000:raise IsianTidakValid('Pencarian tidak valid.')
    if kind in ('gudang','barang'):return stock.choices(conn,kind,q,selected,page,for_sale=kind=='barang')
    if kind=='pelanggan':
        rows=conn.execute("""SELECT id,nama,aktif FROM lajur.kontak WHERE aktif AND 'pelanggan'=ANY(tipe)
          AND strpos(lower(nama),lower(%s))>0 ORDER BY lower(nama),id LIMIT 41 OFFSET %s""",(q,(page-1)*40)).fetchall()
        exact=conn.execute("SELECT id,nama,aktif FROM lajur.kontak WHERE id=%s AND 'pelanggan'=ANY(tipe)",(selected,)).fetchall() if selected else []
    elif kind in ('piutang','pendapatan'):
        # This mirrors the existing account classification for lookup only. The
        # definer snapshot checks the canonical helper and inventory exclusion.
        base="""WITH RECURSIVE family(kode) AS(SELECT '1200'::text UNION SELECT r.kode FROM lajur.rekening r JOIN family f ON f.kode=r.induk_kode WHERE r.kategori='aset')
          SELECT r.kode,r.nama,r.aktif FROM lajur.rekening r WHERE r.aktif
          AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)
          AND """
        rule="""r.kategori='pendapatan' AND r.saldo_normal='kredit'""" if kind=='pendapatan' else """r.kategori='aset' AND r.saldo_normal='debit' AND r.kode IN(SELECT kode FROM family)
          AND NOT EXISTS(SELECT FROM lajur.profil_persediaan s WHERE s.akun_persediaan=r.kode)
          AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok e WHERE e.akun_persediaan=r.kode)"""
        rows=conn.execute(base+rule+" AND(strpos(lower(r.kode),lower(%s))>0 OR strpos(lower(r.nama),lower(%s))>0) ORDER BY r.kode LIMIT 41 OFFSET %s",(q,q,(page-1)*40)).fetchall()
        exact=conn.execute('SELECT kode,nama,aktif FROM lajur.rekening WHERE kode=%s',(selected,)).fetchall() if selected else []
    else:raise IsianTidakValid('Jenis pilihan tidak tersedia.')
    def display(r):return dict(value=str(r[0]),label=(str(r[0])+' · ' if kind!='pelanggan' else '')+r[1]+(' · Diarsipkan' if not r[2] else ''))
    chosen={str(r[0]):display(r) for r in [*rows[:40],*exact]}
    return dict(items=list(chosen.values()),more=len(rows)>40,page=page)


def options(conn,values):
    def maybe(v):
        try:return stock.uuid(v,'pilihan') if v else None
        except IsianTidakValid:return None
    item=(values.get('items') or [{}])[0];product=maybe(item.get('produk'))
    return dict(gudang=choices(conn,'gudang',selected=maybe(values.get('gudang'))),
        pelanggan=choices(conn,'pelanggan',selected=maybe(values.get('pelanggan'))),
        barang=choices(conn,'barang',selected=[product] if product else []),
        piutang=choices(conn,'piutang',selected=values.get('akun_piutang') or None),
        pendapatan=choices(conn,'pendapatan',selected=item.get('pendapatan') or None))


# Financial source documents, not a promise of physical batch tracing.
SOURCE_ROUTES={'peralihan':'/manufaktur/konversi/pengaturan','awal':'/persediaan/saldo-awal','pembelian':'/pembelian/tagihan','transfer':'/persediaan/transfer','konversi':'/manufaktur/konversi'}


def source_url(source):
    origin=source.get('asal',{});module=origin.get('modul');base=SOURCE_ROUTES.get(module)
    if not base:return None
    if module=='peralihan':return base
    try:return base+'/'+str(stock.uuid(origin.get('dokumen_asal'),'sumber biaya'))
    except IsianTidakValid:return None
