"""Scoped native delta for new same-snapshot report query; no old callback suite.
Owned PG18.7 only, no production, private grant or auth/clock workaround.
"""
import json,os,sys,time,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import tempfile,hashlib
 from uuid import uuid4
 from datetime import date
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import startup75 as driver,startup76 as candidate,migration_ownership_core as core,next110_startup as readiness,neraca,arus_kas,cash_historical_projection as historical
 checks=[];M=100000
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 def one(role,q,p=()):
  with connect(role)as c:return c.execute(q,p).fetchone()
 def post(role,company,actor,day,lines,label):
  ident,key=uuid4(),uuid4()
  with connect(role)as c:
   c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(ident,company,actor,label,Jsonb(lines)))
   return c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,day,key)).fetchone()[0]
 query=Path('/qa108/src/backend/src/persistence/dao/canonical_reports.sql').read_text();runtime_query=query.replace('$1','%(payload)s')
 def request(company,**extra):return dict(company_id=str(company),kind='cash',**{'from':'2025-12-01','to':'2025-12-31'},page=1,per_page=20,q='')|extra
 def read(role,payload):
  with connect(role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');c.execute("SET LOCAL statement_timeout='4s'")
   result=c.execute(runtime_query,dict(payload=Jsonb(payload))).fetchone();c.execute('ROLLBACK');return result[0]if result else None
 def money(v):return int(v)
 def net_group(r,kind):return sum(int(g['debit_minor'])-int(g['credit_minor'])for g in r['cash']['groups']if g['category']==kind)
 with tempfile.TemporaryDirectory(prefix='reports76-native-')as tmp:
  root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();driver.execute75(core,Path('/app/approved75'),root/'old-receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
   candidate.execute76(core,Path('/app/approved76'),root/'new-receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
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

   # Same approved source recipe, no old15 callback/assertion suite rerun.
   # An explicit pure internal transfer changes neither total cash nor profit.
   post('lajur_pilot_a',ca,aa,date(2025,12,13),[dict(akun='1120',debit=70*M,kredit=0),dict(akun='1110',debit=0,kredit=70*M)],'Synthetic internal cash transfer')
   start=time.monotonic();r=read('lajur_pilot_a',request(ca));query_ms=(time.monotonic()-start)*1000
   b=r['balance'];c=r['cash']
   check('one source76 report reconciles actual cash910 and balance1110 equals AP80 plus equity1030',int(c['opening_minor'])==1000*M and int(c['closing_minor'])==910*M and int(b['assets_minor'])==1110*M and int(b['liabilities_minor'])==80*M and int(b['equity_accounts_minor'])+int(b['result_accounts_minor'])==1030*M and r['invalid_journal_count']==0)
   check('source payment120 is operating while unattributed30 stays unknown and internal70 nets zero',net_group(r,'operating')==-120*M and net_group(r,'unmapped')==30*M and net_group(r,'financing')==0 and net_group(r,'internal')==0 and c['unmapped_journals']==1)
   with connect('lajur_pilot_a')as conn:
    conn.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    assert readiness.ready(conn)
    fresh=conn.execute(runtime_query,dict(payload=Jsonb(request(ca)))).fetchone()[0]
    balance=neraca.read(conn,neraca.Cutoff(date(2025,12,31)),expected_company=ca)
    cash=historical.read(conn,arus_kas.Period(date(2025,12,1),date(2025,12,31)),expected_company=ca)
    check('new query and established source readers agree in the identical actual RRRO snapshot',int(fresh['balance']['assets_minor'])==balance.assets and int(fresh['balance']['liabilities_minor'])==balance.liabilities and int(fresh['cash']['closing_minor'])==cash.baseline.cash.closing and net_group(fresh,'operating')==cash.net('operating')and net_group(fresh,'unmapped')==cash.net('unmapped'))
    conn.execute('ROLLBACK')
   check('forged company is rejected by DB context and second company has no foreign balances',read('lajur_pilot_b',request(ca))is None and int(read('lajur_pilot_b',request(cb))['balance']['assets_minor'])==0)
   inverse=dict(company_id=str(ca),request_id=str(uuid4()),event_id=str(uuid4()),document_id=p['document_id'],revision=1,kind='batch_payment',action='delete',reason='Synthetic canonical reversal for report delta',input=None)
   with connect('lajur_pilot_a')as conn:
    inverse['fingerprint']=conn.execute('SELECT lajur.pratinjau_uang_pemasok71(%s)',(Jsonb(inverse),)).fetchone()[0]['fingerprint']
    conn.execute('SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(inverse),)).fetchone()
   inverse_report=read('lajur_pilot_a',request(ca))
   check('official reversal preserves original legs and reconciles cash1030 AP200 with operating net zero',int(inverse_report['cash']['closing_minor'])==1030*M and int(inverse_report['balance']['assets_minor'])==1230*M and int(inverse_report['balance']['liabilities_minor'])==200*M and net_group(inverse_report,'operating')==0 and net_group(inverse_report,'unmapped')==30*M)
   for i in range(21):post('lajur_pilot_a',ca,aa,date(2025,12,14),[dict(akun='1110',debit=1,kredit=0),dict(akun='3100',debit=0,kredit=1)],'Synthetic bounded report page '+str(i))
   first=read('lajur_pilot_a',request(ca));second=read('lajur_pilot_a',request(ca,page=2));filtered=read('lajur_pilot_a',request(ca,q='no-such-journal'))
   ids=lambda x:{(z['journal_id'],z['category'],z['reason'])for z in x['cash']['rows']}
   check('twenty rows are paged server-side without duplicate rows and filters retain full totals',len(first['cash']['rows'])==20 and len(second['cash']['rows'])>0 and not ids(first).intersection(ids(second))and filtered['cash']['rows']==[]and first['cash']['closing_minor']==second['cash']['closing_minor']==filtered['cash']['closing_minor']and first['snapshot_fingerprint']==second['snapshot_fingerprint'])
   with setup.admin()as conn:
    check('all owned report connections released and real76 registry remains verified',readiness.ready(conn)and conn.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
   print('NEXT110_REPORTS_RESULT='+json.dumps(dict(status='VERIFIED_NEW_NATIVE_REPORT_QUERY_NOT_FULL_RUNTIME_OR_RECOVERY',checks=checks,query_sha256=hashlib.sha256(query.encode()).hexdigest(),single_query_ms=query_ms,actual_receipt=dict(before_cash=910,after_cash=1030,unknown=30,before_assets=1110,before_ap=80,equity=1030),beta_changed=False,full_ci=False,limits=['Not full multi-module1080 oracle','Not genuine Rust HTTP/TLS, browser or normal recovery forward proof']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_REPORTS_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1600],passed=checks)),flush=True);raise

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_REPORTS_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')=='refs/heads/diag/reports110-native'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']=='refs/heads/diag/reports110-native'
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-reports110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+run_id,'--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer',
   '--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  started=True
  for _ in range(100):
   r=subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True)
   if r.returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['Config']['Labels']['lajur.qa.run']==run_id and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
  assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in ['rebuild','backend','docs']:run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+run_id,
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_reports110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_REPORTS_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_REPORTS110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-reports110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_REPORTS110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
