"""New provenance rules/adapter contracts only; no seed, DB, HTTP or UI suite."""
from pathlib import Path
from datetime import date
from uuid import uuid4
from unittest.mock import Mock,patch
from psycopg.pq import TransactionStatus
import ast,hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app import arus_kas as cash,arus_kas_provenance as p
out=Path(__file__).resolve().parents[5]/'output/lajur-cash-provenance108-tim3';out.mkdir(exist_ok=True)
checks=[]
def check(name,ok):
 if not ok:raise AssertionError(name)
 checks.append(name)
 (out/'RULE-DELTA.json').write_text(json.dumps(dict(status='RUNNING',checks=checks),indent=2)+'\n')
def rejected(name,fn,error):
 try:fn()
 except error:check(name,True)
 else:raise AssertionError(name)
company=uuid4();actor=uuid4();period=cash.Period(date(2026,12,1),date(2026,12,31))
def movement(d=0,k=100,pure=False):return cash.Movement(uuid4(),date(2026,12,10),d,k,pure)
def report(*rows):
 return cash.Report(company,period,('1100','1101','9901'),0,sum(x.net for x in rows),tuple(rows),'1'*64,'2'*64)
def proof(row,*,kind='stok',family='supplier_payment27',action='bayar',account='9901',record=None,tenant=None):
 return p.Proof(tenant or company,row.journal,record or uuid4(),uuid4(),family,kind,account,row.debit,row.credit,row.debit,row.credit,action)
def changed(x,**changes):
 from dataclasses import replace
 return replace(x,**changes)
r=movement();f=proof(r);c=p.compose(report(r),[f]);check('Stored stock registry maps payment to operating',c.net('operating')==-100 and c.period_complete)
check('Receipt-invoice registry maps to operating',p.compose(report(r),[changed(f,economic_kind='penerimaan')]).net('operating')==-100)
check('Same payment table asset registry maps to investing',p.compose(report(r),[changed(f,economic_kind='aset')]).net('investing')==-100)
check('No guessed financing category from document text',p.compose(report(r),[changed(f,economic_kind='owner-contribution')]).assignments[0].category=='unmapped')
r2=movement(d=80,k=0);f2=proof(r2,kind='service_customer',family='service_receipt12',action='terima');check('Service customer receipt maps actual debit to operating',p.compose(report(r2),[f2]).net('operating')==80)
r3=movement(d=100,k=0);rev=proof(r3,action='balik');check('Supplier reversal is operating inflow at its own canonical leg',p.compose(report(r3),[rev]).net('operating')==100)
r4=movement(d=0,k=80);rev2=proof(r4,kind='service_customer',family='service_receipt12',action='balik');check('Service reversal retains operating outflow',p.compose(report(r4),[rev2]).net('operating')==-80)
check('All posted original/reversal legs counted once; not latest-only',p.compose(report(r,r3),[f,rev]).net('operating')==0)
check('Unexpected source direction remains unmapped',p.compose(report(r),[changed(f,action='balik')]).assignments[0].reason=='source_direction_mismatch')
check('Undocumented DP65 source is not presumed investing',p.compose(report(r),[changed(f,family='asset_event65',economic_kind='aset')]).assignments[0].category=='unmapped')
check('Private batch71 payload is not accepted as an active adapter',p.compose(report(r),[changed(f,family='supplier71',economic_kind='asset_purchase')]).assignments[0].category=='unmapped')
check('Nonprefix canonical cash account is used by membership',c.assignments[0].category=='operating' and f.cash_account=='9901')
check('Cash account outside canonical set blocks classification',p.compose(report(r),[changed(f,cash_account='112233')]).assignments[0].reason=='source_cash_account_outside_canonical_set')
check('Extra bank fee or gross mismatch remains wholly unmapped',p.compose(report(r),[changed(f,credit=95,ledger_credit=95)]).assignments[0].category=='unmapped')
check('Stored source amount differing from canonical line remains unmapped',p.compose(report(r),[changed(f,ledger_credit=99)]).assignments[0].category=='unmapped')
check('Duplicate proof never doubles cash allocation',p.compose(report(r),[f,f]).assignments[0].reason=='ambiguous_or_duplicate_provenance')
other=changed(f,record=uuid4(),economic_kind='aset');check('Conflicting economic provenance not silently prioritized',p.compose(report(r),[f,other]).assignments[0].category=='unmapped')
check('Ambiguous proof fingerprint deterministic despite row order',p.compose(report(r),[f,other]).fingerprint==p.compose(report(r),[other,f]).fingerprint)
check('Repeat reader model is deterministic and immutable',p.compose(report(r),[f])==c)
rejected('Cross-tenant evidence rejected',lambda:p.compose(report(r),[changed(f,company=uuid4())]),PermissionError)
rejected('Out-of-snapshot journal evidence rejected',lambda:p.compose(report(r),[changed(f,journal=uuid4())]),ValueError)
rejected('Boolean is not accepted as minor money',lambda:p.compose(report(r),[changed(f,credit=True)]),ValueError)
t=movement(d=70,k=70,pure=True);ct=p.compose(report(t),[]);check('Pure internal ledger proof remains separate with net0',ct.net('internal')==0 and ct.debit('internal')==70)
check('External source conflict does not silently label internal transfer',p.compose(report(t),[proof(t)]).assignments[0].category=='unmapped')
unknown=movement(d=25,k=0);mix=p.compose(report(r,r2,t,unknown),[f,f2]);check('Every cash leg allocated once including residual',mix.debit('unmapped')==25 and mix.difference==0 and sum(mix.debit(k)for k in p.CATEGORIES)==mix.cash.observed_debit and not mix.period_complete)
check('Snapshot completeness is distinct from feature coverage',c.period_complete and c.source_coverage=='PARTIAL_IMPLEMENTATION')
class Cursor:
 def __init__(self,value):self.value=value
 def fetchall(self):return self.value
 def fetchone(self):return self.value
class Loader:
 def __init__(self,access,rows=()):self.access=access;self.rows=rows;self.calls=[]
 def execute(self,q,params=None):
  self.calls.append((q,params));return Cursor(list(self.access.items())if q==p.CAPABILITIES else self.rows)
access={n:False for n in p.RELATIONS};l=Loader(access);facts,caps=p._load(l,report(r));check('Unavailable source privileges do not trigger a raw source read',facts==() and len(l.calls)==1)
view={**access,p.RELATIONS[2]:True,p.RELATIONS[3]:True};l=Loader(view);p._load(l,report(r));check('Official reversal view preferred without unioning base receipts',len(l.calls)==2 and 'FROM lajur.peristiwa_penerimaan_jasa r' in l.calls[1][0] and 'FROM lajur.terima_faktur_jasa r'not in l.calls[1][0])
partial={**access,p.RELATIONS[0]:True};l=Loader(partial);p._load(l,report(r));check('Payment requires registry SELECT too; no privilege widening',len(l.calls)==1)
l=Loader(view);p._load(l,report(r));check('Source SQL bound to server tenant and exact snapshot IDs',l.calls[1][1]==dict(company=company,journals=[r.journal]))
rejected('Malformed capability metadata rejects instead of assuming access',lambda:p._load(Loader({p.RELATIONS[0]:True}),report(r)),ValueError)
check('Active adapters never query private71/69/47 or grant privileges',all('uang_pemasok71'not in x and 'leg_penyelesaian69'not in x and 'penjualan47'not in x and 'GRANT'not in x.upper()for x in[p.PAYMENTS,p._receipts_query(p.RELATIONS[2]),p.CAPABILITIES]))
rejected('Receipt SQL relation allowlist is closed',lambda:p._receipts_query('lajur.versi_uang_pemasok71'),ValueError)
conn=Mock();conn.info.transaction_status=TransactionStatus.IDLE
rejected('Autocommit rejected before source or readiness query',lambda:p.read(conn,period,expected_company=company),PermissionError);check('Idle denial performs zero queries',not conn.execute.called)
conn=Mock();conn.info.transaction_status=TransactionStatus.INTRANS;conn.execute.return_value.fetchone.return_value=('repeatable read','on',1,actor,company,True,True)
with patch.object(p.schema75,'present',return_value=True),patch.object(p.financial,'ready',return_value=False),patch.object(p.cash,'read')as ledger:
 rejected('Strict75 readiness failure prevents ledger/provenance execution',lambda:p.read(conn,period,expected_company=company),ValueError);check('No legacy fallback after failed successor',not ledger.called and conn.execute.call_count==1)
result=dict(status='PASS',checks=checks,count=len(checks),scope='Synthetic provenance model and mocked adapter call contracts only',database=False,new_seed=False,http=False,full_schema75=False,source_coverage='PARTIAL_IMPLEMENTATION',source_module_sha256=hashlib.sha256((Path(__file__).resolve().parents[2]/'app/arus_kas_provenance.py').read_bytes()).hexdigest())
(out/'RULE-DELTA.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':'PASS','checks':len(checks),'new_seed':False}))
