"""Manual journal contract; canonical ledger remains the only balance source."""
from .list_paging import history_sql,page as list_page
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from datetime import date,datetime
from zoneinfo import ZoneInfo
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from .jurnal import JurnalTidakValid,validasi_baris
from .isian_tanggal import parse
BASE='/jurnal-manual'
GENERAL_BASE='/jurnal-umum'
Invalid=JurnalTidakValid
FIELDS=('tanggal','nomor','referensi','baris')
def today():return datetime.now(ZoneInfo('Asia/Jakarta')).date()
def clean(value,label,limit):
    if not isinstance(value,str) or len(value)>limit or re.search(r'[\x00-\x1f\x7f-\x9f]',value):
        raise Invalid(label+' tidak valid.')
    return value.strip()
def payload(values):
    try:day=parse(values['tanggal'])
    except (ValueError,TypeError):raise Invalid('Isi Tanggal Transaksi dengan format tanggal-bulan-tahun.') from None
    if not date(1900,1,1)<=day<=date(9999,12,31):raise Invalid('Tanggal transaksi di luar batas.')
    rows=values['baris']
    if not isinstance(rows,list) or not 2<=len(rows)<=50 or any(not isinstance(r,dict) for r in rows):raise Invalid('Isi2 sampai50 baris jurnal.')
    descriptions=[clean(r.get('deskripsi'),'Deskripsi baris '+str(i+1),500) for i,r in enumerate(rows)]
    lines=validasi_baris([dict(akun=clean(r.get('akun'),'Akun',200),debit=r.get('debit') or '0',kredit=r.get('kredit') or '0') for r in rows])
    return dict(tanggal=day.isoformat(),nomor=clean(values['nomor'],'Nomor',80),referensi=clean(values['referensi'],'Referensi',500),
        baris=[dict(akun=r.akun,deskripsi=d,debit=r.debit,kredit=r.kredit) for r,d in zip(lines,descriptions,strict=True)])
def amount(value):return f'{value//100}.{value%100:02d}'
def values_from(row):
    return dict(tanggal=row['tanggal'].isoformat(),nomor=row['nomor'],referensi=row['referensi'],
        baris=[dict(r,debit=amount(r['debit']),kredit=amount(r['kredit'])) for r in row['baris']])
def form_values(data):
    allowed={'csrf','company','permintaan','revisi','tanggal','nomor','referensi','akun','deskripsi','debit','kredit','aksi'}
    if set(data)-allowed:raise Invalid('Isian jurnal tidak dikenal.')
    for key in allowed-{'akun','deskripsi','debit','kredit'}:
        if len(data.getlist(key))>1:raise Invalid('Isian jurnal berulang tidak valid.')
    cols=[data.getlist(k) for k in ('akun','deskripsi','debit','kredit')]
    if len({len(c) for c in cols})!=1 or not 2<=len(cols[0])<=50:raise Invalid('Isi2 sampai50 baris jurnal.')
    return dict(tanggal=data.get('tanggal',''),nomor=data.get('nomor',''),referensi=data.get('referensi',''),
        baris=[dict(zip(('akun','deskripsi','debit','kredit'),r,strict=True)) for r in zip(*cols,strict=True)],
        csrf=data.get('csrf',''),company=data.get('company',''),permintaan=data.get('permintaan',''),revisi=data.get('revisi','0'),aksi=data.get('aksi','simpan'))
COLUMNS='id,akar_id,versi,aksi,tanggal,nomor,referensi,baris,jurnal_id,pembalik_id,asal_id,waktu,permintaan_id,payload'
def rows(cursor):return [dict(zip(COLUMNS.split(','),r,strict=True)) for r in cursor.fetchall()]
def source(conn,root):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE akar_id=%s ORDER BY versi DESC LIMIT 1',(root,)))
    return found[0] if found else None
def history(conn,root):return rows(conn.execute(history_sql('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE akar_id=%s ORDER BY versi DESC LIMIT 100','versi_page'),(root,list_offset(list_page('versi_page')))))
def receipt(conn,key,actor):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_manual WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)))
    return found[0] if found else None
LIST_COLUMNS='id,akar_id,nomor,referensi,tanggal,baris,aksi,jenis,waktu'
# All versions participate in the anti-join: a reversed source is not a new
# legacy journal. Recurring occurrences already belong to jurnal_manual.
LIST_SQL="""
SELECT * FROM (
 SELECT m.id,m.akar_id,m.nomor,m.referensi,m.tanggal,m.baris,m.aksi,
        'manual'::text AS jenis,m.waktu
 FROM lajur.jurnal_manual m
 WHERE NOT EXISTS(SELECT FROM lajur.jurnal_manual n
   WHERE n.perusahaan_id=m.perusahaan_id AND n.akar_id=m.akar_id AND n.versi>m.versi)
 UNION ALL
 SELECT d.id,d.id AS akar_id,NULL::text AS nomor,d.keterangan AS referensi,
        NULL::date AS tanggal,d.baris,'draf'::text AS aksi,
        'lama'::text AS jenis,d.diperbarui_pada AS waktu
 FROM lajur.draf d
 WHERE d.diarsipkan_pada IS NULL AND NOT EXISTS(SELECT FROM lajur.jurnal j
   WHERE (j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id))
) daftar ORDER BY waktu DESC,id DESC,jenis LIMIT 51 OFFSET %s
"""
GENERAL_SQL="""
WITH picked AS (
 SELECT id,perusahaan_id,diposting_pada FROM lajur.jurnal
 ORDER BY diposting_pada DESC,id DESC LIMIT 51 OFFSET %s
)
SELECT j.id,j.id AS akar_id,COALESCE(m.nomor,prev.nomor) AS nomor,
       COALESCE(m.referensi,prev.referensi,j.keterangan) AS referensi,j.tanggal,l.baris,
       CASE WHEN b.id IS NOT NULL THEN 'balik' ELSE 'buat' END AS aksi,
       'canonical'::text AS jenis,j.diposting_pada AS waktu
FROM picked p
JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(p.perusahaan_id,p.id)
JOIN LATERAL (SELECT jsonb_agg(jsonb_build_object('akun',x.akun,'debit',x.debit,'kredit',x.kredit) ORDER BY x.urutan) AS baris
 FROM lajur.baris_jurnal x WHERE (x.perusahaan_id,x.jurnal_id)=(j.perusahaan_id,j.id)) l ON true
LEFT JOIN lajur.jurnal_manual m ON (m.perusahaan_id,m.jurnal_id)=(j.perusahaan_id,j.id)
LEFT JOIN lajur.jurnal_manual b ON (b.perusahaan_id,b.pembalik_id)=(j.perusahaan_id,j.id)
LEFT JOIN lajur.jurnal_manual prev ON (prev.perusahaan_id,prev.id)=(b.perusahaan_id,b.asal_id)
ORDER BY j.diposting_pada DESC,j.id DESC
"""
def general_listing(conn,page=1):
    if not 1<=page<=10000:raise Invalid('Halaman tidak valid.')
    found=[dict(zip(LIST_COLUMNS.split(','),r,strict=True)) for r in conn.execute(list_sql(GENERAL_SQL),(list_offset(page),)).fetchall()]
    from .sumber_nomor_jurnal import resolve
    from .nomor_jurnal import gate as numbers,FIELDS
    sources=resolve(conn,[r['id'] for r in found if numbers.configured() or not r['nomor']])
    for row in found:
        if row['id'] in sources:
            meta=sources[row['id']]
            row.update({k:v for k,v in meta.items() if not row['nomor'] or k in FIELDS})
    return found

def canonical(conn,ident):
    found=conn.execute("""SELECT d.id,j.keterangan,(SELECT jsonb_agg(jsonb_build_object('akun',x.akun,'debit',x.debit,'kredit',x.kredit) ORDER BY x.urutan) FROM lajur.baris_jurnal x WHERE (x.perusahaan_id,x.jurnal_id)=(j.perusahaan_id,j.id)),d.revisi,j.id,j.tanggal
     FROM lajur.jurnal j JOIN lajur.draf d ON (d.perusahaan_id,d.id)=(j.perusahaan_id,j.draf_id)
     WHERE j.id=%s""",(ident,)).fetchone()
    if not found:return None
    result=dict(zip(('id','referensi','baris','revisi','jurnal_id','tanggal'),found,strict=True))
    managed=conn.execute('SELECT m.akar_id,CASE WHEN m.pembalik_id=%s THEN p.nomor ELSE m.nomor END,m.pembalik_id=%s FROM lajur.jurnal_manual m LEFT JOIN lajur.jurnal_manual p ON (p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.jurnal_id=%s OR m.pembalik_id=%s LIMIT 1',(ident,ident,ident,ident)).fetchone()
    if managed:result.update(nomor=managed[1],sumber=('Jurnal Manual',BASE+'/'+str(managed[0])),pembalik=managed[2])
    else:
        from .sumber_nomor_jurnal import resolve
        source=resolve(conn,[ident]).get(ident)
        if source:result.update(source,pembalik=source['aksi']=='balik')
        else:result['sumber']=legacy_origin(conn,ident)
    if managed:
        from .nomor_jurnal import enrich
        result=enrich(conn,[ident],{ident:result})[ident]
    return result

def listing(conn,page=1):
    if not 1<=page<=10000:raise Invalid('Halaman tidak valid.')
    return [dict(zip(LIST_COLUMNS.split(','),r,strict=True)) for r in conn.execute(list_sql(LIST_SQL),(list_offset(page),)).fetchall()]

def legacy(conn,ident):
    # RLS applies to both relations. A historical manual source redirects to
    # its logical root, even when its latest version has been deleted.
    managed=conn.execute('SELECT akar_id FROM lajur.jurnal_manual WHERE jurnal_id=%s OR pembalik_id=%s LIMIT 1',(ident,ident)).fetchone()
    if managed:return dict(manual_root=managed[0])
    found=conn.execute("""SELECT d.id,d.keterangan,d.baris,d.revisi,j.id,j.tanggal
       FROM lajur.draf d LEFT JOIN lajur.jurnal j
       ON (j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)
       WHERE d.id=%s AND d.diarsipkan_pada IS NULL""",(ident,)).fetchone()
    if not found:return None
    result=dict(zip(('id','referensi','baris','revisi','jurnal_id','tanggal'),found,strict=True))
    result['sumber']=legacy_origin(conn,result['jurnal_id']) if result['jurnal_id'] else None
    return result

# Explicit module relationships only; never infer ownership from description,
# number prefixes, UUID shape or account mappings.
ORIGINS=(
 ('posting_dokumen_biaya','jurnal_id','id','Biaya','/biaya/dokumen/'),
 ('pembayaran_item_biaya','jurnal_id','dokumen_id','Biaya','/biaya/dokumen/'),
 ('koreksi_dokumen_biaya','jurnal_pembalik','asal_id','Biaya','/biaya/dokumen/'),
 ('penghapusan_biaya h JOIN lajur.jurnal_penghapusan_biaya x ON (h.perusahaan_id,h.id)=(x.perusahaan_id,x.penghapusan_id)','x.jurnal_id','h.dokumen_id','Biaya','/biaya/dokumen/'),
 ('koreksi_pembayaran_item x JOIN lajur.pembayaran_item_biaya p ON (x.perusahaan_id,x.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)','x.jurnal_id','p.dokumen_id','Biaya','/biaya/dokumen/'),
 ('biaya_terutang','jurnal_id','id','Biaya terutang lama','/biaya-terutang/'),
 ('pembayaran_biaya_terutang','jurnal_id','biaya_id','Biaya terutang lama','/biaya-terutang/'),
 ('pembalikan_biaya_terutang','jurnal_id','biaya_id','Biaya terutang lama','/biaya-terutang/'),
 ('faktur_jasa','jurnal_id','id','Faktur Jasa','/penjualan/'),
 ('terima_faktur_jasa','jurnal_id','faktur_id','Penerimaan Faktur Jasa','/penjualan/'),
 ('koreksi_penerimaan_jasa','pembalik_id','faktur_id','Penerimaan Faktur Jasa','/penjualan/'),
 ('koreksi_faktur_jasa','pembalik_id','asal_id','Faktur Jasa','/penjualan/'),
 ('penghapusan_faktur_jasa','pembalik_id','asal_id','Faktur Jasa','/penjualan/'),
 ('saldo_awal_stok','jurnal_id','id','Saldo Awal Stok','/persediaan/saldo-awal/'),
 ('saldo_awal_stok','pembalik_id','id','Saldo Awal Stok','/persediaan/saldo-awal/'),
 ('pembelian_barang_stok','jurnal_id','id','Tagihan Pembelian','/pembelian/tagihan/'),
 ('pembayaran_pembelian','jurnal_id','tagihan_id','Pembayaran Pembelian','/pembelian/tagihan/'),
 ('konversi_produk','jurnal_id','id','Konversi Produk','/manufaktur/konversi/'),
 ('koreksi_konversi_produk','jurnal_id','asal_id','Konversi Produk','/manufaktur/konversi/'),
 ('faktur_barang_stok','jurnal_id','id','Faktur Barang','/penjualan/barang/'),
)
def legacy_origin(conn,journal):
    # Some module internals are deliberately not SELECT-granted to web roles.
    # Do not widen those grants merely to decorate this read-only page.
    dependencies=[re.findall(r'(?:^|JOIN lajur\.)([a-z_]+)',spec[0]) for spec in ORIGINS]
    names=sorted({'lajur.'+name for group in dependencies for name in group})
    readable=dict(conn.execute("SELECT n,has_table_privilege(n,'SELECT') FROM unnest(%s::text[]) t(n)",(names,)).fetchall())
    specs=[spec for spec,group in zip(ORIGINS,dependencies,strict=True) if all(readable.get('lajur.'+name,False) for name in group)]
    if not specs:return None
    sql=' UNION ALL '.join('SELECT %s::text AS label,%s::text AS path,'+doc+' AS dokumen FROM lajur.'+table+' WHERE '+field+'=%s' for table,field,doc,_,_ in specs)
    params=tuple(v for _,_,_,label,path in specs for v in (label,path,journal))
    row=conn.execute('SELECT label,path,dokumen FROM ('+sql+') sumber LIMIT 1',params).fetchone()
    return (row[0],row[1]+str(row[2])) if row else None

def display_total(lines):
    # Legacy staging allowed arbitrary JSON arrays. A bad historical draft
    # must not break the whole list or display a fabricated amount.
    if not isinstance(lines,list) or not lines:return None
    if any(not isinstance(r,dict) or any(type(r.get(k)) is not int or not 0<=r[k]<=100000000000000 for k in ('debit','kredit')) for r in lines):return None
    total=sum(r['debit'] for r in lines)
    return total if total<=100000000000000 else None

def legacy_problem(lines):
    total=display_total(lines)
    if total is None or not 2<=len(lines)<=50:return 'Periksa baris jurnal: isi 2 sampai 50 baris dengan nominal yang sah.'
    if any(not isinstance(r.get('akun'),str) or not r['akun'].strip() or (r['debit']>0)==(r['kredit']>0) or max(r['debit'],r['kredit'])>100000000000000 for r in lines):return 'Setiap baris harus memiliki akun dan tepat satu nilai debit atau kredit.'
    if not 0<total<=100000000000000 or total!=sum(r['kredit'] for r in lines):return 'Debit dan kredit belum seimbang. Draf tidak dapat diposting.'
    return ''

def accounts(conn,selected=()):
    return conn.execute('SELECT kode,nama,aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.induk_kode=r.kode AND c.aktif) FROM lajur.rekening r WHERE aktif OR kode=ANY(%s) ORDER BY kode LIMIT 2001',(list(selected),)).fetchall()
def period_reason(conn,row):
    found=conn.execute('SELECT lajur.periode_jurnal_manual35(%s)',(row['tanggal'],)).fetchone()
    return '' if found==(True,) else 'Periode tanggal jurnal terkunci atau tidak tersedia.'
def store(conn,root,values,kind):
    try:key=UUID(values['permintaan']);revision=int(values['revisi'])
    except (ValueError,TypeError):raise Invalid('Identitas atau revisi permintaan tidak valid.') from None
    if str(revision)!=values['revisi'] or revision<0:raise Invalid('Revisi tidak valid.')
    return conn.execute('SELECT lajur.simpan_jurnal_manual35(%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(payload(values)))).fetchone()[0]
