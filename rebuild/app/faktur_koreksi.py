"""Read-only invoice lineage metadata; transaction evidence stays in PostgreSQL."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from . import faktur_koreksi_gate as gate, faktur_hapus


def info(conn,ident):
    if not gate.installed(conn):return None
    if not gate.ready(conn):raise RuntimeError('Metadata koreksi faktur tidak lengkap.')
    row=conn.execute("""SELECT coalesce(k.akar_id,f.id),coalesce(k.versi,1),r.nomor,n.pengganti_id,
      coalesce((SELECT z.pengganti_id FROM lajur.koreksi_faktur_jasa z WHERE(z.perusahaan_id,z.akar_id)=(f.perusahaan_id,coalesce(k.akar_id,f.id)) ORDER BY z.versi DESC LIMIT 1),f.id),
      EXISTS(SELECT FROM lajur.terima_faktur_jasa p WHERE p.perusahaan_id=f.perusahaan_id AND
       (p.faktur_id=coalesce(k.akar_id,f.id) OR p.faktur_id IN(SELECT z.pengganti_id FROM lajur.koreksi_faktur_jasa z WHERE(z.perusahaan_id,z.akar_id)=(f.perusahaan_id,coalesce(k.akar_id,f.id)))))
      FROM lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON(k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id)
      JOIN lajur.faktur_jasa r ON(r.perusahaan_id,r.id)=(f.perusahaan_id,coalesce(k.akar_id,f.id))
      LEFT JOIN lajur.koreksi_faktur_jasa n ON(n.perusahaan_id,n.asal_id)=(f.perusahaan_id,f.id)
      WHERE f.id=%s""",(ident,)).fetchone()
    if not row:return None
    root,version,number,successor,latest,paid=row
    removed=faktur_hapus.receipt(conn,ident)
    reason=''
    if removed:reason='Faktur sudah dihapus. Buka riwayat penghapusan untuk melihat buktinya.'
    elif successor:reason='Versi ini sudah dikoreksi. Buka versi terbaru untuk melanjutkan.'
    elif paid:reason='Koreksi faktur dengan riwayat penerimaan belum didukung. Koreksi rekening atau nominal pembayaran melalui Riwayat penerimaan.'
    elif not gate.enabled():reason='Koreksi faktur sedang dijeda.'
    else:
        snap=conn.execute('SELECT lajur.snapshot_koreksi_faktur(%s)',(ident,)).fetchone()[0]
        if not snap['periode_terbuka']:reason='Periode tanggal faktur terkunci. Koreksi faktur memerlukan periode asal terbuka.'
        elif conn.execute("""SELECT EXISTS(SELECT FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
           WHERE b.jurnal_id=%s AND(NOT r.aktif OR EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(r.perusahaan_id,r.kode) AND c.aktif)))""",
           (snap['faktur']['jurnal_id'],)).fetchone()[0]:reason='Akun jurnal asal tidak dapat diposting. Periksa master akun sebelum melakukan koreksi.'
    return dict(root=root,version=version,number=number,successor=successor,latest=latest,reason=reason,paid=paid,removed=removed)


def history(conn,root):
    return conn.execute(history_sql("""SELECT k.asal_id,k.pengganti_id,k.pembalik_id,k.versi,k.waktu,k.payload->>'catatan',
       s.jurnal_id,n.jurnal_id,s.nomor,n.nomor
       FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa s ON(s.perusahaan_id,s.id)=(k.perusahaan_id,k.asal_id)
       JOIN lajur.faktur_jasa n ON(n.perusahaan_id,n.id)=(k.perusahaan_id,k.pengganti_id)
       WHERE k.akar_id=%s ORDER BY k.versi DESC LIMIT 101""",'versi_page'),(root,list_offset(list_page('versi_page')))).fetchall()


def label(conn,row):
    meta=info(conn,row[0]) if row[10] else None
    if not meta:return row[1]
    return meta['number']+(' · Versi '+str(meta['version']) if meta['version']>1 or meta['latest']!=row[0] else '')
