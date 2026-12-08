"""Explicit book-plan candidate. No fiscal mapping, scheduler or journal writer."""
from . import aset_adapter62 as release62
from datetime import date
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from .jurnal import nilai_minor
from .isian_tanggal import parse as parse_date
from .tampilan_tanggal import tanggal_tampil

class Invalid(ValueError):pass
FIELDS={'mulai':('pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan'),
        'hentikan':('efektif','kejadian','referensi','alasan','prorata')}
LABELS={'mulai':'Tetapkan mulai buku','hentikan':'Tetapkan penghentian permanen'}
SIGNATURE='lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)'
BOOKING_DAY=20

def day(s):
    if not isinstance(s,str)or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',s):raise Invalid('Tanggal wajib YYYY-MM-DD eksplisit.')
    try:return date.fromisoformat(s)
    except (ValueError,TypeError):raise Invalid('Tanggal wajib eksplisit dan sah.')from None

def month(d,offset):
    n=d.year*12+d.month-1+offset
    try:return date(n//12,n%12+1,1)
    except ValueError:raise Invalid('Jadwal melampaui rentang tanggal.')from None

def first_booking_date(start):
    """Formal convention: first day20 on/after the explicit manual start."""
    return month(start,1 if start.day>BOOKING_DAY else 0).replace(day=BOOKING_DAY)


def validate_start(v,basis,recognized,ready):
    if set(v)!=set(FIELDS['mulai'])or any(not isinstance(x,str)or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in x)for x in v.values()):raise Invalid('Isian mulai buku tidak sesuai.')
    start=day(v['mulai'])
    if v['metode']!='garis_lurus' or v['prorata']!='bulan_penuh' or not release62.token(v['kebijakan'],'buku_eksplisit','fixture_buku_eksplisit'):raise Invalid('Kombinasi kebijakan belum didukung; tidak diberi default HMU.')
    if not re.fullmatch(r'[0-9]{1,4}',v['umur_bulan'])or not 1<=int(v['umur_bulan'])<=1200:raise Invalid('Umur manfaat harus 1–1200 bulan.')
    if not re.fullmatch(r'[0-9]{1,15}',v['residu'])or not 0<=int(v['residu'])<basis:raise Invalid('Residu harus diisi eksplisit dan lebih kecil dari basis.')
    if ready is None or start<ready or start<recognized:raise Invalid('Tanggal mulai tidak boleh mendahului pengakuan atau kesiapan.')
    if not release62.configured()and start.day!=1:raise Invalid('Konvensi fixture bulan penuh memerlukan tanggal 1 sesudah pengakuan dan kesiapan.')
    if not 1<=len(v['alasan'].strip())<=240:raise Invalid('Alasan wajib diisi.')
    if release62.configured():month(first_booking_date(start),int(v['umur_bulan'])-1).replace(day=BOOKING_DAY)
    else:month(start,int(v['umur_bulan']))
    return start,int(v['umur_bulan']),int(v['residu'])

def validate_activation(v,basis,recognized,ready,activation_date):
    """Validate a NEW activation using an explicit server date, never local now.

    An already active schedule uses its persisted activation and SQL due reader;
    a late worker is not a new activation and must not call this guard again.
    """
    if type(activation_date)is not date:raise Invalid('Tanggal aktivasi dari server belum tersedia.')
    start,_,_=validate_start(v,basis,recognized,ready)
    first=first_booking_date(start)if release62.configured()else start
    if first<activation_date:
        raise Invalid('Tanggal buku pertama '+tanggal_tampil(first)+' mendahului tanggal aktivasi '+tanggal_tampil(activation_date)+'. Aktivasi ditahan; tanggal tidak dipindahkan otomatis.')
    return first


def validate_stop(v,start,life,today):
    if set(v)!=set(FIELDS['hentikan'])or any(not isinstance(x,str)or any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in x)for x in v.values()):raise Invalid('Isian penghentian tidak sesuai.')
    effective=day(v['efektif'])
    if release62.configured():
        if v['prorata']!='batas_jadwal'or effective<start:raise Invalid('Tanggal penghentian tidak boleh mendahului tanggal mulai; penjadwalan tanggal 20 mengikuti batas ini.')
    else:
        if v['prorata']!='batas_bulan'or effective.day!=1 or effective<=start:raise Invalid('Penghentian fixture memakai batas bulan eksplisit sesudah mulai.')
        if effective>today:raise Invalid('Penghentian fixture memerlukan kejadian yang sudah terjadi.')
    if not release62.token(v['kejadian'],'penghentian_permanen','pelepasan_terverifikasi_fixture'):raise Invalid('Alasan ini belum didukung; idle/jeda bukan penghentian.')
    if not all(1<=len(v[k].strip())<=240 for k in('referensi','alasan')):raise Invalid('Referensi kejadian dan alasan wajib diisi.')
    return effective

def schedule(v,basis,recognized,ready,*,stop=None,today=None,activation_date=None):
    start,life,residual=validate_start(v,basis,recognized,ready)
    formal=release62.configured();clock=today if today is not None else(None if formal else date.today())
    cutoff=validate_stop(stop,start,life,clock)if stop else None
    first=first_booking_date(start)if formal else start
    depreciable=basis-residual;rows=[];previous=0
    for n in range(1,life+1):
        period=month(first,n-1);bookdate=period.replace(day=BOOKING_DAY)if formal else period
        if cutoff and bookdate>=cutoff:break
        # Round cumulative minor units HALF_UP; last cumulative equals basis-residual.
        cumulative=(2*depreciable*n+life)//(2*life)
        amount=cumulative-previous;previous=cumulative
        row=dict(periode=period.isoformat()[:7],jumlah=amount,akumulasi=cumulative,nilai_buku=basis-cumulative)
        if formal:row['tanggal_buku']=bookdate.isoformat()
        rows.append(row)
    status=('Pratinjau sampai tanggal penghentian'if cutoff else'Pratinjau penyusutan — belum membuktikan aktivasi Sistem')if formal else('Rencana dihentikan permanen — estimasi saja'if cutoff else'Terjadwal — belum dimulai'if clock<start else'Rencana buku aktif — pratinjau estimasi')
    result=dict(jenis='pratinjau_bukan_entry',mulai=start.isoformat(),status=status,baris=rows,total=previous,nilai_akhir=basis-previous,residu=residual,berhenti=cutoff.isoformat()if cutoff else None)
    if formal:
        result.update(tanggal_buku_pertama=first.isoformat(),hari_penjurnalan=BOOKING_DAY,
                      mulai_setelah_tanggal_20=start.day>BOOKING_DAY,aktivasi_ditahan=False,alasan_aktivasi='')
        if activation_date is not None:
            try:validate_activation(v,basis,recognized,ready,activation_date)
            except Invalid as exc:result.update(aktivasi_ditahan=True,alasan_aktivasi=str(exc))
    return result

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
    if release62.formal(c):result['server_today']=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
    return result

def preview(state,v=None,today=None):
    plan=state['plan'];new_activation=v is not None;v=v or(plan['konfigurasi']if plan else None)
    if not v:return None
    try:source_id=UUID(v['pengakuan_id'])
    except(ValueError,TypeError,KeyError):raise Invalid('Identitas pengakuan tidak sah.')from None
    source=next((s for s in state['sources']if s[0]==source_id),None)
    if state['mode']!='dengan' or not source:raise Invalid('Rencana ditahan: pilihan buku atau pengakuan sumber sudah berubah. Perlu jalur koreksi berjejak.')
    stop=next((p['data']for a,p,*_ in state['audit']if a=='hentikan'),None)
    return schedule(v,source[2],source[1],state['siap'],stop=stop,today=today,activation_date=state.get('server_today')if new_activation else None)

def store(c,asset,v,payload,action):
    return c.execute(release62.sql(c,'SELECT '+SIGNATURE.split('(')[0]+'(%s,%s,%s,%s,%s)'),(asset,UUID(v['event']),UUID(v['permintaan']),action,Jsonb(payload))).fetchone()[0]


def display(c,asset):
    from . import aset_susut_gate
    if not aset_susut_gate.enabled()or not aset_susut_gate.ready(c):return None
    state=facts(c,asset)
    if not state['plan']:return None
    try:status=preview(state)['status']
    except Invalid:status='Rencana buku ditahan — periksa sumber'
    return dict(tanggal=state['plan']['tanggal_mulai'],status=status)
