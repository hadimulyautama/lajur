"""Monthly recurrence and scoped document reads; no scheduling side effects."""
from .list_paging import history_sql,page as list_page
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from .isian_tanggal import parse
class Invalid(ValueError):pass
@dataclass(frozen=True)
class Schedule:
    start:date
    interval_months:int
    end:date|None
    def __post_init__(self):
        if type(self.start) is not date or not date(1900,1,1)<=self.start<=date(9999,12,31):
            raise Invalid('Tanggal mulai tidak valid.')
        if type(self.interval_months) is not int or not 1<=self.interval_months<=12:
            raise Invalid('Ulang setiap 1 sampai 12 bulan.')
        if self.end is not None and(type(self.end) is not date or self.end<self.start):
            raise Invalid('Tanggal selesai tidak boleh sebelum tanggal mulai.')
    def occurrence(self,ordinal):
        if type(ordinal) is not int or ordinal<1:raise Invalid('Urutan kejadian tidak valid.')
        index=self.start.year*12+self.start.month-1+(ordinal-1)*self.interval_months
        year,month0=divmod(index,12)
        if year>9999:return None
        month=month0+1
        result=date(year,month,min(self.start.day,monthrange(year,month)[1]))
        return None if self.end is not None and result>self.end else result
    def next_date(self,last_success_ordinal,*,stopped=False):
        if type(last_success_ordinal) is not int or last_success_ordinal<0 or type(stopped) is not bool:
            raise Invalid('Status pelaksanaan tidak valid.')
        return None if stopped else self.occurrence(last_success_ordinal+1)
    def due(self,as_of,last_success_ordinal,*,stopped=False):
        if type(as_of) is not date:raise Invalid('Tanggal pemeriksaan tidak valid.')
        value=self.next_date(last_success_ordinal,stopped=stopped)
        return value is not None and value<=as_of
    def require_new_start(self,as_of):
        if type(as_of) is not date or self.start<as_of:
            raise Invalid('Jadwal baru dimulai hari ini atau setelahnya; jurnal lampau tetap melalui Jurnal Umum.')
        return self
    def payload(self):
        return dict(mulai=self.start.isoformat(),interval_bulan=self.interval_months,selesai=self.end.isoformat() if self.end else None)
def form_schedule(values):
    try:start=parse(values.get('mulai',''))
    except (ValueError,TypeError):raise Invalid('Isi Tanggal mulai dengan format tanggal-bulan-tahun.') from None
    raw=values.get('interval_bulan','')
    if not isinstance(raw,str) or raw not in tuple(str(i) for i in range(1,13)):raise Invalid('Ulang setiap 1 sampai 12 bulan.')
    without=values.get('tanpa_akhir','')
    if without not in ('','1'):raise Invalid('Pilihan tanggal selesai tidak valid.')
    end_raw=values.get('selesai','')
    if without:
        end=None
    else:
        try:end=parse(end_raw)
        except (ValueError,TypeError):raise Invalid('Isi Tanggal selesai atau pilih Tanpa tanggal selesai.') from None
    return Schedule(start,int(raw),end)

from uuid import UUID
from psycopg.types.json import Jsonb
from . import jurnal_umum as manual
BASE='/jurnal-umum/berulang'
def payload(values):
    schedule=form_schedule(values)
    try:
        normalized=manual.payload(dict(tanggal=schedule.start.isoformat(),nomor=values['nomor'],referensi=values['referensi'],baris=values['baris']))
    except manual.Invalid as exc:raise Invalid(str(exc)) from None
    return dict(schedule.payload(),tanpa_akhir=schedule.end is None,nomor=normalized['nomor'],referensi=normalized['referensi'],baris=normalized['baris'])
def form_values(data):
    allowed={'csrf','company','permintaan','revisi','mulai','interval_bulan','selesai','tanpa_akhir','nomor','referensi','akun','deskripsi','debit','kredit','aksi'}
    if set(data)-allowed:raise Invalid('Isian jadwal tidak dikenal.')
    for key in allowed-{'akun','deskripsi','debit','kredit'}:
        if len(data.getlist(key))>1:raise Invalid('Isian jadwal tidak valid.')
    cols=[data.getlist(k) for k in ('akun','deskripsi','debit','kredit')]
    if len({len(c) for c in cols})!=1 or not 2<=len(cols[0])<=50:raise Invalid('Isi 2 sampai 50 baris jurnal.')
    out={k:data.get(k,'') for k in allowed-{'akun','deskripsi','debit','kredit'}}
    out['baris']=[dict(zip(('akun','deskripsi','debit','kredit'),r,strict=True)) for r in zip(*cols,strict=True)]
    out['aksi']=out['aksi'] or 'simpan'
    return out
COLUMNS='id,akar_id,versi,aksi,mulai,interval_bulan,selesai,nomor,referensi,baris,waktu,permintaan_id,payload,pengguna_id'
def rows(cursor):return [dict(zip(COLUMNS.split(','),r,strict=True)) for r in cursor.fetchall()]
def source(conn,root):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_berulang WHERE akar_id=%s ORDER BY versi DESC LIMIT 1',(root,)))
    return found[0] if found else None
def original(conn,root):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_berulang WHERE id=%s AND akar_id=%s',(root,root)))
    return found[0]if found else None

def versions(conn,root):
    return rows(conn.execute(history_sql('SELECT '+COLUMNS+' FROM lajur.jurnal_berulang WHERE akar_id=%s ORDER BY versi DESC LIMIT 100','versi_page'),(root,list_offset(list_page('versi_page')))))
def status(conn,root):
    return conn.execute('SELECT lajur.status_jurnal_berulang36(%s)',(root,)).fetchone()[0]
def listing(conn,page=1):
    if not 1<=page<=10000:raise Invalid('Halaman tidak valid.')
    return rows(conn.execute(list_sql('SELECT '+COLUMNS+' FROM lajur.jurnal_berulang j WHERE NOT EXISTS(SELECT FROM lajur.jurnal_berulang n WHERE n.akar_id=j.akar_id AND n.versi>j.versi) ORDER BY waktu DESC,id DESC LIMIT 51 OFFSET %s'),(list_offset(page),)))
def executions(conn,root,page=1):
    if not 1<=page<=10000:raise Invalid('Halaman tidak valid.')
    columns='id,ordinal,tanggal,jenis,alasan,jurnal_akar_id,snapshot,waktu,pengguna_id'
    return [dict(zip(columns.split(','),r,strict=True)) for r in conn.execute(list_sql('SELECT '+columns+' FROM lajur.pelaksanaan_jurnal_berulang WHERE akar_id=%s ORDER BY waktu DESC,id DESC LIMIT 51 OFFSET %s'),(root,list_offset(page)))]
def receipt(conn,key,actor):
    found=rows(conn.execute('SELECT '+COLUMNS+' FROM lajur.jurnal_berulang WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)))
    return found[0] if found else None
def values_from(row):
    return dict(mulai=row['mulai'].isoformat(),interval_bulan=str(row['interval_bulan']),selesai=row['selesai'].isoformat() if row['selesai'] else '',tanpa_akhir='' if row['selesai'] else '1',nomor=row['nomor'],referensi=row['referensi'],
        baris=[dict(r,debit=manual.amount(r['debit']),kredit=manual.amount(r['kredit'])) for r in row['baris']])
def store(conn,root,values,kind):
    try:key=UUID(values['permintaan']);rev=int(values['revisi'])
    except (ValueError,TypeError):raise Invalid('Identitas atau revisi jadwal tidak valid.') from None
    if str(rev)!=values['revisi'] or rev<0:raise Invalid('Revisi tidak valid.')
    return conn.execute('SELECT lajur.simpan_jurnal_berulang36(%s,%s,%s,%s,%s)',(root,rev,key,kind,Jsonb(payload(values)))).fetchone()[0]
def origin(conn,manual_root):
    if not conn.execute("SELECT to_regclass('lajur.pelaksanaan_jurnal_berulang') IS NOT NULL").fetchone()[0]:return None
    return conn.execute("SELECT akar_id,ordinal,tanggal FROM lajur.pelaksanaan_jurnal_berulang WHERE jurnal_akar_id=%s AND jenis='berhasil'",(manual_root,)).fetchone()

def states(conn,roots):
    return dict(conn.execute('SELECT r,lajur.status_jurnal_berulang36(r) FROM unnest(%s::uuid[]) r',(list(roots),)).fetchall()) if roots else {}
