"""Explicit book-plan candidate. No fiscal mapping, scheduler or journal writer."""
from datetime import date
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from .jurnal import nilai_minor
from .isian_tanggal import parse as parse_date

class Invalid(ValueError):pass
FIELDS={'mulai':('pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan'),
        'hentikan':('efektif','kejadian','referensi','alasan','prorata')}
LABELS={'mulai':'Tetapkan mulai buku','hentikan':'Tetapkan penghentian permanen'}
SIGNATURE='lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)'

def day(s):
    if not isinstance(s,str)or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',s):raise Invalid('Tanggal wajib YYYY-MM-DD eksplisit.')
    try:return date.fromisoformat(s)
    except (ValueError,TypeError):raise Invalid('Tanggal wajib eksplisit dan sah.')from None

def month(d,offset):
    n=d.year*12+d.month-1+offset
    try:return date(n//12,n%12+1,1)
    except ValueError:raise Invalid('Jadwal melampaui rentang tanggal.')from None

def validate_start(v,basis,recognized,ready):
    if set(v)!=set(FIELDS['mulai'])or any(not isinstance(x,str)or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in x)for x in v.values()):raise Invalid('Isian mulai buku tidak sesuai.')
    start=day(v['mulai'])
    if v['metode']!='garis_lurus' or v['prorata']!='bulan_penuh' or v['kebijakan']!='fixture_buku_eksplisit':raise Invalid('Kombinasi kebijakan belum didukung; tidak diberi default HMU.')
    if not re.fullmatch(r'[0-9]{1,4}',v['umur_bulan'])or not 1<=int(v['umur_bulan'])<=1200:raise Invalid('Umur fixture harus1–1200 bulan.')
    if not re.fullmatch(r'[0-9]{1,15}',v['residu'])or not 0<=int(v['residu'])<basis:raise Invalid('Residu harus diisi eksplisit dan lebih kecil dari basis.')
    if ready is None or start<ready or start<recognized or start.day!=1:raise Invalid('Fixture bulan penuh memerlukan tanggal1, setelah pengakuan dan kesiapan faktual.')
    if not 1<=len(v['alasan'].strip())<=240:raise Invalid('Alasan wajib diisi.')
    month(start,int(v['umur_bulan']))
    return start,int(v['umur_bulan']),int(v['residu'])

def validate_stop(v,start,life,today):
    if set(v)!=set(FIELDS['hentikan'])or any(not isinstance(x,str)or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in x)for x in v.values()):raise Invalid('Isian penghentian tidak sesuai.')
    effective=day(v['efektif'])
    if v['prorata']!='batas_bulan' or effective.day!=1 or effective<=start:raise Invalid('Fixture penghentian memakai batas bulan eksplisit sesudah mulai.')
    if effective>today:raise Invalid('Penghentian fixture memerlukan kejadian yang sudah terjadi.')
    if v['kejadian']!='pelepasan_terverifikasi_fixture':raise Invalid('Alasan ini belum didukung; idle/jeda bukan penghentian.')
    if not all(1<=len(v[k].strip())<=240 for k in('referensi','alasan')):raise Invalid('Referensi kejadian dan alasan wajib diisi.')
    return effective

def schedule(v,basis,recognized,ready,*,stop=None,today=None):
    start,life,residual=validate_start(v,basis,recognized,ready);today=today or date.today()
    cutoff=validate_stop(stop,start,life,today)if stop else None
    depreciable=basis-residual;rows=[];previous=0
    for n in range(1,life+1):
        period=month(start,n-1)
        if cutoff and period>=cutoff:break
        # Round cumulative minor units HALF_UP; last cumulative equals basis-residual.
        cumulative=(2*depreciable*n+life)//(2*life)
        amount=cumulative-previous;previous=cumulative
        rows.append(dict(periode=period.isoformat()[:7],jumlah=amount,akumulasi=cumulative,nilai_buku=basis-cumulative))
    return dict(jenis='pratinjau_bukan_entry',mulai=start.isoformat(),status='Rencana dihentikan permanen — estimasi saja'if cutoff else'Terjadwal — belum dimulai'if today<start else'Rencana buku aktif — pratinjau estimasi',baris=rows,total=previous,nilai_akhir=basis-previous,residu=residual,berhenti=cutoff.isoformat()if cutoff else None)

def parse(data,action):
    if action not in FIELDS:raise Invalid('Tindakan tidak tersedia.')
    pairs=list(data.multi_items());keys=[k for k,v in pairs]
    if len(keys)!=len(set(keys))or set(keys)!=set(('csrf','company','permintaan','event',*FIELDS[action])):raise Invalid('Field formulir tidak sesuai.')
    v=dict(pairs)
    if any(not isinstance(x,str)or len(x)>300 for x in v.values()):raise Invalid('Isian tidak sah.')
    try:
        for k in('company','permintaan','event'):UUID(v[k])
        if action=='mulai':
            v['pengakuan_id']=str(UUID(v['pengakuan_id']));v['mulai']=parse_date(v['mulai']).isoformat();v['residu']=str(nilai_minor(v['residu']))
        else:v['efektif']=parse_date(v['efektif']).isoformat()
    except (ValueError,TypeError)as exc:raise Invalid('Identitas, tanggal atau nilai tidak sah.')from exc
    return v,{k:v[k]for k in FIELDS[action]}

def facts(c,asset):
    row=c.execute('SELECT id,nama,mode,tanggal_tiba,tanggal_siap FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()
    if not row:raise Invalid('Aset tidak ditemukan.')
    result=dict(zip(('id','nama','mode','tiba','siap'),row))
    result['sources']=c.execute("SELECT e.id,e.tanggal,e.jumlah,e.perolehan_id FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)WHERE h.aset_id=%s AND e.jenis='akui'AND e.penerimaan_id IS NOT NULL AND e.penerimaan_audit_id IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(e.perusahaan_id,e.id))",(asset,)).fetchall()
    plan=c.execute('SELECT to_jsonb(p)FROM lajur.rencana_susut_aset_kandidat p WHERE aset_id=%s',(asset,)).fetchone();result['plan']=plan[0]if plan else None
    result['audit']=c.execute('SELECT aksi,payload,pengguna_id,waktu,id FROM lajur.audit_rencana_susut_kandidat WHERE aset_id=%s ORDER BY waktu,id',(asset,)).fetchall()
    return result

def preview(state,v=None,today=None):
    plan=state['plan'];v=v or(plan['konfigurasi']if plan else None)
    if not v:return None
    try:source_id=UUID(v['pengakuan_id'])
    except(ValueError,TypeError,KeyError):raise Invalid('Identitas pengakuan tidak sah.')from None
    source=next((s for s in state['sources']if s[0]==source_id),None)
    if state['mode']!='dengan' or not source:raise Invalid('Rencana ditahan: pilihan buku atau pengakuan sumber sudah berubah. Perlu jalur koreksi berjejak.')
    stop=next((p['data']for a,p,*_ in state['audit']if a=='hentikan'),None)
    return schedule(v,source[2],source[1],state['siap'],stop=stop,today=today)

def store(c,asset,v,payload,action):
    return c.execute('SELECT '+SIGNATURE.split('(')[0]+'(%s,%s,%s,%s,%s)',(asset,UUID(v['event']),UUID(v['permintaan']),action,Jsonb(payload))).fetchone()[0]


def display(c,asset):
    from . import aset_susut_gate
    if not aset_susut_gate.enabled()or not aset_susut_gate.ready(c):return None
    state=facts(c,asset)
    if not state['plan']:return None
    try:status=preview(state)['status']
    except Invalid:status='Rencana buku ditahan — periksa sumber'
    return dict(tanggal=state['plan']['tanggal_mulai'],status=status)
