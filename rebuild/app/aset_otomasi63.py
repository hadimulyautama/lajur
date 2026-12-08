"""Read-only presentation of the existing company-owned schedule status RPC.

A plan is not proof of activation. SQL63 owns every lifecycle decision and date;
this module validates the response shape and supplies labels/typed values only.
Heartbeat values describe the last report, without a Python freshness policy.
"""
from datetime import date,datetime
from typing import Literal,TypedDict
from uuid import UUID
from . import aset_gate62 as gate,aset_startup63 as metadata

StatusCode=Literal['belum_aktif','aktif','tertahan','selesai','dihentikan','perlu_koreksi','belum_diketahui']
WorkerCode=Literal['belum_diketahui','siap','gangguan']
LABELS={'belum_aktif':'Belum diaktifkan','aktif':'Jadwal aktif','tertahan':'Periode tertahan',
        'selesai':'Penyusutan selesai','dihentikan':'Dihentikan permanen','perlu_koreksi':'Perlu penyelesaian koreksi',
        'belum_diketahui':'Status otomasi belum tersedia'}

class Invalid(ValueError):pass

class WorkerStatus(TypedDict):
    status:WorkerCode
    label:str
    alasan:str|None
    diperiksa_pada:datetime|None
    freshness:Literal['tidak_dinilai']

class ListStatus(TypedDict):
    status:StatusCode
    label:str
    available:bool
    tanggal_berikutnya:date|None
    keterangan:str

class AssetStatus(ListStatus):
    aset_id:UUID
    ordinal_berikutnya:int|None
    jadwal_id:UUID|None
    versi:int|None
    penghentian:date|None
    pelaksana:Literal['Sistem perusahaan']
    worker:WorkerStatus
    alasan_tertahan:str|None
    tanggal_periode_tertahan:date|None

# Materialization keeps the stable RPC to one evaluation per selected ID. Only
# these small fields cross the database connection; no plan/attempt snapshot or
# history is returned to Python merely to label a list.
STATUS_SQL="""WITH current_status AS MATERIALIZED(SELECT lajur.status_susut_aset63(%s::uuid)AS data)
 SELECT jsonb_build_object('status',data->'status','aset_id',data->'jadwal'->'aset_id',
 'jadwal_id',data->'jadwal'->'id','versi',data->'jadwal'->'versi',
 'tanggal_berikutnya',data->'tanggal_berikutnya','ordinal_berikutnya',data->'ordinal_berikutnya',
 'penghentian',data->'penghentian','pelaksana',data->'pelaksana',
 'alasan_tertahan',CASE WHEN data->>'status'='tertahan'THEN data->'pelaksanaan_terakhir'->'alasan'ELSE NULL END,
 'tanggal_periode_tertahan',CASE WHEN data->>'status'='tertahan'THEN data->'pelaksanaan_terakhir'->'tanggal'ELSE NULL END,
 'worker',CASE WHEN jsonb_typeof(data->'worker')='object'THEN jsonb_build_object(
 'status',data->'worker'->'status','alasan',data->'worker'->'alasan','diperiksa_pada',data->'worker'->'diperiksa_pada')ELSE NULL END)
 FROM current_status"""
LIST_SQL="""WITH selected(aset_id)AS(SELECT unnest(%s::uuid[])),
 current_status AS MATERIALIZED(SELECT aset_id,lajur.status_susut_aset63(aset_id)AS data FROM selected)
 SELECT aset_id,data->>'status',data->>'tanggal_berikutnya'FROM current_status"""


def _asset(value):
    try:return UUID(str(value))
    except(ValueError,TypeError,AttributeError):raise Invalid('Identitas aset tidak sah.')from None


def _day(value):
    if value is None:return None
    if type(value)is date:return value
    if type(value)is not str:raise Invalid('Tanggal status tidak sah.')
    try:
        parsed=date.fromisoformat(value)
        if parsed.isoformat()!=value:raise ValueError
        return parsed
    except ValueError:raise Invalid('Tanggal status tidak sah.')from None


def _available(conn):
    if not gate.enabled():return False,'Fitur Aset Tetap belum diaktifkan.'
    selected=gate.contract(conn)
    if selected not in(gate.automation,gate.dependency,gate.purchasing,gate.tax_purchasing)or not selected.installed(conn):return False,'Metadata otomasi penyusutan belum tersedia.'
    if not selected.ready(conn):return False,'Metadata otomasi penyusutan belum terverifikasi.'
    return True,''


def _unknown_worker():
    return WorkerStatus(status='belum_diketahui',label='Belum ada laporan Sistem yang terverifikasi',
                        alasan=None,diperiksa_pada=None,freshness='tidak_dinilai')


def _worker(raw):
    if type(raw)is not dict:return _unknown_worker()
    status=raw.get('status');reason=raw.get('alasan');stamp=raw.get('diperiksa_pada')
    if status not in('siap','gangguan')or reason not in('','transport','konfigurasi','metadata')or(status=='siap')!=(reason==''):
        return _unknown_worker()
    try:
        stamp=datetime.fromisoformat(stamp)if type(stamp)is str else stamp
        if type(stamp)is not datetime or stamp.tzinfo is None:raise ValueError
    except(ValueError,TypeError):return _unknown_worker()
    return WorkerStatus(status=status,label='Laporan terakhir: '+('siap'if status=='siap'else'gangguan'),
                        alasan=reason,diperiksa_pada=stamp,freshness='tidak_dinilai')


def _list_state(code,next_day):
    try:
        if type(code)is not str or code not in LABELS or code=='belum_diketahui':raise Invalid('Status tidak dikenal.')
        day=_day(next_day)
        if code in('belum_aktif','selesai','dihentikan')and day is not None:raise Invalid('Bentuk status tidak sesuai.')
        if code in('aktif','tertahan','perlu_koreksi')and day is None:raise Invalid('Tanggal status belum tersedia.')
    except Invalid:
        return ListStatus(status='belum_diketahui',label=LABELS['belum_diketahui'],available=False,
                          tanggal_berikutnya=None,keterangan='Status dari Sistem belum dapat diverifikasi.')
    note={'belum_aktif':'Belum ada aktivasi yang tercatat.',
          'tertahan':'Periode ini tertahan; periksa rincian penyebabnya.',
          'perlu_koreksi':'Jadwal menunggu penyelesaian koreksi; tanggal berikutnya belum dapat diproses.'}.get(code,'')
    return ListStatus(status=code,label=LABELS[code],available=True,tanggal_berikutnya=day,keterangan=note)


def _unknown(asset,reason):
    return AssetStatus(aset_id=asset,status='belum_diketahui',label=LABELS['belum_diketahui'],available=False,
        tanggal_berikutnya=None,ordinal_berikutnya=None,jadwal_id=None,versi=None,penghentian=None,
        pelaksana='Sistem perusahaan',worker=_unknown_worker(),keterangan=reason,alasan_tertahan=None,tanggal_periode_tertahan=None)


def _held_detail(raw):
    reason=raw.get('alasan_tertahan')
    valid=type(reason)is str and 1<=len(reason)<=240 and bool(reason.strip())and not any(ord(ch)<32 or 127<=ord(ch)<=159 for ch in reason)
    note=reason if valid else'Alasan penahanan belum dapat diverifikasi; status tertahan tetap berlaku.'
    try:period=_day(raw.get('tanggal_periode_tertahan'))
    except Invalid:
        period=None;note+=' Tanggal periode tertahan belum dapat diverifikasi.'
    return reason if valid else None,period,note


def _status(asset,raw):
    if type(raw)is not dict:return _unknown(asset,'Status dari Sistem belum dapat diverifikasi.')
    row=_list_state(raw.get('status'),raw.get('tanggal_berikutnya'))
    if not row['available']or raw.get('pelaksana')!='Sistem perusahaan':return _unknown(asset,'Status dari Sistem belum dapat diverifikasi.')
    if row['status']=='belum_aktif':
        if any(raw.get(k)is not None for k in('jadwal_id','aset_id','versi','ordinal_berikutnya')):
            return _unknown(asset,'Status dari Sistem belum dapat diverifikasi.')
        return AssetStatus(**row,aset_id=asset,ordinal_berikutnya=None,jadwal_id=None,versi=None,penghentian=None,
                           pelaksana='Sistem perusahaan',worker=_worker(raw.get('worker')),alasan_tertahan=None,tanggal_periode_tertahan=None)
    try:
        if _asset(raw.get('aset_id'))!=asset:raise Invalid('Sumber status berbeda aset.')
        schedule=_asset(raw.get('jadwal_id'));version=raw.get('versi');ordinal=raw.get('ordinal_berikutnya')
        if type(version)is not int or version<1 or type(ordinal)is not int or not 1<=ordinal<=2147483647:
            raise Invalid('Versi atau ordinal status tidak sah.')
        stop=_day(raw.get('penghentian'))
    except Invalid:return _unknown(asset,'Sumber jadwal dari Sistem belum dapat diverifikasi.')
    reason=held_period=None
    if row['status']=='tertahan':reason,held_period,row['keterangan']=_held_detail(raw)
    return AssetStatus(**row,aset_id=asset,ordinal_berikutnya=ordinal,jadwal_id=schedule,versi=version,
                       penghentian=stop,pelaksana='Sistem perusahaan',worker=_worker(raw.get('worker')),
                       alasan_tertahan=reason,tanggal_periode_tertahan=held_period)


def status(conn,asset)->AssetStatus:
    """Call inside the normal authenticated company principal/read snapshot."""
    ident=_asset(asset);available,reason=_available(conn)
    if not available:return _unknown(ident,reason)
    row=conn.execute(STATUS_SQL,(ident,)).fetchone()
    return _status(ident,row[0]if row else None)


def statuses(conn,assets)->dict[UUID,ListStatus]:
    """Labels for the already rendered server window, never an entire history."""
    if type(assets)not in(list,tuple)or len(assets)>100:raise Invalid('Status daftar dibatasi maksimal 100 aset pada halaman ini.')
    ids=list(dict.fromkeys(_asset(asset)for asset in assets))
    if not ids:return {}
    available,reason=_available(conn)
    if not available:
        return {asset:ListStatus(status='belum_diketahui',label=LABELS['belum_diketahui'],available=False,
            tanggal_berikutnya=None,keterangan=reason)for asset in ids}
    expected=set(ids);result={}
    for ident,code,next_day in conn.execute(LIST_SQL,(ids,)):
        ident=_asset(ident)
        if ident not in expected or ident in result:raise Invalid('Jendela status daftar tidak sesuai.')
        result[ident]=_list_state(code,next_day)
    if set(result)!=expected:raise Invalid('Status sebagian aset belum tersedia. Muat ulang halaman.')
    return result
