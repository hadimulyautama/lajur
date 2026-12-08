"""Typed evidence metadata and append-only reviews; no document bytes or GL writer."""
from . import aset_adapter62 as release62
from uuid import UUID
import hashlib,json
from psycopg.types.json import Jsonb
from .aset_nonstok import Invalid,parse_date
FIELDS={'catat':('jenis','nomor','digest','tanggal_serah_terima','tanggal_diterima','referensi','mengganti'),'terima':('penguasaan','tanggal_penguasaan','referensi_review'),'review':('penguasaan','tanggal_penguasaan','referensi_review'),'tolak':('alasan',),'cabut':('alasan',)}
LABELS={'catat':'Catat bukti dokumen','terima':'Terima bukti dan catat review','review':'Koreksi atau lengkapi review','tolak':'Tolak bukti','cabut':'Cabut bukti beralasan'}
STATUS={'draf':'Draf bukti','diterima':'Bukti diterima','ditolak':'Bukti ditolak','dicabut':'Bukti dicabut'}

def parse(form,action,*,source=None):
    if action not in FIELDS:raise Invalid('Tindakan bukti tidak tersedia.')
    pairs=list(form.multi_items());expected=set(FIELDS[action]+('csrf','company','permintaan','event','revisi'))
    if len(pairs)!=len(expected)or{k for k,v in pairs}!=expected or any(type(v)is not str for k,v in pairs):raise Invalid('Field bukti tidak sesuai atau berulang.')
    v=dict(pairs)
    try:
        for k in ('company','permintaan','event'):v[k]=str(UUID(v[k]))
        if not v['revisi'].isdigit()or not 0<=int(v['revisi'])<2147483647:raise ValueError
        data={k:v[k].strip()for k in FIELDS[action]}
        for k,value in data.items():
            if len(value)>240 or any(ord(c)<32 or 127<=ord(c)<=159 for c in value):raise ValueError
        for k in ('tanggal_serah_terima','tanggal_diterima','tanggal_penguasaan'):
            if k in data:data[k]=parse_date(data[k]).isoformat()if data[k]else''
        if data.get('mengganti'):data['mengganti']=str(UUID(data['mengganti']))
        if action in('terima','review')and data['penguasaan']!='belum_jelas'and not release62.token(data['penguasaan'],'terverifikasi','terverifikasi_skenario'):raise ValueError
        if action=='catat'and not data['digest']and release62.configured():
            if source is None:raise ValueError
            metadata=dict(perusahaan=v['company'],perolehan=str(UUID(str(source))),data={k:value for k,value in data.items()if k!='digest'})
            data['digest']=hashlib.sha256(json.dumps(metadata,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
            v['digest']=data['digest']
    except ValueError:raise Invalid('Periksa identitas, tanggal dan isian bukti.')from None
    return v,data

def store(c,order,ident,action,v,data):
    return c.execute(release62.sql(c,'SELECT lajur.simpan_penerimaan_aset_kandidat(%s,%s,%s,%s,%s,%s,%s)'),(order,ident,UUID(v['event']),UUID(v['permintaan']),int(v['revisi']),action,Jsonb(data))).fetchone()[0]

def get(c,order,ident):
    r=c.execute('SELECT to_jsonb(b),to_jsonb(a)FROM lajur.bukti_penerimaan_aset_kandidat b JOIN LATERAL(SELECT e.* FROM lajur.audit_penerimaan_aset_kandidat e WHERE(e.perusahaan_id,e.bukti_id)=(b.perusahaan_id,b.id)ORDER BY revisi DESC LIMIT 1)a ON true WHERE(b.perolehan_id,b.id)=(%s,%s)',(order,ident)).fetchone()
    return dict(bukti=r[0],audit=r[1])if r else None
