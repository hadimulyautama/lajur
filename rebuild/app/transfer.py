"""Whole-balance physical transfers. Q/V are never accepted from a form."""
import re
from uuid import UUID
from . import saldo_awal as opening
money=opening.money
text_number=opening.text_number
today=opening.today
IsianTidakValid=opening.IsianTidakValid
FIELDS=('csrf','company','permintaan','asal','gudang_asal','gudang_tujuan','produk','tanggal','referensi','fingerprint')


def form_values(data):
    if set(data)-set((*FIELDS,'aksi')):raise IsianTidakValid('Isian formulir tidak dikenali. Jumlah dan nilai dihitung server.')
    values={}
    for name in FIELDS:
        parts=data.getlist(name)
        if len(parts)!=1 or not isinstance(parts[0],str):raise IsianTidakValid('Isian formulir tidak lengkap atau berulang.')
        values[name]=parts[0].strip()
    parts=data.getlist('aksi')
    if len(parts)>1 or any(not isinstance(v,str) for v in parts):raise IsianTidakValid('Aksi tidak valid.')
    values['aksi']=parts[0] if parts else 'simpan'
    return values


def parameters(values):
    original=opening.uuid(values['asal'],'sumber transfer') if values['asal'] else None
    source=opening.uuid(values['gudang_asal'],'gudang asal');target=opening.uuid(values['gudang_tujuan'],'gudang tujuan')
    product=opening.uuid(values['produk'],'barang milik perusahaan')
    if source==target:raise IsianTidakValid('Gudang tujuan harus berbeda dari gudang asal.')
    try:when=opening.day(values['tanggal'])
    except IsianTidakValid:raise IsianTidakValid('Gunakan tanggal transfer yang valid dalam format DD-MM-YYYY.') from None
    ref=values['referensi']
    if len(ref)>240 or any(ord(c)<32 or ord(c)==127 for c in ref):raise IsianTidakValid('Referensi maksimal 240 karakter tanpa karakter kontrol.')
    return original,source,target,product,when,ref


def preview(conn,ident,values):
    args=(ident,*parameters(values))
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_transfer(%s,%s,%s,%s,%s,%s,%s)s)x",args).fetchone()


def store(conn,ident,values):
    key=opening.uuid(values['permintaan'],'identitas permintaan')
    if not re.fullmatch('[0-9a-f]{64}',values['fingerprint']):raise IsianTidakValid('Periksa dampak terbaru sebelum menyimpan.')
    original,source,target,product,when,ref=parameters(values)
    return conn.execute('SELECT lajur.simpan_transfer(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
      (ident,original,key,values['fingerprint'],source,target,product,when,ref)).fetchone()[0]


def source(conn,ident):
    row=conn.execute('''SELECT id,asal_id,jenis,nomor,ordinal,gudang_asal_id,gudang_tujuan_id,produk_id,tanggal,referensi,
      jumlah_dasar,nilai,akun_persediaan,permintaan_id,pengguna_id,payload,snapshot,waktu,
      (SELECT z.id FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id))
      FROM lajur.transfer_stok h WHERE id=%s''',(ident,)).fetchone()
    return dict(zip(('id','asal','jenis','nomor','ordinal','gudang_asal','gudang_tujuan','produk','tanggal','referensi',
      'jumlah','nilai','akun','permintaan','pengguna','payload','snapshot','waktu','pembatalan'),row,strict=True)) if row else None


def source_values(row,key,company,csrf):
    return dict(csrf=csrf,company=str(company),permintaan=str(key),asal=str(row['id']),gudang_asal=str(row['gudang_asal']),
      gudang_tujuan=str(row['gudang_tujuan']),produk=str(row['produk']),tanggal=row['tanggal'].strftime('%d-%m-%Y'),referensi='',fingerprint='')


def options(conn,values):
    def selected(key):
        try:return UUID(values.get(key,''))
        except (ValueError,TypeError):return None
    return dict(gudang_asal=opening.choices(conn,'gudang',selected=selected('gudang_asal')),
      gudang_tujuan=opening.choices(conn,'gudang',selected=selected('gudang_tujuan')),
      barang=opening.choices(conn,'barang',selected=[selected('produk')] if selected('produk') else []))



def integrity(conn,cutoff):
    # No NULL-journal shortcut: only these proven physical pairs are exempt from GL.
    return conn.execute("""WITH pairs AS(SELECT dokumen_id,produk_id,akun_persediaan,count(*) n,count(DISTINCT gudang_id) warehouses,
      sum(perubahan_jumlah) q,sum(perubahan_nilai) v,min(perubahan_jumlah) minq,max(perubahan_jumlah) maxq,
      min(perubahan_nilai) minv,max(perubahan_nilai) maxv,bool_and(jurnal_id IS NULL) nojournal
      FROM lajur.peristiwa_stok WHERE tanggal<=%s AND jenis IN('transfer_keluar','transfer_masuk','transfer_balik_keluar','transfer_balik_masuk')
      GROUP BY dokumen_id,produk_id,akun_persediaan)
      SELECT count(*) FROM lajur.transfer_stok h LEFT JOIN pairs p ON(p.dokumen_id,p.produk_id,p.akun_persediaan)=(h.id,h.produk_id,h.akun_persediaan)
      WHERE h.tanggal<=%s AND(p.n,p.warehouses,p.q,p.v,p.minq,p.maxq,p.minv,p.maxv,p.nojournal)
      IS DISTINCT FROM(2::bigint,2::bigint,0::numeric,0::numeric,-h.jumlah_dasar,h.jumlah_dasar,-h.nilai,h.nilai,true)""",(cutoff,cutoff)).fetchone()[0]
