"""NEW Purchasing source/core compile gate only. Reuses prior13 and reports15.
No adoption stub, financial positive claim, new grant, Beta or full CI.
"""
import json,os,sys,tempfile,hashlib,subprocess,time,re
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
FRAGMENTS=('pending_purchasing_improvement_source.sql','pending_asset_source_identity_bridge.sql','pending_purchasing_improvement_target.sql','pending_purchasing_improvement_owner.sql','pending_purchasing_improvement_reversal.sql','pending_purchasing_improvement_source37.sql','pending_purchasing_improvement_core.sql')
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 from app import startup75 as driver,migration_ownership_core as core
 import native_startup75 as setup
 from purchasing_improvement_source import compose
 checks=[];stage='seed';statement=None
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 tmp=tempfile.TemporaryDirectory(prefix='purchasing-source-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  expected=compose();assert expected['sql']==Path('/qa108/src/backend/migrations/pending_purchasing_improvement_core.sql').read_text()
  signatures=[x['signature']for x in expected['patches']]+['lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)']
  with setup.admin()as c:
   before={sig:c.execute('SELECT oid::bigint,proacl::text,pg_get_functiondef(oid)FROM pg_proc WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()for sig in signatures}
   original_tables=set(x[0]for x in c.execute("SELECT relname FROM pg_class WHERE relnamespace='lajur'::regnamespace"))
   original_functions=set(x[0]for x in c.execute("SELECT oid FROM pg_proc WHERE pronamespace='lajur'::regnamespace"))
   ledger=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
   pin=json.loads(Path('/qa108/src/rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
   for n,h in sorted(pin['pins'].items()):
    data=Path('/qa108/src',n).read_bytes();assert hashlib.sha256(data).hexdigest()==h;c.execute(data.decode())
   # Prior13 native ports and worker/source37 are prerequisites, not rerun cases.
   for name in ['pending_asset_event_adapter.sql','pending_asset_due_adapter.sql','pending_asset_worker_bridge.sql','pending_journal_source_bridge.sql','pending_asset_request_ports.sql','pending_asset_authority_ports.sql']:
    c.execute(Path('/qa108/src/backend/migrations',name).read_text())
   for name in FRAGMENTS:
    stage=name;c.execute(Path('/qa108/src/backend/migrations',name).read_text())
   check('new Purchasing source, target, reversal and four exact core patches compile together against real schema75',True)
   check('all four existing core OIDs and ACLs remain unchanged',all(before[sig][:2]==c.execute('SELECT oid::bigint,proacl::text FROM pg_proc WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()for sig in signatures))
   new_private=[x[0]for x in c.execute("SELECT oid::regprocedure::text FROM pg_proc WHERE pronamespace='lajur'::regnamespace")if x[0].split('(')[0].split('.')[-1]in ['_fakta_perbaikan_pembelian','_simpan_tujuan_perbaikan65','_akui_perbaikan_pembelian65','_balik_perbaikan_pembelian65','_bukti_pembalik_perbaikan65','_sumber_jurnal_perbaikan_pembelian']]
   check('new producer/helper ports stay private to owner for app, identity and System',len(new_private)==6 and all(not c.execute("SELECT has_function_privilege(%s,%s,'EXECUTE')",(role,sig)).fetchone()[0]for role in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor']for sig in new_private))
   c.execute('RESET ROLE')
   tables=['tujuan_perbaikan_pembelian','alokasi_perbaikan_pembelian','kesiapan_perbaikan_pembelian','pembalik_perbaikan_pembelian','antrean_bukti_perbaikan65']
   check('all new source tables force tenant RLS and expose no raw SELECT to application roles',all(c.execute('SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE oid=to_regclass(%s)',('lajur.'+name,)).fetchone()==(True,True)and all(not c.execute("SELECT has_table_privilege(%s,%s,'SELECT')",(role,'lajur.'+name)).fetchone()[0]for role in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor'])for name in tables))
   check('DDL/core adaptation does not alter existing posted ledger',ledger==c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone())
   c.execute('ROLLBACK')
   restored={sig:c.execute('SELECT oid::bigint,proacl::text,pg_get_functiondef(oid)FROM pg_proc WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()for sig in signatures}
   check('transaction rollback restores exact preexisting definitions/OIDs/ACL and removes new relations/functions',before==restored and original_tables==set(x[0]for x in c.execute("SELECT relname FROM pg_class WHERE relnamespace='lajur'::regnamespace"))and original_functions==set(x[0]for x in c.execute("SELECT oid FROM pg_proc WHERE pronamespace='lajur'::regnamespace")))
  print('NEXT108_PURCHASING_SOURCE_RESULT='+json.dumps(dict(status='VERIFIED_NATIVE_SOURCE_COMPILE_ACL_ROLLBACK_ONLY',checks=checks,source_sha256={name:hashlib.sha256(Path('/qa108/src/backend/migrations',name).read_bytes()).hexdigest()for name in FRAGMENTS},reused_native_ports=13,reused_report_callbacks=15,full_ci=False,beta_changed=False,limits=['No positive financial posting/adoption/tenant business/retry/race proof yet','Full registry/worker fences, return-route dependency and compatible successor rollback still required','No source recording or release-ready claim']),sort_keys=True),flush=True)
 except BaseException as e:
  print('NEXT108_PURCHASING_SOURCE_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),stage=stage,position=getattr(getattr(e,'diag',None),'statement_position',None),message=str(e)[:700],passed=checks)),flush=True);raise
 finally:tmp.cleanup()

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT108_PURCHASING_SOURCE_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']==BASE and event['head']['repo']['private']and event['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert event['head']['sha']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-purchasing-source-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_purchasing_source.py','--inside'],timeout=240)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_PURCHASING_SOURCE_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_PURCHASING_SOURCE_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-purchasing-source-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_PURCHASING_SOURCE_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
