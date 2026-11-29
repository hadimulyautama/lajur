"""Physical transfer adapters. Server owns valuation; legacy24 wire shapes remain valid."""
import re
from decimal import Decimal
from uuid import UUID
from . import saldo_awal as opening,transfer_gate as gate
money=opening.money
text_number=opening.text_number
today=opening.today
IsianTidakValid=opening.IsianTidakValid
FIELDS=('csrf','company','permintaan','asal','gudang_asal','gudang_tujuan','produk','tanggal','referensi','fingerprint')
PARTIAL_FIELDS=(*FIELDS,'mode','jumlah')
CORRECTION_FIELDS=('csrf','company','permintaan','sumber','mode','jumlah','referensi','fingerprint')


def _form(data,fields):
    if set(data)-set((*fields,'aksi')):raise IsianTidakValid('Isian formulir tidak dikenali. Nilai persediaan dihitung server.')
    values={}
    for name in fields:
        parts=data.getlist(name)
        if len(parts)!=1 or not isinstance(parts[0],str):raise IsianTidakValid('Isian formulir tidak lengkap atau berulang.')
        values[name]=parts[0].strip()
    parts=data.getlist('aksi')
    if len(parts)>1 or any(not isinstance(v,str) for v in parts):raise IsianTidakValid('Aksi tidak valid.')
    values['aksi']=parts[0] if parts else 'simpan'
    return values


def form_values(data):
    modern='mode' in data or 'jumlah' in data
    result=_form(data,PARTIAL_FIELDS if modern else FIELDS);result['kontrak']=25 if modern else 24
    if modern and result['asal']:raise IsianTidakValid('Hapus memakai jumlah dan nilai asli, bukan isian Sebagian.')
    return result


def correction_form_values(data):
    values=_form(data,CORRECTION_FIELDS);values['kontrak']=25;return values


def reference(value):
    if len(value)>240 or any(ord(c)<32 or ord(c)==127 for c in value):raise IsianTidakValid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    return value


def request_quantity(values):
    mode=values.get('mode','seluruh');raw=values.get('jumlah','')
    if mode=='seluruh':
        if raw:raise IsianTidakValid('Kosongkan jumlah untuk Seluruh saldo atau pilih Sebagian.')
        return mode,None
    if mode!='sebagian':raise IsianTidakValid('Pilih Seluruh saldo atau Sebagian.')
    if len(raw)>60 or not re.fullmatch(r'[0-9]+(?:[.,][0-9]{1,6})?',raw):
        raise IsianTidakValid('Jumlah harus positif, tanpa pemisah ribuan dan maksimal enam desimal.')
    amount=Decimal(raw.replace(',','.'))
    if amount<=0:raise IsianTidakValid('Jumlah harus lebih dari nol.')
    return mode,amount


def parameters(values):
    original=opening.uuid(values['asal'],'sumber transfer') if values['asal'] else None
    source=opening.uuid(values['gudang_asal'],'gudang asal');target=opening.uuid(values['gudang_tujuan'],'gudang tujuan')
    product=opening.uuid(values['produk'],'barang milik perusahaan')
    if source==target:raise IsianTidakValid('Gudang tujuan harus berbeda dari gudang asal.')
    try:when=opening.day(values['tanggal'])
    except IsianTidakValid:raise IsianTidakValid('Gunakan tanggal transfer yang valid dalam format DD-MM-YYYY.') from None
    return original,source,target,product,when,reference(values['referensi'])


def _require_partial(conn):
    if not gate.partial_installed(conn):raise IsianTidakValid('Transfer sebagian dan koreksi sedang disiapkan. Buka kembali halaman setelah tersedia.')


def preview(conn,ident,values):
    original,source,target,product,when,ref=parameters(values)
    if values.get('kontrak',24)==25:
        mode,qty=request_quantity(values);_require_partial(conn)
        if original:raise IsianTidakValid('Hapus tidak menerima jumlah pengganti.')
        return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_transfer_sebagian(%s,%s,%s,%s,%s,%s,%s,%s)s)x",(ident,source,target,product,when,ref,mode,qty)).fetchone()
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_transfer(%s,%s,%s,%s,%s,%s,%s)s)x",(ident,original,source,target,product,when,ref)).fetchone()


def _request(values):
    key=opening.uuid(values['permintaan'],'identitas permintaan')
    if not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):raise IsianTidakValid('Periksa dampak terbaru sebelum menyimpan.')
    return key


def store(conn,ident,values):
    key=_request(values);original,source,target,product,when,ref=parameters(values)
    if values.get('kontrak',24)==25:
        mode,qty=request_quantity(values);_require_partial(conn)
        if original:raise IsianTidakValid('Koreksi dan Hapus memakai tindakan tersendiri.')
        return conn.execute('SELECT lajur.simpan_transfer_sebagian(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(ident,key,values['fingerprint'],source,target,product,when,ref,mode,qty)).fetchone()[0]
    return conn.execute('SELECT lajur.simpan_transfer(%s,%s,%s,%s,%s,%s,%s,%s,%s)',(ident,original,key,values['fingerprint'],source,target,product,when,ref)).fetchone()[0]


def preview_correction(conn,ident,values):
    source=opening.uuid(values['sumber'],'sumber koreksi');mode,qty=request_quantity(values);ref=reference(values['referensi']);_require_partial(conn)
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_transfer(%s,%s,%s,%s,%s)s)x",(ident,source,mode,qty,ref)).fetchone()


def store_correction(conn,ident,values):
    key=_request(values);source=opening.uuid(values['sumber'],'sumber koreksi');mode,qty=request_quantity(values);ref=reference(values['referensi']);_require_partial(conn)
    return conn.execute('SELECT lajur.simpan_koreksi_transfer(%s,%s,%s,%s,%s,%s,%s)',(ident,source,key,values['fingerprint'],mode,qty,ref)).fetchone()[0]


def source(conn,ident):
    row=conn.execute('''SELECT id,asal_id,jenis,nomor,ordinal,gudang_asal_id,gudang_tujuan_id,produk_id,tanggal,referensi,
      jumlah_dasar,nilai,akun_persediaan,permintaan_id,pengguna_id,payload,snapshot,waktu,
      (SELECT z.id FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id))
      FROM lajur.transfer_stok h WHERE id=%s''',(ident,)).fetchone()
    return dict(zip(('id','asal','jenis','nomor','ordinal','gudang_asal','gudang_tujuan','produk','tanggal','referensi',
      'jumlah','nilai','akun','permintaan','pengguna','payload','snapshot','waktu','pembatalan'),row,strict=True)) if row else None


def correction_links(conn,ident):
    links=dict(incoming=None,outgoing=None,inverse=None)
    if not gate.partial_installed(conn):return links
    rows=conn.execute('SELECT id,asal_id,pembalik_id,pengganti_id,waktu,snapshot FROM lajur.koreksi_transfer_stok WHERE %s IN(asal_id,pembalik_id,pengganti_id)',(ident,)).fetchall()
    for row in rows:
        record=dict(zip(('id','asal','pembalik','pengganti','waktu','snapshot'),row,strict=True))
        for key,index in (('incoming',3),('outgoing',1),('inverse',2)):
            if row[index]==ident:links[key]=record
    return links


def request_result(conn,key,actor):
    row=conn.execute('SELECT coalesce(asal_id,id) FROM lajur.transfer_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
    if not row and gate.partial_installed(conn):row=conn.execute('SELECT pengganti_id FROM lajur.koreksi_transfer_stok WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
    return row[0] if row else None


def source_values(row,key,company,csrf):
    return dict(csrf=csrf,company=str(company),permintaan=str(key),asal=str(row['id']),gudang_asal=str(row['gudang_asal']),
      gudang_tujuan=str(row['gudang_tujuan']),produk=str(row['produk']),tanggal=row['tanggal'].strftime('%d-%m-%Y'),referensi='',fingerprint='',kontrak=24)


def correction_values(row,key,company,csrf):
    snap=row['snapshot'];mode=snap.get('mode','seluruh')
    return dict(csrf=csrf,company=str(company),permintaan=str(key),sumber=str(row['id']),mode=mode,
      jumlah=snap.get('jumlah_diminta') or '',referensi=row['referensi'],fingerprint='',kontrak=25)


def options(conn,values):
    def selected(key):
        try:return UUID(values.get(key,''))
        except (ValueError,TypeError):return None
    return dict(gudang_asal=opening.choices(conn,'gudang',selected=selected('gudang_asal')),
      gudang_tujuan=opening.choices(conn,'gudang',selected=selected('gudang_tujuan')),
      barang=opening.choices(conn,'barang',selected=[selected('produk')] if selected('produk') else []))


def integrity(conn,cutoff):
    return conn.execute("""WITH pairs AS(SELECT dokumen_id,produk_id,akun_persediaan,count(*) n,count(DISTINCT gudang_id) warehouses,
      sum(perubahan_jumlah) q,sum(perubahan_nilai) v,min(perubahan_jumlah) minq,max(perubahan_jumlah) maxq,
      min(perubahan_nilai) minv,max(perubahan_nilai) maxv,bool_and(jurnal_id IS NULL) nojournal
      FROM lajur.peristiwa_stok WHERE tanggal<=%s AND jenis IN('transfer_keluar','transfer_masuk','transfer_balik_keluar','transfer_balik_masuk')
      GROUP BY dokumen_id,produk_id,akun_persediaan)
      SELECT count(*) FROM lajur.transfer_stok h LEFT JOIN pairs p ON(p.dokumen_id,p.produk_id,p.akun_persediaan)=(h.id,h.produk_id,h.akun_persediaan)
      WHERE h.tanggal<=%s AND(p.n,p.warehouses,p.q,p.v,p.minq,p.maxq,p.minv,p.maxv,p.nojournal)
      IS DISTINCT FROM(2::bigint,2::bigint,0::numeric,0::numeric,-h.jumlah_dasar,h.jumlah_dasar,-h.nilai,h.nilai,true)""",(cutoff,cutoff)).fetchone()[0]
