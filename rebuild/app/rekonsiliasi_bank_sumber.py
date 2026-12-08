"""Read canonical reversal relationships; never infer from amounts/descriptions.

No extra grants: unreadable source families are explicitly unverified. A document
correction does not invalidate a payment unless that payment has its own reversal.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Source:
    label:str
    tables:tuple[str,...]
    clause:str
    original:str
    reverse:str
    replacement:str='NULL::uuid'

SOURCES=(
 Source('Jurnal manual',('jurnal_manual',),'lajur.jurnal_manual c JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(c.perusahaan_id,c.asal_id)','p.jurnal_id','c.pembalik_id','c.jurnal_id'),
 Source('Koreksi dokumen biaya',('koreksi_dokumen_biaya','posting_dokumen_biaya'),'lajur.koreksi_dokumen_biaya c JOIN lajur.posting_dokumen_biaya p ON(p.perusahaan_id,p.id)=(c.perusahaan_id,c.asal_id)JOIN lajur.posting_dokumen_biaya n ON(n.perusahaan_id,n.id)=(c.perusahaan_id,c.pengganti_id)','p.jurnal_id','c.jurnal_pembalik','n.jurnal_id'),
 Source('Pembatalan pembayaran biaya',('koreksi_pembayaran_item',),'lajur.koreksi_pembayaran_item c','c.pembayaran_id','c.jurnal_id'),
 Source('Penghapusan biaya',('jurnal_penghapusan_biaya',),'lajur.jurnal_penghapusan_biaya c','c.asal_id','c.jurnal_id'),
 Source('Koreksi penerimaan jasa',('koreksi_penerimaan_jasa',),'lajur.koreksi_penerimaan_jasa c','c.asal_id','c.pembalik_id','c.pengganti_id'),
 Source('Pembatalan pembayaran pembelian',('pembayaran_pembelian',),'lajur.pembayaran_pembelian c JOIN lajur.pembayaran_pembelian p ON(p.perusahaan_id,p.id)=(c.perusahaan_id,c.asal_id)','p.jurnal_id','c.jurnal_id'),
 Source('Penjualan',('kaki_jurnal_penjualan47',),'lajur.kaki_jurnal_penjualan47 c LEFT JOIN lajur.kaki_jurnal_penjualan47 n ON(n.perusahaan_id,n.peristiwa_id,n.kaki)=(c.perusahaan_id,c.peristiwa_id,\'catat\')','c.asal_jurnal_id','c.jurnal_id','n.jurnal_id'),
 Source('DP pemesanan',('versi_dp_pemesanan45',),'lajur.versi_dp_pemesanan45 c JOIN lajur.versi_dp_pemesanan45 p ON(p.perusahaan_id,p.id)=(c.perusahaan_id,c.asal_id)','p.jurnal_id','c.pembalik_id','c.jurnal_id'),
 Source('Biaya dibayar di muka',('biaya_dimuka',),'lajur.biaya_dimuka c JOIN lajur.biaya_dimuka p ON(p.perusahaan_id,p.id)=(c.perusahaan_id,c.asal_id)','p.jurnal_bayar','c.pembalik_id','c.jurnal_bayar'),
)

def query(conn):
    names=sorted({'lajur.'+t for s in SOURCES for t in s.tables}|{'lajur.nomor_jurnal37'})
    access=dict(conn.execute("SELECT n,CASE WHEN to_regclass(n)IS NULL THEN false ELSE has_table_privilege(n,'SELECT')END FROM unnest(%s::text[])t(n)",(names,)))
    specs=[s for s in SOURCES if all(access.get('lajur.'+t,False)for t in s.tables)]
    # Every clause has c.perusahaan_id and all joins include that tenant.
    sql=' UNION ALL '.join("SELECT c.perusahaan_id,"+s.original+' asal,'+s.reverse+' pembalik,'+s.replacement+" pengganti,'"+s.label+"'::text keluarga FROM "+s.clause+' WHERE '+s.original+' IS NOT NULL AND '+s.reverse+' IS NOT NULL'for s in specs)
    canonical=access.get('lajur.nomor_jurnal37',False)
    if canonical:
        base="SELECT c.perusahaan_id,c.asal_jurnal asal,c.jurnal_id pembalik,n.jurnal_id pengganti,c.mesin keluarga FROM lajur.nomor_jurnal37 c LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.mesin,n.peristiwa_id)=(c.perusahaan_id,c.mesin,c.peristiwa_id)AND n.kaki='catat'AND n.asal_jurnal IS NULL AND n.jurnal_id<>c.jurnal_id WHERE c.asal_jurnal IS NOT NULL"
        sql=base+(' UNION ALL '+sql if sql else'')
    if not sql:return 'SELECT NULL::uuid perusahaan_id,NULL::uuid asal,NULL::uuid pembalik,NULL::uuid pengganti,NULL::text keluarga WHERE false',False
    return 'SELECT DISTINCT ON(perusahaan_id,asal,pembalik)*FROM('+sql+')all_sources ORDER BY perusahaan_id,asal,pembalik,pengganti NULLS LAST,keluarga',bool(canonical)and len(specs)==len(SOURCES)

def links(conn,journals):
    if not journals:return {},True
    q,complete=query(conn)
    rows=conn.execute('SELECT asal,pembalik,pengganti,keluarga FROM('+q+')s WHERE asal=ANY(%s::uuid[])OR pembalik=ANY(%s::uuid[])OR pengganti=ANY(%s::uuid[])',(list(journals),)*3)
    result={}
    for original,reverse,replacement,label in rows:
        for ident,role in((original,'asal'),(reverse,'pembalik'),(replacement,'pengganti')):
            if ident in journals:result.setdefault(ident,[]).append(dict(asal=str(original),pembalik=str(reverse),pengganti=str(replacement)if replacement else None,keluarga=label,peran=role))
    return result,complete
