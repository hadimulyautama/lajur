"""Read stored source-document numbers; never allocate identities during GET."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Source:
    tables:tuple
    clause:str
    journal:str
    number:str
    physical:str
    document:str
    label:str
    path:str
    kind:str='buat'
    kind_field:str|None=None
    reference:str|None=None

SOURCES=(
 Source(('versi_pengiriman46','pengiriman46'),'lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)',
  'v.jurnal_id','r.nomor','r.nomor','r.id','Pengiriman','/penjualan/pengiriman/',reference='v.referensi'),
 Source(('versi_pengiriman46','pengiriman46'),'lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)',
  'v.pembalik_id','r.nomor','r.nomor','r.id','Pengiriman','/penjualan/pengiriman/','balik',reference='v.referensi'),
 Source(('versi_dp_pemesanan45','dp_pemesanan45'),'lajur.versi_dp_pemesanan45 v JOIN lajur.dp_pemesanan45 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)',
  'v.jurnal_id','r.nomor','r.nomor',"r.pesanan_id::text||'/dp/'||r.id::text",'DP Pemesanan','/penjualan/pemesanan/',reference='v.referensi'),
 Source(('versi_dp_pemesanan45','dp_pemesanan45'),'lajur.versi_dp_pemesanan45 v JOIN lajur.dp_pemesanan45 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)',
  'v.pembalik_id','r.nomor','r.nomor',"r.pesanan_id::text||'/dp/'||r.id::text",'DP Pemesanan','/penjualan/pemesanan/','balik',reference='v.referensi'),
 Source(('pembalikan_pengakuan_biaya_dimuka','biaya_dimuka'),'lajur.pembalikan_pengakuan_biaya_dimuka r JOIN lajur.biaya_dimuka d ON(d.perusahaan_id,d.id)=(r.perusahaan_id,r.versi_id)','r.jurnal_id','d.nomor','d.nomor','d.akar_id','Pengakuan Biaya Dibayar di Muka','/biaya-dibayar-di-muka/','balik',reference='d.referensi'),
 Source(('biaya_dimuka',),'lajur.biaya_dimuka b','b.jurnal_bayar','b.nomor','b.nomor','b.akar_id','Biaya Dibayar di Muka','/biaya-dibayar-di-muka/',reference='b.referensi'),
 Source(('biaya_dimuka',),'lajur.biaya_dimuka b JOIN lajur.biaya_dimuka p ON(p.perusahaan_id,p.id)=(b.perusahaan_id,b.asal_id)','b.pembalik_id','p.nomor','p.nomor','b.akar_id','Biaya Dibayar di Muka','/biaya-dibayar-di-muka/','balik',reference='p.referensi'),
 Source(('pengakuan_biaya_dimuka','biaya_dimuka'),'lajur.pengakuan_biaya_dimuka e JOIN lajur.biaya_dimuka b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,e.versi_id)','e.jurnal_id','b.nomor','b.nomor','b.akar_id','Pengakuan Biaya Dibayar di Muka','/biaya-dibayar-di-muka/',reference='b.referensi'),
 Source(('biaya_terutang',),'lajur.biaya_terutang b','b.jurnal_id','NULL::text','NULL::text','b.id','Biaya terutang lama','/biaya-terutang/',reference='b.keterangan'),
 Source(('pembayaran_biaya_terutang','biaya_terutang'),
  'lajur.pembayaran_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id)',
  'p.jurnal_id','NULL::text','NULL::text','p.biaya_id','Pembayaran biaya terutang lama','/biaya-terutang/',reference='b.keterangan'),
 Source(('pembalikan_biaya_terutang','biaya_terutang'),
  'lajur.pembalikan_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id)',
  'p.jurnal_id','NULL::text','NULL::text','p.biaya_id','Biaya terutang lama','/biaya-terutang/','balik',reference='b.keterangan'),
 Source(('konteks_pembayaran_biaya','draf_dokumen_biaya'),
  'lajur.konteks_pembayaran_biaya c JOIN lajur.draf_dokumen_biaya d ON(d.perusahaan_id,d.id)=(c.perusahaan_id,c.dokumen_id)',
  'c.jurnal_id','NULL::text','NULL::text','c.dokumen_id','Pembayaran Biaya','/biaya/dokumen/',kind_field='c.jenis',reference='d.referensi'),
 Source(('terima_faktur_jasa','faktur_jasa'),
  'lajur.terima_faktur_jasa r JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(r.perusahaan_id,r.faktur_id)',
  'r.jurnal_id','NULL::text','NULL::text','r.faktur_id','Penerimaan Faktur Jasa','/penjualan/',reference='f.referensi'),
 Source(('koreksi_penerimaan_jasa','faktur_jasa'),
  'lajur.koreksi_penerimaan_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.faktur_id)',
  'k.pembalik_id','NULL::text','NULL::text','k.faktur_id','Penerimaan Faktur Jasa','/penjualan/','balik',reference='f.referensi'),
 Source(('pembayaran_pembelian',),'lajur.pembayaran_pembelian p',
  'p.jurnal_id','NULL::text','NULL::text','p.tagihan_id','Pembayaran Pembelian','/pembelian/tagihan/',kind_field='p.jenis',reference='p.referensi'),
 Source(('posting_dokumen_biaya','draf_dokumen_biaya','koreksi_dokumen_biaya'),
  'lajur.posting_dokumen_biaya p JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(p.perusahaan_id,p.id) LEFT JOIN lajur.koreksi_dokumen_biaya k ON (k.perusahaan_id,k.pengganti_id)=(p.perusahaan_id,p.id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(p.perusahaan_id,COALESCE(k.akar_id,p.id))',
  'p.jurnal_id','r.nomor','d.nomor','r.id','Biaya','/biaya/dokumen/',reference='d.referensi'),
 Source(('koreksi_dokumen_biaya','draf_dokumen_biaya'),
  'lajur.koreksi_dokumen_biaya k JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(k.perusahaan_id,k.asal_id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)',
  'k.jurnal_pembalik','r.nomor','d.nomor','r.id','Biaya','/biaya/dokumen/','balik',reference='d.referensi'),
 Source(('jurnal_penghapusan_biaya','penghapusan_biaya','draf_dokumen_biaya'),
  'lajur.jurnal_penghapusan_biaya x JOIN lajur.penghapusan_biaya h ON (h.perusahaan_id,h.id)=(x.perusahaan_id,x.penghapusan_id) JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(h.perusahaan_id,h.dokumen_id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id)',
  'x.jurnal_id','r.nomor',"CASE WHEN x.jenis='biaya' THEN d.nomor ELSE r.nomor END",'r.id','Biaya','/biaya/dokumen/','balik',reference="CASE WHEN x.jenis='biaya' THEN d.referensi ELSE NULL::text END"),
 Source(('faktur_jasa','koreksi_faktur_jasa'),
  'lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON (k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(f.perusahaan_id,COALESCE(k.akar_id,f.id))',
  'f.jurnal_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/',reference='f.referensi'),
 Source(('koreksi_faktur_jasa','faktur_jasa'),
  'lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON (f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)',
  'k.pembalik_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/','balik',reference='f.referensi'),
 Source(('penghapusan_faktur_jasa','faktur_jasa'),
  'lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON (f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id)',
  'h.pembalik_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/','balik',reference='f.referensi'),
 Source(('saldo_awal_stok',),'lajur.saldo_awal_stok s','s.jurnal_id','s.nomor','s.nomor','s.id','Saldo Awal','/persediaan/saldo-awal/',reference='s.referensi'),
 Source(('saldo_awal_stok',),'lajur.saldo_awal_stok s','s.pembalik_id','s.nomor','s.nomor','s.id','Saldo Awal','/persediaan/saldo-awal/','balik',reference='s.referensi'),
 Source(('pembelian_barang_stok',),'lajur.pembelian_barang_stok p','p.jurnal_id','p.nomor','p.nomor','p.id','Tagihan Pembelian','/pembelian/tagihan/',kind_field='p.jenis',reference='p.referensi'),
 Source(('konversi_produk',),'lajur.konversi_produk k','k.jurnal_id','k.nomor','k.nomor','k.id','Konversi Produk','/manufaktur/konversi/',reference='k.referensi'),
 Source(('koreksi_konversi_produk','konversi_produk'),
  'lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON (k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id)',
  'x.jurnal_id','k.nomor','k.nomor','k.id','Konversi Produk','/manufaktur/konversi/','balik',reference='k.referensi'),
 Source(('faktur_barang_stok',),'lajur.faktur_barang_stok f','f.jurnal_id','f.nomor','f.nomor','f.id','Faktur Barang','/penjualan/barang/',reference='f.referensi'),
 Source(('jurnal_manual',),'lajur.jurnal_manual m','m.jurnal_id','m.nomor','m.nomor','m.akar_id','Jurnal Manual','/jurnal-manual/',reference='m.referensi'),
 Source(('jurnal_manual',),'lajur.jurnal_manual b JOIN lajur.jurnal_manual p ON (p.perusahaan_id,p.id)=(b.perusahaan_id,b.asal_id)',
  'b.pembalik_id','p.nomor','p.nomor','b.akar_id','Jurnal Manual','/jurnal-manual/','balik',reference='p.referensi'),
)

def resolve(conn,journals):
    if not journals:return {}
    names=sorted({'lajur.'+n for s in SOURCES for n in s.tables})
    readable=dict(conn.execute("SELECT n,CASE WHEN to_regclass(n) IS NULL THEN false ELSE has_table_privilege(n,'SELECT') END FROM unnest(%s::text[]) t(n)",(names,)).fetchall())
    specs=[s for s in SOURCES if all(readable.get('lajur.'+n,False) for n in s.tables)]
    if not specs:
        from .nomor_jurnal import enrich
        return enrich(conn,journals,{})
    parts=[];params=[]
    # UNION column4 also carries compound order/dp paths; normalize only that
    # URL component to text. Journal UUID keys and stored numbers stay typed.
    for s in specs:
        action="CASE WHEN "+s.kind_field+"='balik' THEN 'balik' ELSE %s::text END" if s.kind_field else '%s::text'
        parts.append('SELECT '+s.journal+' AS jurnal,'+s.number+' AS nomor,'+s.physical+' AS nomor_versi,'+'('+s.document+')::text AS dokumen,%s::text AS label,%s::text AS path,'+action+' AS aksi,'+(s.reference or 'NULL::text')+' AS referensi_sumber FROM '+s.clause+' WHERE '+s.journal+'=ANY(%s::uuid[])')
        params.extend((s.label,s.path,s.kind,list(journals)))
    sql=' UNION ALL '.join(parts)
    result={}
    for journal,number,physical,document,label,path,kind,reference in conn.execute(sql,params).fetchall():
        row=dict(nomor=number,nomor_versi=physical,sumber=(label,path+str(document)),aksi=kind,referensi_sumber=reference)
        if journal in result and result[journal]!=row:raise ValueError('Hubungan nomor sumber jurnal tidak konsisten.')
        result[journal]=row
    from .nomor_jurnal import enrich
    return enrich(conn,journals,result)
