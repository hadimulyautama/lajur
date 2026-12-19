"""Goods received-and-invoiced purchases. Server owns posting, stock and AP."""
from . import saldo_awal as stock,persediaan
from .isian_persediaan import baca_form
IsianTidakValid=stock.IsianTidakValid
MAX_ITEMS=stock.MAX_ITEMS
FIELDS=('csrf','company','permintaan','asal','gudang','pemasok','tanggal','tanggal_faktur','jatuh_tempo','nomor_faktur','akun_utang','referensi','fingerprint')
ITEM_FIELDS=stock.ITEM_FIELDS
PPN_FIELDS=('mode_pajak','pajak_id','kredit_ppn')
PPN_ITEM_FIELDS=(*ITEM_FIELDS,*PPN_FIELDS)
MAX_FORM_FIELDS=160
CORRECTION_FIELDS=('csrf','company','permintaan','sumber','referensi','fingerprint')
money=stock.money
text_number=stock.text_number
today=stock.today


def form_values(data):
    values=_form(data,FIELDS,preserve_raw=('nomor_faktur',))
    if values['asal']:raise IsianTidakValid('Gunakan Ubah dari detail untuk koreksi pembelian.')
    return values


def _form(data,header,**kwargs):
    # Tax controls are optional as a complete aligned group. Legacy four-field
    # requests keep their canonical payload; no silent authority/amount extras.
    fields=PPN_ITEM_FIELDS if any(name in data for name in PPN_FIELDS) else ITEM_FIELDS
    return baca_form(data,header,fields,MAX_ITEMS,IsianTidakValid,**kwargs)


def item_parameters(rows):
    base=stock.item_parameters(rows);result=[]
    for index,(raw,item)in enumerate(zip(rows,base,strict=True),1):
        mode=raw.get('mode_pajak','tanpa_pajak')
        if mode=='tanpa_pajak':
            if raw.get('pajak_id','') or raw.get('kredit_ppn',''):
                raise IsianTidakValid(f'Barang {index}: kosongkan pengaturan PPN pada item tanpa pajak.')
        elif mode in ('termasuk','belum_termasuk'):
            root=stock.uuid(raw.get('pajak_id',''),'katalog PPN pembelian')
            treatment=raw.get('kredit_ppn','')
            if treatment not in ('masukan','persediaan'):
                raise IsianTidakValid(f'Barang {index}: pilih PPN Masukan atau PPN menambah nilai persediaan.')
            item.update(mode_pajak=mode,pajak_id=str(root),kredit_ppn=treatment)
        else:raise IsianTidakValid(f'Barang {index}: pilih perlakuan PPN yang tersedia.')
        result.append(item)
    return result


def has_vat(items):return any('mode_pajak'in item for item in items)


def _vat_ready(conn,items):
    if not has_vat(items):return
    from . import pembelian_ppn60_gate as gate
    if not gate.configured()or not gate.ready(conn):
        raise IsianTidakValid('PPN Tagihan Pembelian belum aktif atau belum siap. Isian tetap tersimpan di formulir.')


def _day(value,label):
    try:return stock.day(value)
    except IsianTidakValid:raise IsianTidakValid(label+' harus berupa tanggal DD-MM-YYYY yang valid.') from None


def parameters(values):
    original=stock.uuid(values['asal'],'sumber koreksi') if values['asal'] else None
    warehouse=stock.uuid(values['gudang'],'gudang');supplier=stock.uuid(values['pemasok'],'pemasok')
    when=_day(values['tanggal'],'Tanggal transaksi');invoice=_day(values['tanggal_faktur'],'Tanggal faktur pemasok')
    due=_day(values['jatuh_tempo'],'Jatuh tempo') if values['jatuh_tempo'] else None
    items=item_parameters(values['items'])
    if has_vat(items)and invoice!=when:
        raise IsianTidakValid('Barang dan faktur bertanggal berbeda. Alur penerimaan barang dan penagihan terpisah dengan PPN belum tersedia; transaksi belum disimpan.')
    if has_vat(items)and not values['referensi']:
        raise IsianTidakValid('Isi referensi/bukti PPN Pembelian.')
    if invoice>when:raise IsianTidakValid('Tahap ini hanya untuk tagihan yang sudah tersedia saat barang diterima; tanggal faktur tidak boleh sesudah tanggal transaksi.')
    if due is not None and due<invoice:raise IsianTidakValid('Jatuh tempo tidak boleh sebelum tanggal faktur pemasok.')
    number=values['nomor_faktur'];ref=values['referensi'];account=values['akun_utang']
    if not number.strip() or len(number)>120 or any(ord(c)<32 or 127<=ord(c)<=159 for c in number):raise IsianTidakValid('Isi nomor faktur pemasok maksimal120 karakter tanpa karakter kontrol.')
    if len(ref)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in ref):raise IsianTidakValid('Referensi maksimal240 karakter tanpa karakter kontrol.')
    if not persediaan.KODE_AKUN.fullmatch(account):raise IsianTidakValid('Pilih akun utang pemasok secara eksplisit.')
    # Reuse item/quantity/total-value boundaries, never opening account/posting policy.
    return original,warehouse,supplier,when,invoice,due,number,account,ref,items


def correction_form_values(data):
    return _form(data,CORRECTION_FIELDS)


def deletion_form_values(data):
    return baca_form(data,CORRECTION_FIELDS,(),0,IsianTidakValid)


def _reference(value):
    if len(value)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in value):raise IsianTidakValid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    return value


def correction_parameters(values):
    return stock.uuid(values['sumber'],'sumber koreksi'),_reference(values['referensi']),item_parameters(values['items'])


def _request(values):
    import re
    key=stock.uuid(values['permintaan'],'identitas permintaan')
    if not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):raise IsianTidakValid('Periksa dampak terbaru sebelum Simpan.')
    return key


def preview(conn,ident,values):
    from psycopg.types.json import Jsonb
    original,warehouse,supplier,when,invoice,due,number,account,ref,items=parameters(values)
    if original:raise IsianTidakValid('Koreksi memakai tindakan tersendiri.')
    _vat_ready(conn,items)
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)s)x",(ident,warehouse,supplier,when,invoice,due,number,account,ref,Jsonb(items))).fetchone()


def store(conn,ident,values):
    from psycopg.types.json import Jsonb
    key=_request(values)
    original,warehouse,supplier,when,invoice,due,number,account,ref,items=parameters(values)
    if original:raise IsianTidakValid('Koreksi memakai tindakan tersendiri.')
    _vat_ready(conn,items)
    return conn.execute('SELECT lajur.simpan_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(ident,key,values['fingerprint'],warehouse,supplier,when,invoice,due,number,account,ref,Jsonb(items))).fetchone()[0]


def preview_correction(conn,ident,values):
    from psycopg.types.json import Jsonb
    source,ref,items=correction_parameters(values)
    _vat_ready(conn,items)
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_pembelian_barang(%s,%s,%s,%s)s)x",(ident,source,ref,Jsonb(items))).fetchone()


def store_correction(conn,ident,values):
    from psycopg.types.json import Jsonb
    key=_request(values);source,ref,items=correction_parameters(values)
    _vat_ready(conn,items)
    return conn.execute('SELECT lajur.simpan_koreksi_pembelian_barang(%s,%s,%s,%s,%s,%s)',(ident,source,key,values['fingerprint'],ref,Jsonb(items))).fetchone()[0]


def preview_deletion(conn,ident,values):
    source=stock.uuid(values['sumber'],'sumber penghapusan');ref=_reference(values['referensi'])
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_hapus_pembelian_barang(%s,%s,%s)s)x",(ident,source,ref)).fetchone()


def store_deletion(conn,ident,values):
    key=_request(values);source=stock.uuid(values['sumber'],'sumber penghapusan');ref=_reference(values['referensi'])
    return conn.execute('SELECT lajur.simpan_hapus_pembelian_barang(%s,%s,%s,%s,%s)',(ident,source,key,values['fingerprint'],ref)).fetchone()[0]


def source(conn,ident):
    row=conn.execute('''SELECT h.id,h.akar_id,h.asal_id,h.jenis,h.versi,h.nomor,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,
      h.nomor_faktur,h.akun_utang,h.referensi,h.total,h.jurnal_id,h.permintaan_id,h.pengguna_id,h.snapshot,h.waktu,
      (SELECT z.id FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id)),
      (SELECT k.pengganti_id FROM lajur.koreksi_pembelian_barang_stok k WHERE(k.perusahaan_id,k.asal_id)=(h.perusahaan_id,h.id))
      FROM lajur.pembelian_barang_stok h WHERE h.id=%s''',(ident,)).fetchone()
    return dict(zip(('id','akar','asal','jenis','versi','nomor','gudang','pemasok','tanggal','tanggal_faktur','jatuh_tempo','nomor_faktur','akun_utang','referensi','total','jurnal','permintaan','pengguna','snapshot','waktu','pembalik','pengganti'),row)) if row else None


def values_from(row,key,company,csrf,*,correction=False,duplicate=False):
    from decimal import Decimal
    from .tampilan_tanggal import tanggal_tampil
    values=dict(csrf=csrf,company=str(company),permintaan=str(key),fingerprint='',referensi=row['referensi'])
    if correction:values['sumber']=str(row['id'])
    else:values.update(asal='',gudang=str(row['gudang']),pemasok=str(row['pemasok']),tanggal='' if duplicate else tanggal_tampil(row['tanggal']),
        tanggal_faktur='' if duplicate else tanggal_tampil(row['tanggal_faktur']),jatuh_tempo='' if duplicate else tanggal_tampil(row['jatuh_tempo']) if row['jatuh_tempo'] else '',
        nomor_faktur='' if duplicate else row['nomor_faktur'],akun_utang=row['akun_utang'])
    values['items']=[dict(produk=i['produk'],satuan=i['satuan'],jumlah=i['jumlah'],nilai=format(Decimal(i.get('nilai_input',i['nilai']))/100,'f'),mode_pajak=i.get('mode_pajak','tanpa_pajak'),pajak_id=i.get('pajak_id',''),kredit_ppn=i.get('kredit_ppn','')) for i in row['snapshot']['item']]
    return values


def choices(conn,kind,q='',selected=None,page=1,*,tax_day=None):
    if kind in ('gudang','barang'):return stock.choices(conn,kind,q,selected,page)
    if kind=='pajak':return tax_choices(conn,q,selected,page,day=tax_day)
    if kind not in ('pemasok','utang') or len(q)>160 or not 1<=page<=100000:raise IsianTidakValid('Pencarian tidak valid.')
    if kind=='pemasok':
        rows=conn.execute("""SELECT id,nama,aktif FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe) AND strpos(lower(nama),lower(%s))>0 ORDER BY lower(nama),id LIMIT 41 OFFSET %s""",(q,(page-1)*40)).fetchall()
        exact=conn.execute("SELECT id,nama,aktif FROM lajur.kontak WHERE id=%s AND 'pemasok'=ANY(tipe)",(selected,)).fetchall() if selected else []
        def display(r):return dict(value=str(r[0]),label=r[1]+(' · Diarsipkan' if not r[2] else ''))
    else:
        rows=conn.execute("""SELECT r.kode,r.nama,r.aktif FROM lajur.rekening r WHERE r.aktif AND r.kategori='liabilitas' AND r.saldo_normal='kredit'
          AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)
          AND(strpos(lower(r.kode),lower(%s))>0 OR strpos(lower(r.nama),lower(%s))>0) ORDER BY r.kode LIMIT 41 OFFSET %s""",(q,q,(page-1)*40)).fetchall()
        exact=conn.execute('SELECT kode,nama,aktif FROM lajur.rekening WHERE kode=%s',(selected,)).fetchall() if selected else []
        def display(r):return dict(value=r[0],label=r[0]+' · '+r[1]+(' · Diarsipkan' if not r[2] else ''))
    chosen={str(r[0]):display(r) for r in rows[:40]}
    for r in exact:chosen[str(r[0])]=display(r)
    return dict(items=list(chosen.values()),page=page,more=len(rows)>40)


def tax_choices(conn,q='',selected=None,page=1,*,day=None):
    if len(q)>160 or not 1<=page<=100000:raise IsianTidakValid('Pencarian pajak tidak valid.')
    ids=list(selected)if isinstance(selected,(list,tuple))else[selected]if selected else[]
    rows=conn.execute("SELECT id,kode,nama,aktif FROM lajur.pajak WHERE arah='beli'AND aktif AND(strpos(lower(kode),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0)ORDER BY kode,id LIMIT 41 OFFSET %s",(q,q,(page-1)*40)).fetchall()
    exact=conn.execute("SELECT id,kode,nama,aktif FROM lajur.pajak WHERE arah='beli'AND id=ANY(%s::uuid[])",(ids,)).fetchall()if ids else[]
    chosen={str(r[0]):r for r in [*rows[:40],*exact]}
    from . import pajak_pasangan as pair
    # One explicit family, no pairing from codes, names or equal amounts.
    model,valid=pair.consumer_model(conn,day)
    def caption(r):
        if model and r[0]==model['beli_id']:
            from .pajak_pasangan_tampilan import label
            return model['nama']+' '+(label(valid)if valid else'· periksa tanggal faktur')+(' · Diarsipkan'if not r[3]else'')
        return r[1]+' · '+r[2]+(' · Diarsipkan'if not r[3]else'')
    return dict(items=[dict(value=str(r[0]),label=caption(r))for r in chosen.values()],page=page,more=len(rows)>40)


def options(conn,values):
    def maybe(value):
        try:return stock.uuid(value,'pilihan') if value else None
        except IsianTidakValid:return None
    products=[pid for row in values.get('items',[]) if(pid:=maybe(row.get('produk',''))) is not None]
    from . import pembelian_ppn60_gate as gate
    roots=[pid for row in values.get('items',[])if(pid:=maybe(row.get('pajak_id','')))is not None]
    return dict(ppn_siap=gate.configured()and gate.ready(conn),pajak=choices(conn,'pajak',selected=roots,tax_day=values.get('tanggal_faktur','')),gudang=choices(conn,'gudang',selected=maybe(values.get('gudang',''))),pemasok=choices(conn,'pemasok',selected=maybe(values.get('pemasok',''))),
        utang=choices(conn,'utang',selected=values.get('akun_utang') or None),barang=choices(conn,'barang',selected=products))
