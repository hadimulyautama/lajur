"""Saldo per item dan rekonsiliasi jurnal milik dokumen Biaya multibaris."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from . import dokumen_biaya_parsial_gate as partial
from . import koreksi_item_gate, dokumen_biaya_koreksi_gate as document_corrections
from . import dokumen_biaya_hapus_gate as removal

# Static SQL variants only, not supplied by the request.
REVERSAL_EVENTS = """
    UNION ALL
    SELECT x.perusahaan_id,x.dokumen_id,x.urutan,-x.jumlah AS jumlah,j.tanggal
    FROM lajur.koreksi_pembayaran_item k
    JOIN lajur.pembayaran_item_biaya x ON (x.perusahaan_id,x.jurnal_id)=(k.perusahaan_id,k.pembayaran_id)
    JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(k.perusahaan_id,k.jurnal_id)
"""
REVERSAL_CONTROL = """
    UNION ALL
    SELECT x.perusahaan_id,k.jurnal_id,i.akun_lawan,x.jumlah
    FROM lajur.koreksi_pembayaran_item k
    JOIN lajur.pembayaran_item_biaya x ON (x.perusahaan_id,x.jurnal_id)=(k.perusahaan_id,k.pembayaran_id)
    JOIN lajur.item_dokumen_biaya i
      ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(x.perusahaan_id,x.dokumen_id,x.urutan)
    JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(k.perusahaan_id,k.jurnal_id)
    WHERE j.tanggal<=(SELECT t FROM cutoff)
"""

POSISI = """
    WITH cutoff AS (SELECT %s::date AS t), events AS (
        SELECT x.perusahaan_id,x.dokumen_id,x.urutan,x.jumlah,k.tanggal
        FROM lajur.pembayaran_item_biaya x JOIN lajur.jurnal k
          ON (k.perusahaan_id,k.id)=(x.perusahaan_id,x.jurnal_id)
        {reversal}
    ), lunas AS (
        SELECT x.perusahaan_id,x.dokumen_id,x.urutan,sum(x.jumlah) AS dibayar
        FROM events x WHERE x.tanggal <= (SELECT t FROM cutoff)
        GROUP BY x.perusahaan_id,x.dokumen_id,x.urutan
    )
    SELECT i.penerima_id,i.nama_penerima,d.id AS dokumen_id,{document_number},i.urutan,i.jatuh_tempo,
           i.akun_lawan AS akun_utang,i.jumlah,p.jurnal_id,coalesce(l.dibayar,0) AS dibayar,
           i.jumlah-coalesce(l.dibayar,0) AS sisa
    FROM lajur.item_dokumen_biaya i
    JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(i.perusahaan_id,i.dokumen_id)
    JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(p.perusahaan_id,p.id)
    JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
    {document_joins}
    LEFT JOIN lunas l ON (l.perusahaan_id,l.dokumen_id,l.urutan)=(i.perusahaan_id,{anchor_doc},{anchor_no})
    WHERE i.mode_bayar='terutang' AND j.tanggal<=(SELECT t FROM cutoff)
      {document_filter}
    ORDER BY i.jatuh_tempo,i.penerima_id,d.id,i.urutan LIMIT %s OFFSET %s
"""
REKONSILIASI = """
    WITH cutoff AS (SELECT %s::date AS t), scope AS (
        SELECT i.perusahaan_id,p.jurnal_id,i.akun_lawan AS akun,
               sum(i.jumlah) AS rincian
        FROM lajur.item_dokumen_biaya i JOIN lajur.posting_dokumen_biaya p
          ON (p.perusahaan_id,p.id)=(i.perusahaan_id,i.dokumen_id)
        JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
        WHERE i.mode_bayar='terutang' AND j.tanggal<=(SELECT t FROM cutoff)
        GROUP BY i.perusahaan_id,p.jurnal_id,i.akun_lawan
        UNION ALL
        SELECT x.perusahaan_id,x.jurnal_id,i.akun_lawan,-x.jumlah
        FROM lajur.pembayaran_item_biaya x
        JOIN lajur.item_dokumen_biaya i
          ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(x.perusahaan_id,x.dokumen_id,x.urutan)
        JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(x.perusahaan_id,x.jurnal_id)
        WHERE j.tanggal<=(SELECT t FROM cutoff)
        {reversal}
        {document_reversal}
    ), per_jurnal AS (
        SELECT s.akun,s.rincian,coalesce(sum(b.kredit-b.debit),0) AS buku
        FROM scope s LEFT JOIN lajur.baris_jurnal b
          ON (b.perusahaan_id,b.jurnal_id,b.akun)=(s.perusahaan_id,s.jurnal_id,s.akun)
        GROUP BY s.perusahaan_id,s.jurnal_id,s.akun,s.rincian
    )
    SELECT akun,sum(rincian),sum(buku),sum(buku)-sum(rincian)
    FROM per_jurnal GROUP BY akun ORDER BY akun
"""


def posisi_sql(conn,*,paginated=True):
    """Trusted unpaginated source adapter; corrections/removal/anchors share one resolver."""
    corrections=koreksi_item_gate.installed(conn);documents=document_corrections.installed(conn)
    anchored=partial.installed(conn);removed=removal.installed(conn)
    if removed and not removal.ready(conn):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
    sql=partial.read_sql(conn,POSISI.format(reversal=REVERSAL_EVENTS if corrections else '',
        document_number='coalesce(sumber_akar.nomor,d.nomor)' if documents else 'd.nomor',
        document_joins=DOCUMENT_JOINS if documents else '',document_filter=(DOCUMENT_FILTER if documents else '')+(REMOVAL_FILTER if removed else ''),
        anchor_doc='i.jangkar_dokumen_id' if anchored else 'i.dokumen_id',anchor_no='i.jangkar_urutan' if anchored else 'i.urutan'))
    suffix='ORDER BY i.jatuh_tempo,i.penerima_id,d.id,i.urutan LIMIT %s OFFSET %s'
    if not paginated:
        if sql.count(suffix)!=1:raise RuntimeError('Adapter utang Biaya perlu ditinjau.')
        sql=sql.replace(suffix,'')
    return sql


def pengakuan(conn, tanggal, page=1):
    """Call with a read snapshot. Compare only journals owned by this module."""
    if type(page) is not int or not 1 <= page <= 100000:
        raise ValueError('Halaman laporan tidak valid.')
    corrections = koreksi_item_gate.installed(conn)
    documents = document_corrections.installed(conn)
    with conn.cursor() as cursor:
        anchored=partial.installed(conn)
        removed=removal.installed(conn)
        if removed and not removal.ready(conn):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
        items = cursor.execute(posisi_sql(conn), (tanggal,list_size()+1,list_offset(page))).fetchall()
        control = cursor.execute(partial.read_sql(conn,REKONSILIASI.format(reversal=REVERSAL_CONTROL if corrections else '',document_reversal=(DOCUMENT_REVERSAL if documents else '')+(REMOVAL_CONTROL if removed else ''))),
                                 (tanggal,)).fetchall()
    return items, control


DOCUMENT_JOINS = """
    LEFT JOIN lajur.koreksi_dokumen_biaya versi ON (versi.perusahaan_id,versi.pengganti_id)=(d.perusahaan_id,d.id)
    LEFT JOIN lajur.draf_dokumen_biaya sumber_akar ON (sumber_akar.perusahaan_id,sumber_akar.id)=(d.perusahaan_id,versi.akar_id)
"""
DOCUMENT_FILTER = """AND NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya diganti
    WHERE (diganti.perusahaan_id,diganti.asal_id)=(i.perusahaan_id,i.dokumen_id) AND diganti.tanggal<=(SELECT t FROM cutoff))"""
DOCUMENT_REVERSAL = """
    UNION ALL
    SELECT k.perusahaan_id,k.jurnal_pembalik,i.akun_lawan,-sum(i.jumlah)
    FROM lajur.koreksi_dokumen_biaya k JOIN lajur.item_dokumen_biaya i
      ON (i.perusahaan_id,i.dokumen_id)=(k.perusahaan_id,k.asal_id)
    JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(k.perusahaan_id,k.jurnal_pembalik)
    WHERE i.mode_bayar='terutang' AND j.tanggal<=(SELECT t FROM cutoff)
    GROUP BY k.perusahaan_id,k.jurnal_pembalik,i.akun_lawan
"""

REMOVAL_FILTER=""" AND NOT EXISTS(SELECT FROM lajur.penghapusan_biaya hapus
 WHERE (hapus.perusahaan_id,hapus.akar_id)=(d.perusahaan_id,coalesce(versi.akar_id,d.id)) AND hapus.tanggal<=(SELECT t FROM cutoff)) """
REMOVAL_CONTROL="""
 UNION ALL
 SELECT c.perusahaan_id,c.jurnal_id,b.akun,sum(b.kredit-b.debit)
 FROM lajur.jurnal_penghapusan_biaya c JOIN lajur.penghapusan_biaya e ON (e.perusahaan_id,e.id)=(c.perusahaan_id,c.penghapusan_id)
 JOIN lajur.baris_jurnal b ON (b.perusahaan_id,b.jurnal_id)=(c.perusahaan_id,c.jurnal_id)
 JOIN (SELECT DISTINCT i.perusahaan_id,m.akar_id,i.akun_lawan FROM lajur.item_dokumen_biaya i
  JOIN lajur.jangkar_item_biaya m ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
  WHERE i.mode_bayar='terutang') ap ON (ap.perusahaan_id,ap.akar_id,ap.akun_lawan)=(e.perusahaan_id,e.akar_id,b.akun)
 WHERE c.tanggal<=(SELECT t FROM cutoff) GROUP BY c.perusahaan_id,c.jurnal_id,b.akun
"""
