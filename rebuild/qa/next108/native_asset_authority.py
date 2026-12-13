"""Two live manual-authority ports compile/held gate only; no adoption stub or posting."""
import json,os,sys,tempfile,hashlib,subprocess,time,re
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from app import startup75 as driver,migration_ownership_core as core
 import native_startup75 as setup
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 tmp=tempfile.TemporaryDirectory(prefix='asset-authority-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   before=c.execute('SELECT count(*),(SELECT sum(debit-kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   context=c.execute('SELECT current_user,session_user').fetchone()
   constraint=c.execute("SELECT pg_get_constraintdef(oid)FROM pg_constraint WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check'").fetchone()[0]
   c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
   pin=json.loads(Path('/qa108/src/rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
   for n,h in sorted(pin['pins'].items()):
    data=Path('/qa108/src',n).read_bytes();assert hashlib.sha256(data).hexdigest()==h;c.execute(data.decode())
   for name in ['pending_asset_event_adapter.sql','pending_asset_due_adapter.sql','pending_asset_worker_bridge.sql','pending_journal_source_bridge.sql']:
    c.execute(Path('/qa108/src/backend/migrations',name).read_text())
   # Old compile/ACL cases are prerequisites only, hash-reused from49073482720.
   c.execute(Path('/qa108/src/backend/migrations/pending_asset_request_ports.sql').read_text())
   c.execute(Path('/qa108/src/backend/migrations/pending_asset_authority_ports.sql').read_text())
   check('two live manual-authority bodies compile against canonical schema75 types',True)
   signatures=['_otorisasi_rencana_penyesuaian_aset(uuid,jsonb,text,text)','_otorisasi_henti_penyesuaian_aset(uuid,uuid,date,text,text)']
   check('no app/identity/System role can directly invoke either private authority port',all(not c.execute("SELECT has_function_privilege(%s,%s,'EXECUTE')",(role,'lajur.'+sig)).fetchone()[0]for sig in signatures for role in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_automation_executor']))
   c.execute('RESET ROLE');assert context==c.execute('SELECT current_user,session_user').fetchone()
   check('full adoption remains closed because real source/adoption contract is still incomplete',c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==(None,))
   parent,component=uuid4(),uuid4();denied=0
   calls=[("SELECT lajur._otorisasi_rencana_penyesuaian_aset(%s,%s::jsonb,%s,%s)",(parent,"{}","mulai_komponen","Synthetic reference")),("SELECT lajur._otorisasi_henti_penyesuaian_aset(%s,%s,CURRENT_DATE,%s,%s)",(parent,component,"Synthetic reason","Synthetic reference"))]
   for query,args in calls:
    try:
     with c.transaction():c.execute(query,args)
    except psycopg.Error as exc:
     assert exc.sqlstate=='P0003'and'belum disahkan'in str(exc);denied+=1
   check('both authority bodies refuse administrative fixture probes before adoption, not a human approval token',denied==2)
   check('authority definition/probe delta creates no journal or ledger change',before==c.execute('SELECT count(*),(SELECT sum(debit-kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone())
   c.execute('ROLLBACK')
   after=c.execute("SELECT pg_get_constraintdef(oid)FROM pg_constraint WHERE conrelid='lajur.request_aset_kandidat'::regclass AND conname='request_aset_kandidat_jalur_check'").fetchone()[0]
   check('rollback removes both new authority ports and restores original global nonce constraint',constraint==after and all(c.execute('SELECT to_regprocedure(%s)',('lajur.'+sig,)).fetchone()[0]is None for sig in signatures))
  print('NEXT108_ASSET_AUTHORITY_RESULT='+json.dumps(dict(status='VERIFIED_PRIVATE_AUTHORITY_COMPILE_HELD_NOT_BUSINESS_APPROVAL',checks=checks,reused_port_native_run=49074638448,limits=['Manual plan/stop policy branches not business-tested before full source/adoption contract','No new grant/role/settings, monthly reapproval, creator dependency or activation','Not financial journal posting, source allocation or combined sealed runtime proof'],full_ci=False,beta_changed=False),sort_keys=True),flush=True)
 except BaseException as e:
  print('NEXT108_ASSET_AUTHORITY_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:450],passed=checks)),flush=True);raise
 finally:tmp.cleanup()

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT108_ASSET_AUTHORITY_FAILURE=')),None)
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
 name='lajur-asset-authority-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_asset_authority.py','--inside'],timeout=240)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_ASSET_AUTHORITY_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_ASSET_AUTHORITY_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-authority-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_ASSET_AUTHORITY_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
