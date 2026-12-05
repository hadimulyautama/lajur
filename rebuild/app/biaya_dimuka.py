"""Finite prepayment plan; canonical posting is performed only by the SQL writer."""
from dataclasses import dataclass
from datetime import date
from .jurnal import MAX_MINOR
from .jurnal_berulang import Schedule

BASE = '/biaya-dibayar-di-muka'

class Invalid(ValueError):
    pass

@dataclass(frozen=True)
class Recognition:
    ordinal: int
    day: date
    minor: int
    remaining_minor: int

@dataclass(frozen=True)
class Plan:
    payment_date: date
    first_date: date
    months: int
    total_minor: int

    def __post_init__(self):
        if type(self.payment_date) is not date or not date(1900, 1, 1) <= self.payment_date <= date(9999, 12, 31):
            raise Invalid('Tanggal pembayaran tidak valid.')
        if type(self.first_date) is not date or self.first_date < self.payment_date:
            raise Invalid('Pengakuan pertama tidak boleh sebelum tanggal pembayaran.')
        if type(self.months) is not int or not 1 <= self.months <= 120:
            raise Invalid('Isi jumlah bulan dari 1 sampai 120.')
        if type(self.total_minor) is not int or not self.months <= self.total_minor <= MAX_MINOR:
            raise Invalid('Nilai terlalu kecil untuk jumlah bulan atau melebihi batas jurnal.')
        if self.calendar.occurrence(self.months) is None:
            raise Invalid('Tanggal pengakuan terakhir melewati batas kalender.')

    @property
    def calendar(self):
        return Schedule(self.first_date, 1, None)

    def remaining(self, completed):
        if type(completed) is not int or not 0 <= completed <= self.months:
            raise Invalid('Jumlah pengakuan tidak valid.')
        return 0 if completed == self.months else self.total_minor - (self.total_minor // self.months) * completed

    def recognition(self, ordinal):
        if type(ordinal) is not int or not 1 <= ordinal <= self.months:
            raise Invalid('Urutan pengakuan di luar jadwal.')
        amount = self.total_minor // self.months if ordinal < self.months else self.remaining(ordinal - 1)
        return Recognition(ordinal, self.calendar.occurrence(ordinal), amount, self.remaining(ordinal))

    def next_date(self, completed):
        self.remaining(completed)
        return None if completed == self.months else self.calendar.occurrence(completed + 1)

    def preview(self):
        return tuple(self.recognition(n) for n in range(1, self.months + 1))

# HTTP parsing is separate from SQL authority: every write validates again in SQL.
import re
from uuid import UUID
from psycopg.types.json import Jsonb
from .isian_tanggal import parse
from .jurnal import nilai_minor, JurnalTidakValid
from .jurnal_umum import clean, today, amount
from .isian_persediaan import baca_form
from .list_paging import size as list_size, offset as list_offset, page as list_page, history_sql

FIELDS = ('csrf','company','permintaan','revisi','tanggal','mulai','jumlah_bulan','nilai','akun_aset','akun_beban','rekening_bayar','referensi','fingerprint','basis_pengakuan','basis_penugasan')

def form_values(data):
    from starlette.datastructures import FormData
    # Old open forms have no recognition basis. Empty is safe for new/unstarted
    # documents; the locked writer rejects it once a recognition exists.
    if not data.getlist('basis_pengakuan'):data=FormData([*data.multi_items(),('basis_pengakuan','[]')])
    if not data.getlist('basis_penugasan'):data=FormData([*data.multi_items(),('basis_penugasan','')])
    return baca_form(data,FIELDS,(),0,Invalid)

def basis(values):
    import json
    raw=values.get('basis_pengakuan','[]')
    try:
        if not isinstance(raw,str)or len(raw)>10000:raise ValueError
        parsed=json.loads(raw)
        if not isinstance(parsed,list)or len(parsed)>120 or any(not isinstance(v,str)for v in parsed):raise ValueError
        result=[UUID(v)for v in parsed]
        if len(set(result))!=len(result):raise ValueError
        return result
    except (ValueError,TypeError,AttributeError):raise Invalid('Basis pengakuan tidak valid. Hitung dampak kembali.')from None

def assignment(values):
    raw=values.get('basis_penugasan','')
    if raw=='':return None
    try:
        if not isinstance(raw,str):raise ValueError
        return UUID(raw)
    except(ValueError,TypeError,AttributeError):raise Invalid('Basis penanggung jawab tidak valid. Hitung dampak kembali.')from None

def receipt_assignment(conn,row):
    from . import biaya_dimuka_penanggung_gate as owner
    if not owner.installed(conn):return None
    return conn.execute('SELECT basis_penugasan FROM lajur.biaya_dimuka WHERE id=%s',(row['id'],)).fetchone()[0]

def payload(values):
    days={}
    for name,label in (('tanggal','Tanggal pembayaran'),('mulai','Pengakuan pertama')):
        try: days[name]=parse(values.get(name,''))
        except (ValueError,TypeError): raise Invalid(label+' harus memakai tanggal-bulan-tahun.') from None
    months=values.get('jumlah_bulan','')
    if not isinstance(months,str) or not re.fullmatch(r'[1-9][0-9]{0,2}',months):
        raise Invalid('Jumlah bulan harus dari 1 sampai 120.')
    try:
        raw=values.get('nilai','')
        if not isinstance(raw,str): raise JurnalTidakValid('Nilai pembayaran tidak valid.')
        total=nilai_minor(raw.replace(',','.'))
        accounts={name:clean(values.get(name,''),label,200) for name,label in (('akun_aset','Akun aset dibayar di muka'),('akun_beban','Akun beban'),('rekening_bayar','Rekening pembayaran'))}
        reference=clean(values.get('referensi',''),'Referensi',500)
    except JurnalTidakValid as exc: raise Invalid(str(exc)) from None
    if any(not v for v in accounts.values()): raise Invalid('Pilih akun aset, akun beban dan rekening pembayaran.')
    if len(set(accounts.values()))!=3: raise Invalid('Akun aset, beban dan rekening pembayaran harus berbeda.')
    plan=Plan(days['tanggal'],days['mulai'],int(months),total)
    return dict(tanggal=plan.payment_date.isoformat(),mulai=plan.first_date.isoformat(),jumlah_bulan=plan.months,nilai=plan.total_minor,**accounts,referensi=reference)

def plan_from(data):
    return Plan(date.fromisoformat(data['tanggal']),date.fromisoformat(data['mulai']),data['jumlah_bulan'],data['nilai'])

COLUMNS='id,akar_id,versi,asal_id,basis_revisi,aksi,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,nomor,tanggal,mulai,jumlah_bulan,nilai,akun_aset,akun_beban,rekening_bayar,referensi,payload,jurnal_bayar,pembalik_id,waktu'
def rows(cursor): return [dict(zip(COLUMNS.split(','),r,strict=True)) for r in cursor.fetchall()]
def source(conn,root):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.biaya_dimuka WHERE akar_id=%s ORDER BY versi DESC LIMIT 1',(root,)))
    return found[0] if found else None

def receipt(conn,key,actor):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.biaya_dimuka WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)))
    return found[0] if found else None

def store(conn,root,values,kind):
    try: key=UUID(values['permintaan']);revision=int(values['revisi'])
    except (ValueError,TypeError): raise Invalid('Identitas atau revisi tidak valid.') from None
    if str(revision)!=values['revisi'] or revision<0: raise Invalid('Revisi tidak valid.')
    from . import biaya_dimuka_koreksi_gate as correction
    expected=basis(values)
    from . import biaya_dimuka_penanggung_gate as owner
    if owner.installed(conn):
        return conn.execute('SELECT lajur.simpan_biaya_dimuka40(%s,%s,%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(payload(values)),expected,assignment(values))).fetchone()[0]
    if assignment(values)is not None:raise Invalid('Pengalihan penanggung jawab belum aktif.')
    if correction.configured():
        return conn.execute('SELECT lajur.simpan_biaya_dimuka39(%s,%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(payload(values)),expected)).fetchone()[0]
    if expected:raise Invalid('Koreksi pengakuan belum aktif; tidak ada perubahan disimpan.')
    return conn.execute('SELECT lajur.simpan_biaya_dimuka38(%s,%s,%s,%s,%s)',(root,revision,key,kind,Jsonb(payload(values)))).fetchone()[0]

def values_from(row):
    return dict(tanggal=row['tanggal'].isoformat(),mulai=row['mulai'].isoformat(),jumlah_bulan=str(row['jumlah_bulan']),nilai=amount(row['nilai']),akun_aset=row['akun_aset'],akun_beban=row['akun_beban'],rekening_bayar=row['rekening_bayar'],referensi=row['referensi'],revisi=str(row['versi']))

def current_success(conn,version):
    columns='id,ordinal,tanggal,nilai,jurnal_id'
    return [dict(zip(columns.split(','),r,strict=True))for r in conn.execute('SELECT '+columns+" FROM lajur.pengakuan_biaya_dimuka WHERE versi_id=%s AND jenis='berhasil' ORDER BY ordinal",(version,))]

def receipt_basis(conn,row):
    from . import biaya_dimuka_koreksi_gate as correction
    if not correction.installed(conn):return []
    return list(conn.execute("SELECT coalesce(basis_pengakuan,'{}'::uuid[])FROM lajur.biaya_dimuka WHERE id=%s",(row['id'],)).fetchone()[0])

def status(conn,root): return conn.execute('SELECT lajur.status_biaya_dimuka38(%s)',(root,)).fetchone()[0]
def states(conn,roots): return dict(conn.execute('SELECT r,lajur.status_biaya_dimuka38(r) FROM unnest(%s::uuid[]) r',(list(roots),))) if roots else {}

def listing(conn,page=1,q=''):
    if not 1<=page<=10000 or not isinstance(q,str) or len(q)>160: raise Invalid('Filter atau halaman tidak valid.')
    return rows(conn.execute('SELECT '+','.join('d.'+k for k in COLUMNS.split(','))+''' FROM lajur.biaya_dimuka d
      WHERE NOT EXISTS(SELECT FROM lajur.biaya_dimuka n WHERE(n.perusahaan_id,n.akar_id)=(d.perusahaan_id,d.akar_id) AND n.versi>d.versi)
      AND(d.nomor ILIKE %s OR d.referensi ILIKE %s) ORDER BY d.waktu DESC,d.id DESC LIMIT %s OFFSET %s''',('%'+q+'%','%'+q+'%',list_size()+1,list_offset(page))))

def history(conn,root):
    return rows(conn.execute(history_sql('SELECT '+COLUMNS+' FROM lajur.biaya_dimuka WHERE akar_id=%s ORDER BY versi DESC LIMIT 100','versi_page'),(root,list_offset(list_page('versi_page')))))

def executions(conn,root):
    from . import biaya_dimuka_koreksi_gate as correction
    columns='id,versi_id,ordinal,tanggal,nilai,jenis,alasan,jurnal_id,snapshot,waktu,pengguna_id,prinsipal,prinsipal_oid'
    select=','.join('e.'+v for v in columns.split(','))
    if correction.installed(conn):
        select+=',r.jurnal_id AS pembalik_jurnal,r.versi_id AS versi_koreksi,coalesce(cardinality(d.basis_pengakuan),0)AS jumlah_pengganti'
        join=' JOIN lajur.biaya_dimuka d ON(d.perusahaan_id,d.id)=(e.perusahaan_id,e.versi_id) LEFT JOIN lajur.pembalikan_pengakuan_biaya_dimuka r ON(r.perusahaan_id,r.asal_event_id)=(e.perusahaan_id,e.id)'
        columns+=',pembalik_jurnal,versi_koreksi,jumlah_pengganti'
    else:join=''
    query='SELECT '+select+' FROM lajur.pengakuan_biaya_dimuka e'+join+' WHERE e.akar_id=%s ORDER BY e.waktu DESC,e.id DESC LIMIT 100'
    return [dict(zip(columns.split(','),r,strict=True))for r in conn.execute(history_sql(query,'pengakuan_page'),(root,list_offset(list_page('pengakuan_page'))))]

def choices(conn,company,kind,q='',page=1,selected=''):
    if kind not in ('aset','beban','kas') or not 1<=page<=10000 or not isinstance(q,str) or len(q)>160 or len(selected)>200:
        raise Invalid('Pilihan akun tidak valid.')
    found=conn.execute('''SELECT r.kode,r.nama FROM lajur.rekening r
      WHERE lajur.akun_biaya_dimuka38(%s,r.kode,%s) AND(r.kode ILIKE %s OR r.nama ILIKE %s)
      ORDER BY r.kode LIMIT 31 OFFSET %s''',(company,kind,'%'+q+'%','%'+q+'%',(page-1)*30)).fetchall()
    more=len(found)>30;found=found[:30]
    if selected and not any(r[0]==selected for r in found):
        extra=conn.execute('SELECT kode,nama FROM lajur.rekening WHERE kode=%s AND lajur.akun_biaya_dimuka38(%s,kode,%s)',(selected,company,kind)).fetchone()
        if extra: found.insert(0,extra)
    return dict(items=[dict(value=code,label=code+' · '+name) for code,name in found],more=more)
