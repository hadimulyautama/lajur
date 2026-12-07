"""Nonposting supplier quote workflow extending the sole asset acquisition."""
from . import aset_adapter62 as release62
from uuid import UUID
from psycopg.types.json import Jsonb
from .aset_nonstok import Invalid,parse_date
from .jurnal import nilai_minor,JurnalTidakValid
BASE='/penawaran-aset'
FIELDS={'tambah':('aset','pemasok','nomor','tanggal','berlaku_sampai','uraian','nilai','mata_uang','alasan'),'setujui':('alasan',),'pesan':('perolehan','tanggal','referensi','alasan'),'tutup':('alasan',),'batal':('alasan',)}
COMMON=('csrf','company','permintaan','event','revisi')
LABELS={'tambah':'Catat penawaran pemasok','setujui':'Setujui dokumen penawaran','pesan':'Buat pesanan dari penawaran','tutup':'Tutup administratif','batal':'Batalkan penawaran'}
STATUS={'draf':'Draf','disetujui':'Disetujui','dipesan':'Pesanan sudah dibuat','ditutup':'Ditutup administratif','dibatalkan':'Dibatalkan'}

def parse(form,action):
    if action not in FIELDS:raise Invalid('Tindakan tidak tersedia.')
    pairs=list(form.multi_items());expected=set(COMMON+FIELDS[action])
    if len(pairs)!=len(expected)or{k for k,v in pairs}!=expected or any(type(v)is not str for k,v in pairs):raise Invalid('Field dokumen tidak sesuai atau berulang.')
    v=dict(pairs)
    try:
        for k in ('company','permintaan','event'):v[k]=str(UUID(v[k]))
        if not v['revisi'].isdigit():raise ValueError
        revision=int(v['revisi'])
        if not 0<=revision<2147483647:raise ValueError
        payload={k:v[k].strip()for k in FIELDS[action]}
        for k,value in payload.items():
            if len(value)>(1000 if k=='uraian'else 240)or any(ord(c)<32 or 127<=ord(c)<=159 for c in value):raise ValueError
        if not payload['alasan']:raise ValueError
        for k in ('aset','pemasok','perolehan'):
            if k in payload:payload[k]=str(UUID(payload[k]))
        for k in ('tanggal','berlaku_sampai'):
            if k in payload:payload[k]=parse_date(payload[k]).isoformat()if payload[k]else''
        if 'nilai'in payload:
            n=nilai_minor(payload['nilai'].replace(',','.'))
            if n<=0:raise ValueError
            payload['nilai']=str(n)
    except(ValueError,JurnalTidakValid):raise Invalid('Periksa sumber, tanggal, nominal dokumen dan bukti/alasan.')from None
    return v,payload,revision

def store(c,ident,v,payload,revision,action):
    return c.execute(release62.sql(c,'SELECT lajur.simpan_penawaran_aset_kandidat(%s,%s,%s,%s,%s,%s)'),(ident,UUID(v['event']),UUID(v['permintaan']),revision,action,Jsonb(payload))).fetchone()[0]

def get(c,ident):
    row=c.execute('''SELECT q.id,q.aset_id,q.pemasok_id,q.nomor,q.tanggal,q.berlaku_sampai,q.uraian,q.nilai,q.mata_uang,a.nama,k.nama,e.revisi,e.status,s.perolehan_id
 FROM lajur.penawaran_aset_kandidat q JOIN lajur.aset_register a ON(a.perusahaan_id,a.id)=(q.perusahaan_id,q.aset_id)
 JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(q.perusahaan_id,q.pemasok_id)
 JOIN LATERAL(SELECT revisi,status FROM lajur.audit_penawaran_aset_kandidat z WHERE(z.perusahaan_id,z.penawaran_id)=(q.perusahaan_id,q.id)ORDER BY revisi DESC LIMIT 1)e ON true
 LEFT JOIN lajur.asal_pesanan_aset_kandidat s ON(s.perusahaan_id,s.penawaran_id)=(q.perusahaan_id,q.id)WHERE q.id=%s''',(ident,)).fetchone()
    return dict(zip(('id','aset','pemasok','nomor','tanggal','expiry','uraian','nilai','mata_uang','nama','supplier','revisi','status','perolehan'),row))if row else None

def history(c,ident):return c.execute('SELECT revisi,aksi,status,alasan,waktu FROM lajur.audit_penawaran_aset_kandidat WHERE penawaran_id=%s ORDER BY revisi',(ident,)).fetchall()
