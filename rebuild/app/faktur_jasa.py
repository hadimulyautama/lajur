"""Faktur jasa dan piutang historis. Writer menghitung ulang dari katalog tenant di PostgreSQL."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from datetime import date
from . import penerimaan_koreksi_gate, faktur_koreksi_gate

CTE = """
WITH batas AS (SELECT %s::date AS t),
receipts AS (
  SELECT p.perusahaan_id,p.faktur_id,sum(p.jumlah) AS diterima
  FROM lajur.terima_faktur_jasa p JOIN lajur.jurnal j
    ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
  WHERE j.tanggal<=(SELECT t FROM batas) GROUP BY p.perusahaan_id,p.faktur_id
), posisi AS (
  SELECT f.id,f.perusahaan_id,f.nomor,f.pelanggan_id,f.nama_pelanggan,j.tanggal,
    f.jatuh_tempo,f.akun_piutang,f.total,coalesce(r.diterima,0) AS diterima,
    f.total-coalesce(r.diterima,0) AS saldo,(SELECT t FROM batas)-f.jatuh_tempo AS umur
  FROM lajur.faktur_jasa f JOIN lajur.jurnal j
    ON (j.perusahaan_id,j.id)=(f.perusahaan_id,f.jurnal_id)
  LEFT JOIN receipts r ON (r.perusahaan_id,r.faktur_id)=(f.perusahaan_id,f.id)
  WHERE j.tanggal<=(SELECT t FROM batas)
)
"""
SALES_GL = CTE + """
, events AS (
  SELECT f.perusahaan_id,f.jurnal_id,p.akun_piutang AS akun,p.total AS nilai
  FROM posisi p JOIN lajur.faktur_jasa f ON (f.perusahaan_id,f.id)=(p.perusahaan_id,p.id)
  UNION ALL
  SELECT r.perusahaan_id,r.jurnal_id,p.akun_piutang,-r.jumlah
  FROM posisi p JOIN lajur.terima_faktur_jasa r ON (r.perusahaan_id,r.faktur_id)=(p.perusahaan_id,p.id)
  JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(r.perusahaan_id,r.jurnal_id)
  WHERE j.tanggal<=(SELECT t FROM batas)
), ledger AS (
  SELECT e.perusahaan_id,e.jurnal_id,e.akun,e.nilai,coalesce(sum(b.debit-b.kredit),0) AS buku
  FROM events e LEFT JOIN lajur.baris_jurnal b ON (b.perusahaan_id,b.jurnal_id,b.akun)=(e.perusahaan_id,e.jurnal_id,e.akun)
  GROUP BY e.perusahaan_id,e.jurnal_id,e.akun,e.nilai
)
SELECT akun,sum(nilai),sum(buku),sum(buku)-sum(nilai) FROM ledger GROUP BY akun ORDER BY akun
"""
DETAIL = """
  SELECT f.id,f.nomor,f.pelanggan_id,coalesce(f.nama_pelanggan,c.nama),f.tanggal,f.jatuh_tempo,
         f.referensi,f.item,f.item_final,f.revisi,f.jurnal_id,f.total,
         CASE WHEN f.jurnal_id IS NULL THEN NULL ELSE f.total-coalesce(
            (SELECT sum(r.jumlah) FROM lajur.terima_faktur_jasa r
            WHERE (r.perusahaan_id,r.faktur_id)=(f.perusahaan_id,f.id)),0) END AS saldo
  FROM lajur.faktur_jasa f JOIN lajur.kontak c ON (c.perusahaan_id,c.id)=(f.perusahaan_id,f.pelanggan_id)
  WHERE f.id=%s
"""

# Controls enumerate every original, mirror and successor on its own AR account.
SALES_GL20="""WITH batas AS(SELECT %s::date AS t),events AS(
 SELECT e.perusahaan_id,e.jurnal_id,e.akun_piutang AS akun,e.nilai FROM lajur.peristiwa_faktur_jasa e
 WHERE e.tanggal<=(SELECT t FROM batas)
 UNION ALL
 SELECT r.perusahaan_id,r.jurnal_id,f.akun_piutang,-r.jumlah FROM lajur.peristiwa_penerimaan_jasa r
 JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(r.perusahaan_id,r.faktur_id)
 WHERE r.tanggal<=(SELECT t FROM batas)
),ledger AS(
 SELECT e.perusahaan_id,e.jurnal_id,e.akun,e.nilai,coalesce(sum(b.debit-b.kredit),0) AS buku
 FROM events e LEFT JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id,b.akun)=(e.perusahaan_id,e.jurnal_id,e.akun)
 GROUP BY e.perusahaan_id,e.jurnal_id,e.akun,e.nilai
) SELECT akun,sum(nilai),sum(buku),sum(buku)-sum(nilai) FROM ledger GROUP BY akun ORDER BY akun"""


def execute(conn,sql,params):
    """All balances use signed receipt events, independently of the write switch."""
    relation=faktur_koreksi_gate.relation(conn)
    if relation!='lajur.faktur_jasa':
        if sql==SALES_GL:sql=SALES_GL20
        elif sql.startswith(CTE):sql=sql.replace('FROM lajur.faktur_jasa f JOIN lajur.jurnal','FROM '+relation+' f JOIN lajur.jurnal',1)
    return conn.execute(sql.replace('lajur.terima_faktur_jasa',penerimaan_koreksi_gate.events(conn)),params)


def laporan(conn, sampai, page=1):
    if type(sampai) is not date or type(page) is not int or not 1<=page<=100000:
        raise ValueError('Tanggal atau halaman piutang tidak valid.')
    docs = execute(conn,list_sql(CTE + """
      SELECT id,nomor,pelanggan_id,nama_pelanggan,tanggal,jatuh_tempo,akun_piutang,
             total,diterima,saldo,umur FROM posisi WHERE saldo>0
      ORDER BY jatuh_tempo,nomor,id LIMIT 101 OFFSET %s
    """), (sampai,list_offset(page))).fetchall()
    aging = execute(conn,CTE + """
      SELECT coalesce(sum(saldo) FILTER (WHERE umur<=0),0),
             coalesce(sum(saldo) FILTER (WHERE umur BETWEEN 1 AND 30),0),
             coalesce(sum(saldo) FILTER (WHERE umur BETWEEN 31 AND 60),0),
             coalesce(sum(saldo) FILTER (WHERE umur BETWEEN 61 AND 90),0),
             coalesce(sum(saldo) FILTER (WHERE umur>90),0)
      FROM posisi WHERE saldo>0
    """,(sampai,)).fetchone()
    checks = execute(conn,SALES_GL,(sampai,)).fetchall()
    return docs,aging,checks
