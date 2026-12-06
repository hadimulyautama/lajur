"""Read models for immutable expense versions; no feature flag may hide committed events."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from . import biaya_lunas57_gate as settled
from . import dokumen_biaya_parsial_gate as partial
from . import dokumen_biaya_koreksi_gate as gate, dokumen_biaya_campuran_gate as mixed, dokumen_biaya_langsung_gate as direct


def info(conn,ident):
    if not gate.installed(conn):return None
    row=partial.execute(conn,"""SELECT d.id,d.nomor,d.tanggal,d.revisi,p.jurnal_id,
        coalesce(prev.akar_id,d.id),akar.nomor,coalesce(prev.versi,1),next.pengganti_id,
        coalesce((SELECT k.pengganti_id FROM lajur.koreksi_dokumen_biaya k
            WHERE (k.perusahaan_id,k.akar_id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))
            ORDER BY k.versi DESC LIMIT 1),d.id),
        EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)),
        EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)),
        NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id) AND x.mode_bayar<>'terutang'),
        lajur.periode_dokumen_biaya_terbuka(d.id),
        NOT EXISTS(SELECT FROM lajur.baris_jurnal b LEFT JOIN lajur.rekening r
            ON (r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
            WHERE (b.perusahaan_id,b.jurnal_id)=(d.perusahaan_id,p.jurnal_id) AND (r.kode IS NULL OR NOT r.aktif
                OR EXISTS(SELECT FROM lajur.rekening child WHERE (child.perusahaan_id,child.induk_kode)=(r.perusahaan_id,r.kode) AND child.aktif))),
        EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id) AND x.mode_bayar='terutang')
      FROM lajur.draf_dokumen_biaya d LEFT JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
      LEFT JOIN lajur.koreksi_dokumen_biaya prev ON (prev.perusahaan_id,prev.pengganti_id)=(d.perusahaan_id,d.id)
      LEFT JOIN lajur.koreksi_dokumen_biaya next ON (next.perusahaan_id,next.asal_id)=(d.perusahaan_id,d.id)
      JOIN lajur.draf_dokumen_biaya akar ON (akar.perusahaan_id,akar.id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))
      WHERE d.id=%s""",(ident,)).fetchone()
    if row is None:return None
    keys=('id','nomor_fisik','tanggal','revisi','jurnal','akar','nomor_akar','versi','pengganti','terbaru',
          'riwayat_pembayaran','ada_item','semua_terutang','periode_terbuka','akun_asal_siap','ada_terutang')
    result=dict(zip(keys,row,strict=True))
    result['campuran_siap']=mixed.installed(conn)
    result['parsial_siap']=partial.installed(conn)
    result['langsung_siap']=direct.installed(conn)
    result['semua_langsung']=False
    if result['langsung_siap']:
        result['semua_langsung']=partial.execute(conn,"""SELECT EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s)
          AND NOT EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.item_dokumen_biaya i
            ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(m.perusahaan_id,m.dokumen_id,m.urutan)
            WHERE m.akar_id=%s AND i.mode_bayar<>'langsung')
          AND NOT EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_item_biaya x
            ON (x.perusahaan_id,x.dokumen_id,x.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
            WHERE m.akar_id=%s)""",(ident,result['akar'],result['akar'])).fetchone()==(True,)
    result['item_bayar']={}
    result['sisa_terutang']=None
    if result['parsial_siap'] and result['jurnal']:
        anchors=partial.execute(conn,'''SELECT urutan,penerima_id,nama_penerima,akun_lawan,jumlah,minimum_bruto,dibayar,pernah_dibayar,mode_bayar
          FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s ORDER BY urutan''',(ident,)).fetchall()
        result['item_bayar']={no:dict(penerima=person,nama=name,rekening=account,bruto=gross,minimum=floor,dibayar=paid)
          for no,person,name,account,gross,floor,paid,ever,mode in anchors if ever}
        result['riwayat_pembayaran']=bool(result['item_bayar'])
        result['sisa_terutang']=sum(gross-paid for no,person,name,account,gross,floor,paid,ever,mode in anchors if mode=='terutang')
    result['item_kas']={}
    if result['campuran_siap'] and not result['semua_terutang'] and not result['semua_langsung']:
        cash=partial.execute(conn,"SELECT urutan,penerima_id,nama_penerima,akun_lawan,jumlah FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s AND mode_bayar='langsung' ORDER BY urutan",(ident,)).fetchall()
        result['item_kas']={number:dict(penerima=person,nama=name,rekening=account,bruto=amount) for number,person,name,account,amount in cash}
    result['jumlah_item']=partial.execute(conn,'SELECT count(*) FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s',(ident,)).fetchone()[0] if result['item_kas'] or result['item_bayar'] else 0
    from . import dokumen_biaya_hapus_gate as removal
    result['dihapus']=removal.receipt(conn,ident)
    if result['dihapus']:reason='Biaya sudah dihapus.'
    elif not result['jurnal']:reason='Dokumen belum diposting.'
    elif result['pengganti']:reason='Versi ini sudah diganti. Buka versi terbaru untuk melanjutkan.'
    elif not result['ada_item'] or (not result['ada_terutang'] and not result['semua_langsung']):reason='Ubah belum mendukung biaya yang seluruhnya dibayar langsung.'
    elif not result['semua_terutang'] and not result['campuran_siap']:reason='Ubah belum mendukung biaya tunai atau campuran.'
    elif result['riwayat_pembayaran'] and not result['parsial_siap']:reason='Ada riwayat pembayaran. Ubah belum mendukung pembayaran sebagian, lunas, atau pembayaran yang pernah dibalik.'
    elif result['parsial_siap'] and result['ada_terutang'] and result['sisa_terutang']==0 and not(settled.installed(conn)and settled.ready(conn)):reason='Ubah dokumen yang seluruh utangnya lunas belum didukung. Koreksi pembayaran tersedia melalui versi terbaru.'
    elif not result['periode_terbuka']:reason='Periode tanggal asal tidak terbuka. Tanggal tidak dapat dipindahkan melalui Ubah ini.'
    elif not result['akun_asal_siap']:reason='Akun jurnal asal tidak lagi aktif atau dapat diposting. Koreksi belum dapat dilakukan.'
    else:reason=''
    return dict(result,alasan_blokir=reason,boleh_ubah=not reason)


def history(conn,root):
    return conn.execute(history_sql("""SELECT k.versi,k.asal_id,k.pengganti_id,k.jurnal_pembalik,k.tanggal,k.alasan,k.waktu,k.pengguna_id,
        d.nomor,p.jurnal_id FROM lajur.koreksi_dokumen_biaya k
        JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(k.perusahaan_id,k.pengganti_id)
        JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(k.perusahaan_id,k.pengganti_id)
        WHERE k.akar_id=%s ORDER BY k.versi DESC LIMIT 100""",'versi_page'),(root,list_offset(list_page('versi_page')))).fetchall()


LIST_CURRENT="""WITH daftar AS (
    SELECT d.perusahaan_id,d.id,akar.nomor AS nomor,d.tanggal,d.referensi,jsonb_array_length(d.item) AS n,
           coalesce(prev.versi,1) AS versi
    FROM lajur.draf_dokumen_biaya d
    LEFT JOIN lajur.koreksi_dokumen_biaya prev ON (prev.perusahaan_id,prev.pengganti_id)=(d.perusahaan_id,d.id)
    JOIN lajur.draf_dokumen_biaya akar ON (akar.perusahaan_id,akar.id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))
    WHERE NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya nxt WHERE (nxt.perusahaan_id,nxt.asal_id)=(d.perusahaan_id,d.id))
      AND (strpos(lower(akar.nomor),lower(%s))>0 OR strpos(lower(d.nomor),lower(%s))>0 OR strpos(lower(d.referensi),lower(%s))>0)
    ORDER BY d.tanggal DESC,d.id LIMIT 101 OFFSET %s
) SELECT d.id,d.nomor||CASE WHEN d.versi>1 THEN ' · versi '||d.versi::text ELSE '' END,d.tanggal,d.referensi,d.n,
    coalesce((SELECT sum(i.jumlah) FROM lajur.item_dokumen_biaya i WHERE (i.perusahaan_id,i.dokumen_id)=(d.perusahaan_id,d.id)),0),
    p.jurnal_id IS NOT NULL FROM daftar d LEFT JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
    ORDER BY d.tanggal DESC,d.id"""
