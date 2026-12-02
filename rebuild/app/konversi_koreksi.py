"""Conversion lifecycle: strict forms, immutable source and exact SQL contracts."""
from decimal import Decimal
from uuid import uuid4
import re
import psycopg
from psycopg.types.json import Jsonb
from starlette.datastructures import FormData
from . import konversi_produk as conversion,konversi_samping as outputs
from .tampilan_tanggal import tanggal_tampil
Invalid=conversion.Invalid
BASE=conversion.BASE

def form_values(data):
    source=conversion.scalar(data,'sumber');kind=conversion.scalar(data,'jenis')
    if kind not in ('ubah','hapus'):raise Invalid('Tindakan tidak dikenali.')
    values=conversion.form_values(FormData([(k,v) for k,v in data.multi_items() if k not in ('sumber','jenis')]))
    values.update(sumber=source,jenis=kind)
    return values

def values_from(row,key,company,csrf,kind):
    raw=row['payload'];snapshot=row['snapshot']
    return dict(csrf=csrf,company=str(company),permintaan=str(key),fingerprint='',sumber=str(row['id']),jenis=kind,
        gudang=str(row['gudang']),tanggal=tanggal_tampil(row['tanggal']),produk=str(row['produk']),revisi_formula=str(row['revisi']),
        jumlah_hasil=str(raw['jumlah']),satuan_hasil=raw['satuan'],referensi=row['referensi'],
        bahan=[dict(r) for r in raw['bahan']],biaya=[dict(akun=r['akun'],nilai=format(Decimal(r['nilai'])/100,'f')) for r in raw['biaya']],
        samping=[dict(produk=r['produk'],satuan=r['satuan'],jumlah=r['jumlah'],nilai=format(Decimal(r['nilai'])/100,'f')) for r in raw.get('samping',[])],
        kontrak=outputs.CONTRACT,dasar_alokasi=raw.get('dasar',''),
        label_produk=snapshot['formula']['sku']+' · '+snapshot['formula']['nama'],label_gudang=snapshot['gudang']['kode']+' · '+snapshot['gudang']['nama'])

def parameters(values,row):
    # Header fields are present for form recovery but never permit changing the
    # effective warehouse/date/product/formula through this correction contract.
    fixed=(str(row['gudang']),tanggal_tampil(row['tanggal']),str(row['produk']),str(row['revisi']))
    if tuple(values[k] for k in ('gudang','tanggal','produk','revisi_formula'))!=fixed:raise Invalid('Gudang, tanggal, produk utama dan versi formula asal tetap pada koreksi ini.')
    if values['jenis']=='hapus':return {}
    _,_,_,_,reference,qty,unit,ingredients,costs=conversion.parameters(values)
    sides,basis=outputs.output_parameters(values)
    return dict(jumlah=qty,satuan=unit,bahan=ingredients,biaya=costs,samping=sides,dasar=basis,referensi=reference)

def source_for(conn,values):
    source=conversion.stock.uuid(values['sumber'],'konversi asal');row=conversion.source(conn,source)
    if not row:raise psycopg.errors.NoDataFound('Konversi tidak tersedia.')
    # Jsonb encodes numeric quantities as numbers, preserving exact Decimal.
    return source,row

def preview(conn,ident,values):
    source,row=source_for(conn,values);body=parameters(values,row)
    return conn.execute("WITH x AS MATERIALIZED(SELECT lajur.snapshot_aksi_konversi33(%s,%s,%s,%s)s) SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM x",(ident,source,values['jenis'],Jsonb(body))).fetchone()

def store(conn,ident,values):
    source,row=source_for(conn,values);body=parameters(values,row)
    key=conversion.stock.uuid(values['permintaan'],'identitas permintaan');fp=values['fingerprint']
    if not re.fullmatch(r'[0-9a-f]{64}',fp):raise Invalid('Periksa dampak terbaru sebelum menyimpan.')
    return conn.execute('SELECT lajur.simpan_aksi_konversi33(%s,%s,%s,%s,%s,%s)',(ident,source,key,fp,values['jenis'],Jsonb(body))).fetchone()[0]

def receipt(conn,key,actor):
    return conn.execute('SELECT asal_id,pengganti_id,jenis FROM lajur.koreksi_konversi_produk WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()

def operation(conn,ident):
    return conn.execute('SELECT asal_id FROM lajur.koreksi_konversi_produk WHERE id=%s',(ident,)).fetchone()

def state(conn,row):
    op=conn.execute('SELECT id,jenis,pengganti_id,jurnal_id,waktu FROM lajur.koreksi_konversi_produk WHERE asal_id=%s',(row['id'],)).fetchone()
    parent=conn.execute('SELECT k.id,k.asal_id,k.jurnal_id,k.waktu,s.nomor FROM lajur.koreksi_konversi_produk k JOIN lajur.konversi_produk s ON(s.perusahaan_id,s.id)=(k.perusahaan_id,k.asal_id) WHERE k.pengganti_id=%s',(row['id'],)).fetchone()
    result=dict(status='Tercatat',op=op,parent=parent,reason='',edit_reason='')
    if op:result['status']='Dikoreksi' if op[1]=='ubah' else 'Dihapus';return result
    try:
        with conn.transaction():conn.execute('SELECT lajur.snapshot_aksi_konversi33(%s,%s,%s,%s)',(uuid4(),row['id'],'hapus',Jsonb({}))).fetchone()
    except psycopg.Error as exc:
        if exc.sqlstate in ('22023','P0003','23514'):result['reason']=exc.diag.message_primary or 'Konversi belum dapat diubah/dihapus.'
        else:raise
    current=conn.execute('SELECT revisi FROM lajur.produk_manufaktur WHERE produk_id=%s',(row['produk'],)).fetchone()
    if current!=(row['revisi'],):result['edit_reason']='Formula telah berubah sejak konversi ini dicatat. Ubah dengan versi formula berbeda belum tersedia; Hapus tetap diperiksa terpisah.'
    return result
