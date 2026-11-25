"""Rincian pengakuan utang dari dokumen multibaris. Belum mencakup pelunasan."""

POSISI = """
    SELECT i.penerima_id,i.nama_penerima,d.id AS dokumen_id,d.nomor,i.urutan,i.jatuh_tempo,
           i.akun_lawan AS akun_utang,i.jumlah,p.jurnal_id
    FROM lajur.item_dokumen_biaya i
    JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(i.perusahaan_id,i.dokumen_id)
    JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(p.perusahaan_id,p.id)
    JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
    WHERE i.mode_bayar='terutang' AND j.tanggal<=%s
    ORDER BY i.jatuh_tempo,i.penerima_id,d.id,i.urutan LIMIT %s OFFSET %s
"""
REKONSILIASI = """
    WITH scope AS (
        SELECT i.perusahaan_id,p.jurnal_id,i.akun_lawan AS akun,
               sum(i.jumlah) AS rincian
        FROM lajur.item_dokumen_biaya i JOIN lajur.posting_dokumen_biaya p
          ON (p.perusahaan_id,p.id)=(i.perusahaan_id,i.dokumen_id)
        JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)
        WHERE i.mode_bayar='terutang' AND j.tanggal<=%s
        GROUP BY i.perusahaan_id,p.jurnal_id,i.akun_lawan
    ), per_jurnal AS (
        SELECT s.akun,s.rincian,coalesce(sum(b.kredit-b.debit),0) AS buku
        FROM scope s LEFT JOIN lajur.baris_jurnal b
          ON (b.perusahaan_id,b.jurnal_id,b.akun)=(s.perusahaan_id,s.jurnal_id,s.akun)
        GROUP BY s.perusahaan_id,s.jurnal_id,s.akun,s.rincian
    )
    SELECT akun,sum(rincian),sum(buku),sum(buku)-sum(rincian)
    FROM per_jurnal GROUP BY akun ORDER BY akun
"""


def pengakuan(conn, tanggal, page=1):
    """Call with a read snapshot. Compare only journals owned by this module."""
    if type(page) is not int or not 1 <= page <= 100000:
        raise ValueError('Halaman laporan tidak valid.')
    with conn.cursor() as cursor:
        items = cursor.execute(POSISI,(tanggal,101,(page-1)*100)).fetchall()
        control = cursor.execute(REKONSILIASI,(tanggal,)).fetchall()
    return items, control
