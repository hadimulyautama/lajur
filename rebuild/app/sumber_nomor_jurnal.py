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

SOURCES=(
 Source(('posting_dokumen_biaya','draf_dokumen_biaya','koreksi_dokumen_biaya'),
  'lajur.posting_dokumen_biaya p JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(p.perusahaan_id,p.id) LEFT JOIN lajur.koreksi_dokumen_biaya k ON (k.perusahaan_id,k.pengganti_id)=(p.perusahaan_id,p.id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(p.perusahaan_id,COALESCE(k.akar_id,p.id))',
  'p.jurnal_id','r.nomor','d.nomor','r.id','Biaya','/biaya/dokumen/'),
 Source(('koreksi_dokumen_biaya','draf_dokumen_biaya'),
  'lajur.koreksi_dokumen_biaya k JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(k.perusahaan_id,k.asal_id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)',
  'k.jurnal_pembalik','r.nomor','d.nomor','r.id','Biaya','/biaya/dokumen/','balik'),
 Source(('jurnal_penghapusan_biaya','penghapusan_biaya','draf_dokumen_biaya'),
  'lajur.jurnal_penghapusan_biaya x JOIN lajur.penghapusan_biaya h ON (h.perusahaan_id,h.id)=(x.perusahaan_id,x.penghapusan_id) JOIN lajur.draf_dokumen_biaya d ON (d.perusahaan_id,d.id)=(h.perusahaan_id,h.dokumen_id) JOIN lajur.draf_dokumen_biaya r ON (r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id)',
  'x.jurnal_id','r.nomor',"CASE WHEN x.jenis='biaya' THEN d.nomor ELSE r.nomor END",'r.id','Biaya','/biaya/dokumen/','balik'),
 Source(('faktur_jasa','koreksi_faktur_jasa'),
  'lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON (k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(f.perusahaan_id,COALESCE(k.akar_id,f.id))',
  'f.jurnal_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/'),
 Source(('koreksi_faktur_jasa','faktur_jasa'),
  'lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON (f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)',
  'k.pembalik_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/','balik'),
 Source(('penghapusan_faktur_jasa','faktur_jasa'),
  'lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON (f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) JOIN lajur.faktur_jasa r ON (r.perusahaan_id,r.id)=(h.perusahaan_id,h.akar_id)',
  'h.pembalik_id','r.nomor','f.nomor','r.id','Faktur Jasa','/penjualan/','balik'),
 Source(('saldo_awal_stok',),'lajur.saldo_awal_stok s','s.jurnal_id','s.nomor','s.nomor','s.id','Saldo Awal','/persediaan/saldo-awal/'),
 Source(('saldo_awal_stok',),'lajur.saldo_awal_stok s','s.pembalik_id','s.nomor','s.nomor','s.id','Saldo Awal','/persediaan/saldo-awal/','balik'),
 Source(('pembelian_barang_stok',),'lajur.pembelian_barang_stok p','p.jurnal_id','p.nomor','p.nomor','p.id','Tagihan Pembelian','/pembelian/tagihan/',kind_field='p.jenis'),
 Source(('konversi_produk',),'lajur.konversi_produk k','k.jurnal_id','k.nomor','k.nomor','k.id','Konversi Produk','/manufaktur/konversi/'),
 Source(('koreksi_konversi_produk','konversi_produk'),
  'lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON (k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id)',
  'x.jurnal_id','k.nomor','k.nomor','k.id','Konversi Produk','/manufaktur/konversi/','balik'),
 Source(('faktur_barang_stok',),'lajur.faktur_barang_stok f','f.jurnal_id','f.nomor','f.nomor','f.id','Faktur Barang','/penjualan/barang/'),
)

def resolve(conn,journals):
    if not journals:return {}
    names=sorted({'lajur.'+n for s in SOURCES for n in s.tables})
    readable=dict(conn.execute("SELECT n,has_table_privilege(n,'SELECT') FROM unnest(%s::text[]) t(n)",(names,)).fetchall())
    specs=[s for s in SOURCES if all(readable.get('lajur.'+n,False) for n in s.tables)]
    if not specs:return {}
    parts=[];params=[]
    for s in specs:
        action="CASE WHEN "+s.kind_field+"='balik' THEN 'balik' ELSE %s::text END" if s.kind_field else '%s::text'
        parts.append('SELECT '+s.journal+' AS jurnal,'+s.number+' AS nomor,'+s.physical+' AS nomor_versi,'+s.document+' AS dokumen,%s::text AS label,%s::text AS path,'+action+' AS aksi FROM '+s.clause+' WHERE '+s.journal+'=ANY(%s::uuid[])')
        params.extend((s.label,s.path,s.kind,list(journals)))
    sql=' UNION ALL '.join(parts)
    result={}
    for journal,number,physical,document,label,path,kind in conn.execute(sql,params).fetchall():
        row=dict(nomor=number,nomor_versi=physical,sumber=(label,path+str(document)),aksi=kind)
        if journal in result and result[journal]!=row:raise ValueError('Hubungan nomor sumber jurnal tidak konsisten.')
        result[journal]=row
    return result
