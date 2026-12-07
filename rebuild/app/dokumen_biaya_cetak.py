"""Complete read-only expense print projection; never resolves mutable tax masters."""
from . import dokumen_biaya_koreksi as versions
from . import dokumen_biaya_parsial_gate as partial
from .nomor_jurnal import labels

ITEM_FIELDS=('urutan','nama_penerima','uraian','akun_lawan','dasar','ppn','jumlah',
             'mode_bayar','sisa','akun_beban','tag','data_pajak')
PAYMENT_FIELDS=('jurnal_id','urutan','tanggal','akun_kas','jumlah','pembalik_id',
                'tanggal_pembalik','alasan','versi_saat_bayar','versi_saat_balik')


def document(conn,ident,row,items,history):
    """Caller owns one authorized repeatable-read read-only transaction for every row.

    Item names, tax, accounts and money come from immutable posting snapshots.
    Payment history is complete for the document's original item anchors, including
    reversals and corrections; it is intentionally independent of UI pagination.
    """
    if row is None or row[5] is None:
        raise ValueError('Bukti biaya memerlukan dokumen terposting.')
    if not items:
        raise ValueError('Rincian biaya belum lengkap.')
    meta=versions.info(conn,ident)
    dues={no:(day,account) for no,day,account in partial.execute(conn,'SELECT urutan,jatuh_tempo,akun_pajak FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s ORDER BY urutan',(ident,)).fetchall()}
    if set(dues)!={i[0] for i in items}:
        raise ValueError('Rincian jatuh tempo biaya belum lengkap.')
    removed=[]
    if meta and meta.get('dihapus'):
        removed=conn.execute('SELECT asal_id,jurnal_id,tanggal,jenis FROM lajur.jurnal_penghapusan_biaya WHERE penghapusan_id=%s ORDER BY tanggal,jenis,asal_id',(meta['dihapus'][0],)).fetchall()
    numbers=labels(conn,[row[5]]+[j for p in history for j in (p[0],p[5])]+[j for p in removed for j in p[:2]])
    projection=[]
    for item in items:
        result=dict(zip(ITEM_FIELDS,item,strict=True))
        result['jatuh_tempo'],result['akun_pajak']=dues[result['urutan']]
        projection.append(result)
    requested={p[i] for p in history for i in (8,9) if len(p)>i and p[i] is not None}
    version_labels={}
    if requested:
        for source,number,version in conn.execute("""SELECT d.id,akar.nomor,coalesce(prev.versi,1)
          FROM lajur.draf_dokumen_biaya d LEFT JOIN lajur.koreksi_dokumen_biaya prev
          ON(prev.perusahaan_id,prev.pengganti_id)=(d.perusahaan_id,d.id)
          JOIN lajur.draf_dokumen_biaya akar ON(akar.perusahaan_id,akar.id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))
          WHERE d.id=ANY(%s::uuid[])""",(list(requested),)).fetchall():
            version_labels[source]=number+' · versi '+str(version)
    origin=None
    from . import biaya_berulang58_gate as recurring
    if recurring.installed(conn):
        if not recurring.ready(conn):raise RuntimeError('Metadata Biaya Berulang belum lengkap.')
        source=conn.execute("""SELECT j.nomor,j.versi,a.ordinal FROM lajur.asal_biaya_berulang58 a
          JOIN lajur.jadwal_biaya_berulang58 j ON(j.perusahaan_id,j.id)=(a.perusahaan_id,a.versi_id)
          WHERE a.dokumen_akar_id=%s""",(meta['akar'] if meta else ident,)).fetchone()
        if source:origin='Dibentuk oleh Sistem · jadwal '+source[0]+' · versi '+str(source[1])+' · kejadian '+str(source[2])
    payments=[]
    for payment in history:
        # Old schemas have no requested-version columns; current schemas retain them.
        padded=tuple(payment)+(None,)*(len(PAYMENT_FIELDS)-len(payment))
        result=dict(zip(PAYMENT_FIELDS,padded,strict=True))
        result['nomor_jurnal']=numbers.get(result['jurnal_id'],'Jurnal pembayaran')
        result['nomor_pembalik']=numbers.get(result['pembalik_id'],'Jurnal pembalik') if result['pembalik_id'] else None
        for key in ('versi_saat_bayar','versi_saat_balik'):
            result[key]=version_labels.get(result[key],'Versi dokumen tidak tersedia') if result[key] else None
        payments.append(result)
    return dict(id=ident,nomor=meta['nomor_akar'] if meta else row[0],nomor_fisik=row[0],
        versi=meta['versi'] if meta else 1,tanggal=row[1],referensi=row[2],jurnal=row[5],
        nomor_jurnal=numbers.get(row[5],'Jurnal biaya'),pengganti=meta['pengganti'] if meta else None,
        terbaru=meta['terbaru'] if meta else ident,dihapus=meta.get('dihapus') if meta else None,
        items=projection,payments=payments,origin=origin,
        hapus_journals=[dict(tanggal=day,jenis=kind,nomor_asal=numbers.get(source,'Jurnal sumber'),nomor_pembalik=numbers.get(reverse,'Jurnal penghapusan')) for source,reverse,day,kind in removed])
