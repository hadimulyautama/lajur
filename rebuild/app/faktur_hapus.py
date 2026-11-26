"""Read deletion evidence without hiding or changing the original invoice."""
from . import faktur_hapus_gate as gate


def receipt(conn,ident):
    if not gate.installed(conn):return None
    if not gate.ready(conn):raise RuntimeError('Metadata Hapus faktur tidak lengkap.')
    row=conn.execute("""SELECT h.id,h.asal_id,h.pembalik_id,h.payload->>'catatan',h.waktu,r.nomor,h.snapshot
      FROM lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON(k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id)
      JOIN lajur.penghapusan_faktur_jasa h ON(h.perusahaan_id,h.akar_id)=(f.perusahaan_id,coalesce(k.akar_id,f.id))
      JOIN lajur.faktur_jasa r ON(r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id) WHERE f.id=%s""",(ident,)).fetchone()
    return dict(id=row[0],source=row[1],mirror=row[2],note=row[3],when=row[4],number=row[5],snapshot=row[6]) if row else None
