"""Combined AR projection, canonical journals remain the source of truth.

No write or materialized balance. Caller owns a single read-only RR snapshot.
Historical account spine includes every posted invoice, even corrected/deleted
service versions. GL includes manual entries on these accounts, not just invoices.
"""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from datetime import date
from . import faktur_jasa,faktur_koreksi_gate,penerimaan_koreksi_gate


def cte(conn):
    relation=faktur_koreksi_gate.relation(conn)
    events=penerimaan_koreksi_gate.events(conn)
    services=faktur_jasa.CTE.replace('FROM lajur.faktur_jasa f JOIN lajur.jurnal','FROM '+relation+' f JOIN lajur.jurnal',1).replace('lajur.terima_faktur_jasa',events)
    return services+""", posisi_semua AS(
      SELECT 'jasa'::text jenis,p.* FROM posisi p
      UNION ALL
      SELECT 'barang',f.id,f.perusahaan_id,f.nomor,f.pelanggan_id,f.snapshot->'pelanggan'->>'nama',f.tanggal,
        f.jatuh_tempo,f.akun_piutang,f.total,0::numeric,f.total::numeric,(SELECT t FROM batas)-f.jatuh_tempo
      FROM lajur.faktur_barang_stok f WHERE f.tanggal<=(SELECT t FROM batas)
    )"""


def laporan(conn,cutoff,page=1):
    if type(cutoff) is not date or type(page) is not int or not 1<=page<=100000:raise ValueError('Tanggal atau halaman piutang tidak valid.')
    base=cte(conn)
    docs=conn.execute(list_sql(base+""" SELECT jenis,id,nomor,pelanggan_id,nama_pelanggan,tanggal,jatuh_tempo,akun_piutang,total,diterima,saldo,umur
      FROM posisi_semua WHERE saldo>0 ORDER BY jatuh_tempo,nomor,jenis,id LIMIT 101 OFFSET %s"""),(cutoff,list_offset(page))).fetchall()
    aging=conn.execute(base+""" SELECT coalesce(sum(saldo)FILTER(WHERE umur<=0),0),coalesce(sum(saldo)FILTER(WHERE umur BETWEEN 1 AND 30),0),
      coalesce(sum(saldo)FILTER(WHERE umur BETWEEN 31 AND 60),0),coalesce(sum(saldo)FILTER(WHERE umur BETWEEN 61 AND 90),0),
      coalesce(sum(saldo)FILTER(WHERE umur>90),0) FROM posisi_semua WHERE saldo>0""",(cutoff,)).fetchone()
    checks=conn.execute(base+""", akun_historis AS(
      SELECT perusahaan_id,akun_piutang akun FROM lajur.faktur_jasa WHERE jurnal_id IS NOT NULL
      UNION SELECT perusahaan_id,akun_piutang FROM lajur.faktur_barang_stok
    ),sub AS(SELECT perusahaan_id,akun_piutang akun,sum(saldo)v FROM posisi_semua GROUP BY perusahaan_id,akun_piutang),
    gl AS(SELECT b.perusahaan_id,b.akun,sum(b.debit::numeric-b.kredit::numeric)v FROM lajur.baris_jurnal b
      JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
      WHERE j.tanggal<=(SELECT t FROM batas) GROUP BY b.perusahaan_id,b.akun)
    SELECT a.akun,coalesce(s.v,0),coalesce(g.v,0),coalesce(g.v,0)-coalesce(s.v,0)
      FROM akun_historis a LEFT JOIN sub s ON(s.perusahaan_id,s.akun)=(a.perusahaan_id,a.akun)
      LEFT JOIN gl g ON(g.perusahaan_id,g.akun)=(a.perusahaan_id,a.akun) ORDER BY a.akun""",(cutoff,)).fetchall()
    return docs,aging,checks
