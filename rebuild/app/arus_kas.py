"""Private cash movement reader; no inferred operating/investing/financing map."""
from dataclasses import dataclass
from datetime import date
import re
from uuid import UUID
from psycopg.pq import TransactionStatus
from .neraca import CONTEXT,book_day
from .neraca_saldo import minor

@dataclass(frozen=True)
class Period:
    start:date
    cutoff:date
    def __post_init__(self):
        if type(self.start)is not date or type(self.cutoff)is not date or self.start>self.cutoff:
            raise ValueError('Rentang tanggal buku tidak sah.')

def effective_period(start,end,now):
    if type(start)is not date or type(end)is not date or start>end:raise ValueError('Rentang tanggal buku tidak sah.')
    return Period(start,min(end,book_day(now)))

QUERY="""WITH RECURSIVE cash(kode)AS(
 SELECT kode FROM lajur.rekening WHERE perusahaan_id=%(company)s AND kode='1100'AND kategori='aset'
 UNION SELECT r.kode FROM lajur.rekening r JOIN cash c ON r.induk_kode=c.kode
 WHERE r.perusahaan_id=%(company)s AND r.kategori='aset'
),headers AS MATERIALIZED(
 SELECT id,perusahaan_id,tanggal,diposting_pada FROM lajur.jurnal
 WHERE perusahaan_id=%(company)s AND tanggal<=%(cutoff)s AND diposting_pada IS NOT NULL
),lines AS MATERIALIZED(
 SELECT j.id,j.tanggal,j.diposting_pada,b.urutan,b.akun,b.debit,b.kredit,c.kode IS NOT NULL is_cash
 FROM headers j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 LEFT JOIN cash c ON c.kode=b.akun WHERE b.perusahaan_id=%(company)s
),journal_totals AS(
 SELECT j.id,j.tanggal,count(b.id)n,coalesce(sum(b.debit),0)d,coalesce(sum(b.kredit),0)k,
 coalesce(sum(b.debit)FILTER(WHERE b.is_cash),0)cash_d,
 coalesce(sum(b.kredit)FILTER(WHERE b.is_cash),0)cash_k,
 bool_and(b.is_cash)all_cash
 FROM headers j LEFT JOIN lines b ON b.id=j.id GROUP BY j.id,j.tanggal
),cash_chart AS(
 SELECT r.kode,r.induk_kode,r.kategori,r.aktif,r.saldo_normal FROM lajur.rekening r
 JOIN cash c ON c.kode=r.kode WHERE r.perusahaan_id=%(company)s
),ledger AS(
 SELECT jsonb_build_object('company',%(company)s::uuid,'start',%(start)s::date,'cutoff',%(cutoff)s::date,
 'journals',coalesce((SELECT jsonb_agg(jsonb_build_array(id,tanggal,diposting_pada AT TIME ZONE'UTC')ORDER BY tanggal,id)FROM headers),'[]'::jsonb),
 'lines',coalesce((SELECT jsonb_agg(jsonb_build_array(id,urutan,akun,debit,kredit)ORDER BY tanggal,id,urutan)FROM lines),'[]'::jsonb))v
),chart AS(SELECT coalesce(jsonb_agg(jsonb_build_array(kode,induk_kode,kategori,aktif,saldo_normal)ORDER BY kode),'[]'::jsonb)v FROM cash_chart)
 SELECT jsonb_build_object('company',%(company)s::uuid,'start',%(start)s::date,'cutoff',%(cutoff)s::date,
 'cash_codes',(SELECT v FROM chart),
 'opening',coalesce((SELECT sum(debit-kredit)FROM lines WHERE is_cash AND tanggal<%(start)s),0),
 'closing',coalesce((SELECT sum(debit-kredit)FROM lines WHERE is_cash),0),
 'invalid_journals',(SELECT count(*)FROM journal_totals WHERE n<2 OR d<>k),
 'rows',coalesce((SELECT jsonb_agg(jsonb_build_array(id,tanggal,cash_d,cash_k,all_cash,n,d,k)ORDER BY tanggal,id)
 FROM journal_totals WHERE tanggal>=%(start)s AND cash_d+cash_k>0),'[]'::jsonb),
 'ledger_fingerprint',(SELECT encode(sha256(convert_to(v::text,'UTF8')),'hex')FROM ledger),
 'cash_codes_fingerprint',(SELECT encode(sha256(convert_to(v::text,'UTF8')),'hex')FROM chart))"""

@dataclass(frozen=True)
class Movement:
    journal:UUID
    day:date
    debit:int
    credit:int
    pure_transfer:bool
    @property
    def net(self):return self.debit-self.credit

@dataclass(frozen=True)
class Report:
    company:UUID
    period:Period
    cash_codes:tuple[str,...]
    opening:int
    closing:int
    rows:tuple[Movement,...]
    ledger_fingerprint:str
    cash_codes_fingerprint:str
    @property
    def observed_debit(self):return sum(r.debit for r in self.rows)
    @property
    def observed_credit(self):return sum(r.credit for r in self.rows)
    @property
    def pure_transfer_debit(self):return sum(r.debit for r in self.rows if r.pure_transfer)
    @property
    def pure_transfer_credit(self):return sum(r.credit for r in self.rows if r.pure_transfer)
    @property
    def unmapped_in(self):return sum(r.debit for r in self.rows if not r.pure_transfer)
    @property
    def unmapped_out(self):return sum(r.credit for r in self.rows if not r.pure_transfer)
    @property
    def net(self):return self.unmapped_in-self.unmapped_out
    @property
    def difference(self):return self.opening+self.net-self.closing
    @property
    def classification_complete(self):return False
    @property
    def classification_state(self):return 'UNMAPPED'
    @property
    def cash_policy(self):return 'canonical1100'
    @property
    def timezone(self):return 'Asia/Jakarta'

def compose(payload,company,period):
    if type(company)is not UUID or type(period)is not Period:raise ValueError('Konteks laporan tidak sah.')
    if UUID(str(payload['company']))!=company or payload['start']!=period.start.isoformat()or payload['cutoff']!=period.cutoff.isoformat():raise PermissionError('Konteks laporan berubah.')
    for key in('ledger_fingerprint','cash_codes_fingerprint'):
        if type(payload[key])is not str or not re.fullmatch('[0-9a-f]{64}',payload[key]):raise ValueError('Fingerprint tidak sah.')
    if minor(payload['invalid_journals'])!=0:raise ValueError('Ledger kanonis tidak seimbang.')
    codes=[]
    for code,parent,category,active,normal in payload['cash_codes']:
        if type(code)is not str or code in codes or category!='aset'or type(active)is not bool or normal not in('debit','kredit'):raise ValueError('Kelompok kas belum terverifikasi.')
        codes.append(code)
    if '1100'not in codes:raise ValueError('Kelompok kas kanonis belum tersedia.')
    rows=[];seen=set()
    for jid,day,debit,credit,pure,n,d,k in payload['rows']:
        jid=UUID(str(jid));day=date.fromisoformat(day);debit,credit,n,d,k=map(minor,(debit,credit,n,d,k))
        if jid in seen or not period.start<=day<=period.cutoff or type(pure)is not bool or min(debit,credit,d,k)<0 or debit+credit<=0 or n<2 or d!=k or debit>d or credit>k:raise ValueError('Mutasi kas belum sah.')
        if pure and (debit!=credit or debit!=d or credit!=k):raise ValueError('Transfer kas belum terbukti.')
        seen.add(jid);rows.append(Movement(jid,day,debit,credit,pure))
    report=Report(company,period,tuple(codes),minor(payload['opening']),minor(payload['closing']),tuple(rows),payload['ledger_fingerprint'],payload['cash_codes_fingerprint'])
    if report.difference:raise ValueError('Saldo awal, mutasi dan saldo akhir kas berbeda.')
    return report

def read(connection,period,*,expected_company):
    if type(period)is not Period or type(expected_company)is not UUID:raise ValueError('Konteks laporan tidak sah.')
    if connection.info.transaction_status!=TransactionStatus.INTRANS:raise PermissionError('Mulai transaksi snapshot eksplisit sebelum membaca kas.')
    context=connection.execute(CONTEXT).fetchone()
    if not context or context[0:2]!=('repeatable read','on')or context[2]!=1 or context[3]is None or context[4]!=expected_company or context[5:]!=(True,True):raise PermissionError('Gunakan satu principal perusahaan pada snapshot REPEATABLE READ READ ONLY.')
    connection.execute("SET LOCAL statement_timeout = '3s'")
    connection.execute("SET LOCAL lock_timeout = '500ms'")
    payload=connection.execute(QUERY,dict(company=context[4],start=period.start,cutoff=period.cutoff)).fetchone()[0]
    return compose(payload,context[4],period)
