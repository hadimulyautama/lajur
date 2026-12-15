"""Private canonical balance-sheet reader. No routes, writes or inferred closing roles."""
from dataclasses import dataclass
from datetime import date,datetime
import re
from uuid import UUID
from zoneinfo import ZoneInfo
from psycopg.pq import TransactionStatus
from .neraca_saldo import minor

TIMEZONE='Asia/Jakarta'
CATEGORIES=frozenset(('aset','liabilitas','ekuitas','pendapatan','beban'))


def book_day(now):
    if type(now)is not datetime or now.tzinfo is None or now.utcoffset()is None:
        raise ValueError('Waktu harus mempunyai zona waktu.')
    return now.astimezone(ZoneInfo(TIMEZONE)).date()


def effective_cutoff(requested,now):
    if type(requested)is not date:raise ValueError('Cutoff harus tanggal buku yang sah.')
    return Cutoff(min(requested,book_day(now)))


@dataclass(frozen=True)
class Cutoff:
    day:date
    def __post_init__(self):
        if type(self.day)is not date:raise ValueError('Cutoff harus tanggal buku yang sah.')


CONTEXT="""WITH ctx AS MATERIALIZED(SELECT * FROM lajur.konteks())
 SELECT current_setting('transaction_isolation'),current_setting('transaction_read_only'),
  (SELECT count(*)FROM ctx),(SELECT pengguna_id FROM ctx),(SELECT perusahaan_id FROM ctx),
  NOT r.rolsuper AND NOT r.rolbypassrls,
  (SELECT count(*)=3 AND bool_and(c.relrowsecurity AND c.relforcerowsecurity)
   FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
   WHERE n.nspname='lajur'AND c.relname IN('rekening','jurnal','baris_jurnal'))
 FROM pg_catalog.pg_roles r WHERE r.rolname=session_user"""

QUERY="""WITH headers AS MATERIALIZED(
 SELECT id,perusahaan_id,tanggal,diposting_pada FROM lajur.jurnal
 WHERE perusahaan_id=%(company)s AND tanggal<=%(cutoff)s
), lines AS MATERIALIZED(
 SELECT j.id,j.tanggal,j.diposting_pada,b.urutan,b.akun,b.debit,b.kredit
 FROM headers j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE b.perusahaan_id=%(company)s
), amounts AS(
 SELECT akun,sum(debit)debit,sum(kredit)kredit,count(*)activity_lines FROM lines GROUP BY akun
), accounts AS(
 SELECT r.kode,r.nama,r.kategori,r.aktif,r.saldo_normal,r.induk_kode,a.debit,a.kredit,a.activity_lines
 FROM amounts a JOIN lajur.rekening r ON r.kode=a.akun AND r.perusahaan_id=%(company)s
), invalid AS(
 SELECT j.id FROM headers j LEFT JOIN lines b ON b.id=j.id GROUP BY j.id
 HAVING count(b.id)<2 OR coalesce(sum(b.debit-b.kredit),0)<>0
), ledger AS(
 SELECT jsonb_build_object('company',%(company)s::uuid,'cutoff',%(cutoff)s::date,
 'journals',coalesce((SELECT jsonb_agg(jsonb_build_array(id,tanggal,diposting_pada AT TIME ZONE'UTC')ORDER BY tanggal,id)FROM headers),'[]'::jsonb),
 'lines',coalesce((SELECT jsonb_agg(jsonb_build_array(id,urutan,akun,debit,kredit)ORDER BY tanggal,id,urutan)FROM lines),'[]'::jsonb))v
), chart AS(
 SELECT coalesce(jsonb_agg(jsonb_build_array(kode,nama,kategori,aktif,saldo_normal,induk_kode)ORDER BY kode),'[]'::jsonb)v FROM accounts
)
SELECT jsonb_build_object('company',%(company)s::uuid,'cutoff',%(cutoff)s::date,
 'accounts',coalesce((SELECT jsonb_agg(jsonb_build_array(kode,nama,kategori,aktif,saldo_normal,induk_kode,debit,kredit,activity_lines)ORDER BY kode)FROM accounts),'[]'::jsonb),
 'debit',coalesce((SELECT sum(debit)FROM lines),0),'credit',coalesce((SELECT sum(kredit)FROM lines),0),
 'line_count',(SELECT count(*)FROM lines),'journal_count',(SELECT count(*)FROM headers),'invalid_journals',(SELECT count(*)FROM invalid),
 'ledger_fingerprint',(SELECT encode(sha256(convert_to(v::text,'UTF8')),'hex')FROM ledger),
 'chart_fingerprint',(SELECT encode(sha256(convert_to(v::text,'UTF8')),'hex')FROM chart))"""


@dataclass(frozen=True)
class Row:
    code:str
    name:str
    category:str
    active:bool
    normal:str
    parent:str|None
    debit:int
    credit:int
    activity_lines:int
    @property
    def amount(self):
        return self.debit-self.credit if self.category=='aset'else self.credit-self.debit


@dataclass(frozen=True)
class Report:
    company:UUID
    cutoff:Cutoff
    rows:tuple[Row,...]
    ledger_fingerprint:str
    chart_fingerprint:str
    journal_count:int
    line_count:int
    @property
    def assets(self):return sum(r.amount for r in self.rows if r.category=='aset')
    @property
    def liabilities(self):return sum(r.amount for r in self.rows if r.category=='liabilitas')
    @property
    def canonical_equity(self):return sum(r.amount for r in self.rows if r.category=='ekuitas')
    @property
    def canonical_result_balance(self):return sum(r.amount for r in self.rows if r.category in('pendapatan','beban'))
    @property
    def equity(self):return self.canonical_equity+self.canonical_result_balance
    @property
    def difference(self):return self.assets-self.liabilities-self.equity
    @property
    def verified_operating_profit(self):return None
    @property
    def classification_state(self):return 'UNRESOLVED'
    @property
    def classification_revision(self):return None
    @property
    def structural_events(self):return ()
    @property
    def nominal_activity_lines(self):return sum(r.activity_lines for r in self.rows if r.category in('pendapatan','beban'))


def compose(payload,company,cutoff):
    """Validate the trusted SQL result; never accept browser-supplied classifications."""
    if type(company)is not UUID or type(cutoff)is not Cutoff:raise ValueError('Konteks laporan tidak sah.')
    if UUID(str(payload['company']))!=company or payload['cutoff']!=cutoff.day.isoformat():raise PermissionError('Konteks laporan berubah.')
    for key in('ledger_fingerprint','chart_fingerprint'):
        if not isinstance(payload[key],str)or not re.fullmatch('[0-9a-f]{64}',payload[key]):raise ValueError('Fingerprint tidak sah.')
    debit,credit,line_count,journals,invalid=map(minor,(payload['debit'],payload['credit'],payload['line_count'],payload['journal_count'],payload['invalid_journals']))
    if min(debit,credit,line_count,journals,invalid)<0 or debit!=credit or invalid:raise ValueError('Ledger kanonis tidak sesuai.')
    rows=[];seen=set()
    for code,name,category,active,normal,parent,d,k,n in payload['accounts']:
        d,k,n=map(minor,(d,k,n))
        if category not in CATEGORIES or type(active)is not bool or normal not in('debit','kredit')or min(d,k)<0 or n<=0 or not(d or k)or code in seen:raise ValueError('Klasifikasi atau rincian akun belum sah.')
        seen.add(code);rows.append(Row(code,name,category,active,normal,parent,d,k,n))
    if sum(r.debit for r in rows)!=debit or sum(r.credit for r in rows)!=credit or sum(r.activity_lines for r in rows)!=line_count:raise ValueError('Rincian dan total ledger berbeda.')
    result=Report(company,cutoff,tuple(rows),payload['ledger_fingerprint'],payload['chart_fingerprint'],journals,line_count)
    if result.difference:raise ValueError('Aset, liabilitas dan ekuitas tidak seimbang.')
    return result


def read(connection,cutoff,*,expected_company):
    if type(cutoff)is not Cutoff or type(expected_company)is not UUID:raise ValueError('Konteks laporan tidak sah.')
    if connection.info.transaction_status!=TransactionStatus.INTRANS:
        raise PermissionError('Mulai transaksi snapshot eksplisit sebelum membaca Neraca.')
    context=connection.execute(CONTEXT).fetchone()
    if not context or context[0:2]!=('repeatable read','on')or context[2]!=1 or context[3]is None or context[4]!=expected_company or context[5:]!=(True,True):
        raise PermissionError('Gunakan satu principal perusahaan pada snapshot REPEATABLE READ READ ONLY.')
    connection.execute("SET LOCAL statement_timeout = '3s'")
    connection.execute("SET LOCAL lock_timeout = '500ms'")
    payload=connection.execute(QUERY,dict(company=context[4],cutoff=cutoff.day)).fetchone()[0]
    return compose(payload,context[4],cutoff)
