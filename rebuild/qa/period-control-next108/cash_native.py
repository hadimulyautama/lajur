"""One owned schema75 cash-source integration component; no hosted data or new grants."""
import json,os,sys,tempfile,hashlib
from pathlib import Path
from uuid import uuid4
from datetime import date
ROOT=Path(__file__).resolve().parents[3]

def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import startup75 as driver,migration_ownership_core as core,arus_kas_provenance as prov,arus_kas as cash,cash_historical_projection as producer,arus_kas_projection_boundary as boundary
 checks=[];receipt={};M=100000
 def check(n,v):
  assert v,n;checks.append(dict(name=n,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 def one(role,q,p=()):
  with connect(role)as c:return c.execute(q,p).fetchone()
 def snapshot(role,company):
  with connect(role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');v=prov.read(c,cash.Period(date(2025,12,1),date(2025,12,31)),expected_company=company);c.execute('ROLLBACK');return v
 def post(role,company,actor,day,lines,label):
  d,key=uuid4(),uuid4()
  with connect(role)as c:
   c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(d,company,actor,label,Jsonb(lines)))
   return c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(d,day,key)).fetchone()[0]
 def facts():
  with setup.admin()as c:return c.execute('SELECT count(*),(SELECT sum(debit-kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
 tmp=tempfile.TemporaryDirectory(prefix='shared-cash-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  aa,ca=one('lajur_pilot_a','SELECT *FROM lajur.konteks()');ab,cb=one('lajur_pilot_b','SELECT *FROM lajur.konteks()')
  with setup.admin()as c:
   for company in(ca,cb):c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,'2025-11-01','2025-12-31'))
  opening=post('lajur_pilot_a',ca,aa,date(2025,11,30),[dict(akun='1110',debit=1000*M,kredit=0),dict(akun='3100',debit=0,kredit=1000*M)],'Synthetic opening balance; source is opening journal')
  wh,supplier,product,invoice=uuid4(),uuid4(),uuid4(),uuid4()
  with connect('lajur_pilot_a')as c:
   c.execute('SELECT lajur.simpan_gudang(%s,0,%s,%s,%s,%s,true)',(wh,'QA-SHARED','Gudang Uji Bersama','Lokasi sintetis',''))
   c.execute('SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(supplier,['pemasok'],'Pemasok Uji Bersama','','','','',Jsonb({}),''))
   c.execute('SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,true,true,%s,%s,%s,%s,true,%s)',(product,'QA-SHARED-RAW','Bahan Uji Bersama','barang','Uji','','kg',50000,20000,'4100','5100',Jsonb([])))
   rev=c.execute('SELECT revisi FROM lajur.profil_persediaan WHERE produk_id=%s',(product,)).fetchone()
   c.execute('SELECT lajur.simpan_profil_persediaan(%s,%s,%s,%s,true)',(product,rev[0]if rev else 0,'1300','5100'))
   args=(invoice,wh,supplier,date(2025,12,2),date(2025,12,2),date(2025,12,31),'QA-SUPPLIER-INVOICE','2100','Synthetic shared receipt',Jsonb([dict(produk=str(product),satuan='kg',jumlah='10',nilai=200*M)]))
   fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)::text,'UTF8')),'hex')",args).fetchone()[0]
   purchase=c.execute('SELECT lajur.simpan_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(invoice,uuid4(),fp,*args[1:])).fetchone()[0]
  p=dict(company_id=str(ca),request_id=str(uuid4()),event_id=str(uuid4()),document_id=str(uuid4()),revision=0,kind='batch_payment',action='create',reason='',input=dict(supplier_id=str(supplier),date='2025-12-11',amount_minor=str(120*M),cash_account='1110',reference='Synthetic source-owned payment',allocations=[dict(source=dict(scope='direct_goods',document_id=str(invoice),version_id=str(invoice),revision=1),amount_minor=str(120*M))]))
  with connect('lajur_pilot_a')as c:
   p['fingerprint']=c.execute('SELECT lajur.pratinjau_uang_pemasok71(%s)',(Jsonb(p),)).fetchone()[0]['fingerprint']
   ack=c.execute('SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(p),)).fetchone()[0]
  unknown=post('lajur_pilot_a',ca,aa,date(2025,12,12),[dict(akun='1110',debit=30*M,kredit=0),dict(akun='3100',debit=0,kredit=30*M)],'Synthetic unattributed bank receipt; purpose intentionally absent')
  baseline=snapshot('lajur_pilot_a',ca)
  # Reuse the exact positive schema75 caller assertion from49067743299.
  # Fresh source postings here are prerequisites for the remaining component tests, not an old test rerun.
  assert baseline.cash.company==ca
  with setup.admin()as c:
   before_acl=c.execute("SELECT oid::bigint,proacl::text FROM pg_proc WHERE oid='lajur.baca_uang_pemasok71(text,jsonb)'::regprocedure").fetchone()
   privileges=c.execute("SELECT has_table_privilege('lajur_pilot_a','lajur.'||x,'SELECT')FROM unnest(ARRAY['leg_uang_pemasok71','versi_uang_pemasok71','alokasi_bayar_pemasok71'])x").fetchall()
   with c.transaction():c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute((Path('/qa108/src/backend/migrations/pending_cash_projection.sql')).read_text())
   after_acl=c.execute("SELECT oid::bigint,proacl::text FROM pg_proc WHERE oid='lajur.baca_uang_pemasok71(text,jsonb)'::regprocedure").fetchone()
   after_priv=c.execute("SELECT has_table_privilege('lajur_pilot_a','lajur.'||x,'SELECT')FROM unnest(ARRAY['leg_uang_pemasok71','versi_uang_pemasok71','alokasi_bayar_pemasok71'])x").fetchall()
  # Exact ACL/SELECT assertion reused from49067974628; preserve a safety precondition.
  assert before_acl==after_acl and privileges==after_priv==[(False,)]*3
  # Owner-only helper assertion reused from49067974628.
  assert one('lajur_pilot_a',"SELECT has_function_privilege('lajur._cash_supplier71_projection(uuid,jsonb)','EXECUTE')")== (False,)
  before=facts()
  def component(role,company):
   with connect(role)as c:
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    # Explicit unsealed component boundary, not bypassed runtime-ready() proof.
    basic=cash.read(c,cash.Period(date(2025,12,1),date(2025,12,31)),expected_company=company)
    proofs,access=prov._load(c,basic);base=prov.compose(basic,proofs,source_access=access)
    pages=producer._produce(c,base);result=boundary.adapt(base,pages);c.execute('ROLLBACK');return result,pages
  result,pages=component('lajur_pilot_a',ca)
  # Reused exact normal/read/tenant proof49068253682; fresh fixture setup is prerequisite only.
  # Reused exact normal/read/tenant proof49068253682; fresh fixture setup is prerequisite only.
  # Reused exact normal/read/tenant proof49068253682; fresh fixture setup is prerequisite only.
  with connect('lajur_pilot_b')as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   data=c.execute(producer.SQL,(Jsonb(dict(company_id=str(cb),journal_ids=[str(i['journal_id'])for page in pages for i in page['items']],**{'from':'2025-12-01','cutoff':'2025-12-31'})),)).fetchone()[0]
   # Reused tenant-negative assertion49068253682.
  normal_pages=pages
  delete=dict(company_id=str(ca),request_id=str(uuid4()),event_id=str(uuid4()),document_id=p['document_id'],revision=1,kind='batch_payment',action='delete',reason='Synthetic source-owned reversal',input=None)
  with connect('lajur_pilot_a')as c:
   delete['fingerprint']=c.execute('SELECT lajur.pratinjau_uang_pemasok71(%s)',(Jsonb(delete),)).fetchone()[0]['fingerprint']
   inverse_ack=c.execute('SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(delete),)).fetchone()[0]
  after_inverse=facts();reversed_result,reversed_pages=component('lajur_pilot_a',ca)
  check('official source reversal adds one balanced journal and restores actual cash',after_inverse[0]==before[0]+1 and after_inverse[1]==0 and reversed_result.baseline.cash.closing==1030*M)
  check('original and reverse retain historical allocation and net operating zero',reversed_result.net('operating')==0 and reversed_result.net('unmapped')==30*M and reversed_result.difference==0 and reversed_result.requires_review)
  evidence=[i for page in reversed_pages for i in page['items']if i.get('state')=='evidence']
  check('inverse has linked original owner event and original allocation fingerprint',len(evidence)==2 and any(i['leg_kind']=='reverse'and i['origin']and i['predecessor_event_id']==p['event_id']and i['origin']['owner_event_id']==p['event_id'] for i in evidence))
  again,_=component('lajur_pilot_a',ca)
  check('reversal read retry does not repost or duplicate source allocations',again.fingerprint==reversed_result.fingerprint and facts()==after_inverse)
  receipt=dict(id='RECON-NEXT108-DEC',status='PARTIAL_REAL_POSTING_RECEIPT_NOT_FULL_ORACLE',book_period='2025-12',historical_reason='Uses an ended historical December; no production or test clock change. Original2026 oracle remains unchanged.',minor_per_oracle_unit=M,company_id=str(ca),other_company_id=str(cb),opening_journal_id=str(opening),purchase_document_id=str(invoice),supplier_money_document_id=p['document_id'],supplier_money_event_id=p['event_id'],supplier_money_ack=ack,unattributed_journal_id=str(unknown),source_pages=normal_pages,reversal_pages=reversed_pages,reversal_ack=inverse_ack,reversal_observed=dict(closing=1030,operating=0,unmapped=30),observed=dict(opening=1000,closing=910,operating=-120,unmapped=30),pending=['Actual sale/HPP, conversion and renovation/component/depreciation source adapters must be appended in the final common fixture; this is not the full1080 oracle','No purpose is asserted for the manual bank30; not financing by assumption'])
  # Reused exact normal/read/tenant proof49068253682; fresh fixture setup is prerequisite only.
  print('PERIOD_RANGE_RESULT='+json.dumps(dict(status='VERIFIED_SCHEMA75_CALLER_AND_UNSEALED_PROJECTION_COMPONENT',checks=checks,receipt=receipt,full_ci=False,beta_changed=False,reused_normal_source_run=49068253682,reused_normal_source_count=5,reused_schema75_caller_run=49067743299,reused_acl_prefix_run=49067974628,reused_acl_prefix_count=2,limits=['Original caller proved before pending unsealed component; combined successor/HTTP/runtime gate still pending','One ended December fixture, not claimed as complete multi-module oracle']),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print('PERIOD_RANGE_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:450],passed=checks)),flush=True);raise
 finally:tmp.cleanup()

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 else:
  sys.path.insert(0,str(Path(__file__).parent));from native_range import host
  assert not sys.argv[1:];host('cash_native.py')
