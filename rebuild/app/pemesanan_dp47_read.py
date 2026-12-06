"""Order DP reads for the complete sales package; no legacy adoption or writes.

Whole-order totals come from effective typed events. The 40-row fund picker is
never summed as if it were the entire order or mistaken for all-version history.
"""
from decimal import Decimal
from uuid import UUID
from . import penjualan47_api as api,list_paging as paging
from .penjualan_kontrak47 import Invalid


def _id(value):
    try:return UUID(str(value))
    except(ValueError,TypeError,AttributeError):raise Invalid('pesanan','Identitas pesanan tidak sah.')from None


def _minor(value):
    value=Decimal(str(value or 0))
    if not value.is_finite()or value!=value.to_integral_value()or value<0:raise ValueError('Rekonsiliasi sumber DP belum sesuai.')
    return int(value)


def summary(conn,order):
    ident=_id(order)
    row=conn.execute("""WITH modern AS(
      SELECT r.neto_minor,r.ppn_minor,r.total_minor FROM lajur.penerimaan_penjualan47 r
      JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
      WHERE r.pesanan_id=%s AND r.tujuan='uang_muka'AND e.jenis='uang_muka'AND e.aksi NOT IN('hapus','balik')
      AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)),
     old AS(SELECT e.jumlah_minor FROM lajur.dp_pemesanan45 h JOIN lajur.versi_dp_pemesanan45 e ON(e.perusahaan_id,e.akar_id)=(h.perusahaan_id,h.id)
      WHERE h.pesanan_id=%s AND e.aksi<>'hapus'AND NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)),
     current_alloc AS(SELECT a.total_minor FROM lajur.alokasi_dp_penjualan47 a JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(a.perusahaan_id,a.sumber_dana_id)
      JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
      WHERE f.pesanan_id=%s AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)),
     current_refund AS(SELECT a.total_minor FROM lajur.refund_penjualan47 a JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(a.perusahaan_id,a.sumber_dana_id)
      JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
      WHERE f.pesanan_id=%s AND e.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi))
     SELECT coalesce((SELECT sum(neto_minor::numeric)FROM modern),0)+coalesce((SELECT sum(jumlah_minor::numeric)FROM old),0),
      coalesce((SELECT sum(ppn_minor::numeric)FROM modern),0),
      coalesce((SELECT sum(total_minor::numeric)FROM modern),0)+coalesce((SELECT sum(jumlah_minor::numeric)FROM old),0),
      coalesce((SELECT sum(total_minor::numeric)FROM current_alloc),0),coalesce((SELECT sum(total_minor::numeric)FROM current_refund),0)
    """,(ident,ident,ident,ident)).fetchone()
    value={key:_minor(amount)for key,amount in zip(('neto_minor','ppn_minor','diterima_minor','dialokasikan_minor','direfund_minor'),row,strict=True)}
    if value['neto_minor']+value['ppn_minor']!=value['diterima_minor']:raise ValueError('Komponen DP belum sesuai jumlah diterima.')
    value['tersedia_minor']=_minor(value['diterima_minor']-value['dialokasikan_minor']-value['direfund_minor'])
    return value


def funds(conn,order,page=1):
    values=api.request(conn,'daftar_dana_pesanan53',dict(order=_id(order),page=page,limit=40))
    return dict(items=values[:40],more=len(values)>40,page=page)


def history(conn,order,page=1):
    ident=_id(order)
    rows=conn.execute("""WITH events AS(
      SELECT '47'::text mesin,'uang_muka'::text jenis,e.akar_id,e.id,e.revisi,e.aksi,e.tanggal,e.waktu,e.pengguna_id,
       r.nomor,a.total_minor,a.referensi,a.akun_kas,
       NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)efektif,
       NULL::text sumber_nomor,NULL::uuid sumber_akar,NULL::text sumber_mesin
      FROM lajur.penerimaan_penjualan47 a JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
       JOIN lajur.akar_penjualan47 r ON(r.perusahaan_id,r.id)=(e.perusahaan_id,e.akar_id)
      WHERE a.pesanan_id=%s AND a.tujuan='uang_muka'AND e.jenis='uang_muka'
      UNION ALL SELECT '45','uang_muka',h.id,e.id,e.revisi,e.aksi,e.tanggal,e.waktu,e.pengguna_id,h.nomor,e.jumlah_minor,e.referensi,e.akun_kas,
       NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi),NULL,NULL,NULL
      FROM lajur.dp_pemesanan45 h JOIN lajur.versi_dp_pemesanan45 e ON(e.perusahaan_id,e.akar_id)=(h.perusahaan_id,h.id)WHERE h.pesanan_id=%s
      UNION ALL SELECT '47','alokasi',e.akar_id,e.id,e.revisi,e.aksi,e.tanggal,e.waktu,e.pengguna_id,r.nomor,a.total_minor,
       e.snapshot->'isian'->>'referensi',NULL,
       NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi),
       coalesce(nom.nomor,old.nomor),coalesce(f.penerimaan_akar_id,f.legacy_dp45_id),CASE WHEN f.legacy_dp45_id IS NULL THEN'47'ELSE'45'END
      FROM lajur.alokasi_dp_penjualan47 a JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(a.perusahaan_id,a.sumber_dana_id)
       JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)JOIN lajur.akar_penjualan47 r ON(r.perusahaan_id,r.id)=(e.perusahaan_id,e.akar_id)
       LEFT JOIN lajur.akar_penjualan47 nom ON(nom.perusahaan_id,nom.id)=(f.perusahaan_id,f.penerimaan_akar_id)
       LEFT JOIN lajur.dp_pemesanan45 old ON(old.perusahaan_id,old.id)=(f.perusahaan_id,f.legacy_dp45_id)WHERE f.pesanan_id=%s
      UNION ALL SELECT '47','refund',e.akar_id,e.id,e.revisi,e.aksi,e.tanggal,e.waktu,e.pengguna_id,r.nomor,a.total_minor,a.referensi,a.akun_kas,
       NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi),
       coalesce(nom.nomor,old.nomor),coalesce(f.penerimaan_akar_id,f.legacy_dp45_id),CASE WHEN f.legacy_dp45_id IS NULL THEN'47'ELSE'45'END
      FROM lajur.refund_penjualan47 a JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(a.perusahaan_id,a.sumber_dana_id)
       JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)JOIN lajur.akar_penjualan47 r ON(r.perusahaan_id,r.id)=(e.perusahaan_id,e.akar_id)
       LEFT JOIN lajur.akar_penjualan47 nom ON(nom.perusahaan_id,nom.id)=(f.perusahaan_id,f.penerimaan_akar_id)
       LEFT JOIN lajur.dp_pemesanan45 old ON(old.perusahaan_id,old.id)=(f.perusahaan_id,f.legacy_dp45_id)WHERE f.pesanan_id=%s)
     SELECT * FROM events ORDER BY waktu DESC,id DESC LIMIT %s OFFSET %s
    """,(ident,ident,ident,ident,paging.size()+1,paging.offset(page))).fetchall()
    keys=('mesin','jenis','akar_id','id','revisi','aksi','tanggal','waktu','pengguna_id','nomor','total_minor','referensi','akun_kas','efektif','sumber_nomor','sumber_akar','sumber_mesin')
    result=[]
    for row in rows:
        event=dict(zip(keys,row,strict=True));root=str(event['akar_id']);kind=event['jenis']
        if event['mesin']=='45':
            event['current_url']='/penjualan/pemesanan/'+str(ident)+'/dp/'+root
            event['url']=event['current_url']if event['efektif']else None
        else:
            slug={'uang_muka':'uang-muka','alokasi':'alokasi-dp','refund':'refund'}[kind]
            event['url']='/penjualan/barang/'+slug+'/'+root+'?versi='+str(event['revisi'])
            event['current_url']='/penjualan/barang/'+slug+'/'+root
        if event['sumber_akar']:
            event['sumber_url']=('/penjualan/pemesanan/'+str(ident)+'/dp/'if event['sumber_mesin']=='45'else'/penjualan/barang/uang-muka/')+str(event['sumber_akar'])
        result.append(event)
    return result
