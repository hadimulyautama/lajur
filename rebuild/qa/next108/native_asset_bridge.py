"""New native compile/ACL/rollback delta only. No asset posting, substitute port or seal."""
import json,os,sys,tempfile,hashlib,subprocess,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75 as driver,migration_ownership_core as core
 from shared_fixture import capture_bridge_metadata
 checks=[]
 reused=json.loads(Path('/qa108/src/rebuild/qa/next108/REUSED-ASSET-COMPILE.json').read_text());reused_prefix=set(reused['checks'])
 for name,h in reused['pins'].items():assert hashlib.sha256(Path('/qa108/src',name).read_bytes()).hexdigest()==h,name
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 tmp=tempfile.TemporaryDirectory(prefix='asset-bridge-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   before_context=c.execute('SELECT current_user,session_user').fetchone()
   before=c.execute('SELECT count(*),(SELECT sum(debit-kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   functions=['lajur._kunci_request_aset62(uuid,uuid[])','lajur.kunci_request_biaya(uuid,uuid[])','lajur.cek_request_baru_biaya(uuid,uuid)','lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid)','lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)','lajur.posting_draf(uuid,integer,date,uuid)','lajur._konteks_susut63(text)']
   ports={}
   for sig in functions:
    body,owner,acl=c.execute("SELECT pg_get_functiondef(p.oid),pg_get_userbyid(p.proowner),p.proacl::text FROM pg_proc p WHERE p.oid=to_regprocedure(%s)",(sig,)).fetchone()
    ports[sig]=dict(definition=body,owner=owner,acl=acl,sha256=hashlib.sha256(body.encode()).hexdigest())
   constraints=c.execute("SELECT conname,pg_get_constraintdef(oid)FROM pg_constraint WHERE conrelid='lajur.request_aset_kandidat'::regclass ORDER BY conname").fetchall()
   old=c.execute("SELECT p.oid::bigint,p.proacl::text,pg_get_functiondef(p.oid)FROM pg_proc p WHERE p.oid=ANY(ARRAY['lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)'::regprocedure,'lajur.aset_susut_jatuh_tempo62(integer,uuid[])'::regprocedure,'lajur._sumber_nomor_jurnal37(uuid,uuid)'::regprocedure])ORDER BY p.oid").fetchall()
   c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
   pin=json.loads(Path('/qa108/src/rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
   for name,h in sorted(pin['pins'].items()):
    data=Path('/qa108/src',name).read_bytes();assert hashlib.sha256(data).hexdigest()==h
    c.execute(data.decode())
   check('all11 exact Tim Dua fragments compile without fake shared ports or marker',True)
   missing=['_kontrak_shared_penyesuaian_aset()','_kunci_shared_penyesuaian_aset(uuid,uuid,jsonb,text)','_posting_shared_penyesuaian_aset(uuid,uuid,uuid,date,jsonb,jsonb,text)']
   check('adoption/lock/posting ports remain absent, never replaced by success stubs',all(c.execute('SELECT to_regprocedure(%s)',('lajur.'+x,)).fetchone()[0]is None for x in missing))
   for name in ['pending_asset_event_adapter.sql','pending_asset_due_adapter.sql','pending_asset_worker_bridge.sql','pending_journal_source_bridge.sql']:
    c.execute(Path('/qa108/src/backend/migrations',name).read_text())
   check('new due/event and metadata-bound old worker/source37 bridges compile together',True)
   new=c.execute("SELECT p.oid::bigint,p.proacl::text FROM pg_proc p WHERE p.oid=ANY(ARRAY['lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)'::regprocedure,'lajur.aset_susut_jatuh_tempo62(integer,uuid[])'::regprocedure,'lajur._sumber_nomor_jurnal37(uuid,uuid)'::regprocedure])ORDER BY p.oid").fetchall()
   check('three existing public/private entrypoint OIDs and ACLs unchanged',new==[(x[0],x[1])for x in old])
   new_helpers=['_sumber_jurnal_penyesuaian(uuid,uuid)','_aset_susut_penyesuaian_jatuh_tempo(uuid,integer,uuid[])','_jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)','_aset_susut_lama_berlaku(uuid,uuid,date)','_kewajiban_susut_penyesuaian(uuid,date,date,date)','_peristiwa_jurnal_penyesuaian(uuid,uuid)']
   for role in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor']:
    check(role+' cannot directly invoke any of the six private helpers',not any(c.execute("SELECT has_function_privilege(%s,%s,'EXECUTE')",(role,'lajur.'+sig)).fetchone()[0]for sig in new_helpers))
   # DDL owner is RLS-scoped; compare facts using the SAME original fixture
   # admin context on both sides. No runtime principal/permission is changed.
   c.execute('RESET ROLE')
   assert before_context==c.execute('SELECT current_user,session_user').fetchone()
   check('new definitions do not write any journal or change canonical total',before==c.execute('SELECT count(*),(SELECT sum(debit-kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone())
   c.execute('ROLLBACK')
   after=c.execute("SELECT p.oid::bigint,p.proacl::text,pg_get_functiondef(p.oid)FROM pg_proc p WHERE p.oid=ANY(ARRAY['lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)'::regprocedure,'lajur.aset_susut_jatuh_tempo62(integer,uuid[])'::regprocedure,'lajur._sumber_nomor_jurnal37(uuid,uuid)'::regprocedure])ORDER BY p.oid").fetchall()
   check('rollback restores exact definitions/OIDs/ACL and removes new source/store',old==after and c.execute("SELECT to_regclass('lajur.revisi_penyesuaian_aset_kandidat'),to_regprocedure('lajur._sumber_jurnal_penyesuaian(uuid,uuid)')").fetchone()==(None,None))
  print('NEXT108_ASSET_RESULT='+json.dumps(dict(status='VERIFIED_SOURCE_COMPILE_ACL_ROLLBACK_NOT_ASSET_POSTING',checks=checks,reused_prefix_count=len(reused_prefix),reused_prefix_run=reused['run'],ports_metadata=dict(base_sha=BASE,functions=ports,request_constraints=constraints),limits=['No domain event posted; canonical ports and typed Purchasing allocation remain incomplete','No schema marker, combined startup, final worker/cooldown, HTTP, business tenant or full financial rollback proof'],full_ci=False,beta_changed=False),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print('NEXT108_ASSET_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:450],passed=checks)),flush=True);raise
 finally:tmp.cleanup()

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT108_ASSET_FAILURE=')),None)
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
 name='lajur-asset-bridge-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_asset_bridge.py','--inside'],timeout=240)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_ASSET_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_ASSET_BRIDGE_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-bridge-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_ASSET_BRIDGE_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
