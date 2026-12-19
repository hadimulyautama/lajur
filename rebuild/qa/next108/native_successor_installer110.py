"""NEW immutable owner installer proof only; existing workflows/tests unchanged.
Genuine GitHub-hosted Docker/socket-only PG18.7, real System identities and
independent source catalogue. No local forged Actions environment, clock,
private GRANT, network database, host Reports edit or release claim.
"""
import json,os,sys,time,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'

def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import tempfile,hashlib
 from uuid import uuid4
 from concurrent.futures import ThreadPoolExecutor
 # Bind the original substantive operator checks to the reviewed source120
 # artifact. Keep every owner/lock/replay/tamper/fact/cleanup assertion intact.
 import native_startup75 as setup,next110_ap_bundle as bundle
 from app import startup75 as old,startup76 as candidate,migration_ownership_core as core,next110_startup as readiness
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 with tempfile.TemporaryDirectory(prefix='successor76-installer-')as tmp:
  root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();old.execute75(core,Path('/app/approved75'),root/'source-receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
   artifact=root/'candidate76';built=bundle.build(artifact)
   check('immutable candidate manifest and SQL match exact compiled operator pins',built['manifest_sha256']==candidate.MANIFEST_SHA and built['sql_sha256']==candidate.SQL_SHA)
   operation=str(uuid4())
   first=candidate.execute76(core,artifact,root/'receipts',operation,os.environ['CANDIDATE_SHA'])
   check('existing physical owner protocol installs combined76 once and verifies all source target and historical facts',first==dict(status='COMMITTED_VERIFIED',sql_invoked=True)and not core.GLOBAL_OWNER.exists())
   repeat=candidate.execute76(core,artifact,root/'receipts',operation,os.environ['CANDIDATE_SHA'])
   check('same operation replay verifies target without invoking SQL again',repeat==dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False))
   def another(_):
    try:return candidate.execute76(core,artifact,root/'receipts',str(uuid4()),os.environ['CANDIDATE_SHA'])
    except candidate.StartupHeld as e:
     if str(e)!='Another database client is active':raise
     # Existing75 owner protocol deliberately refuses another live client,
     # including an operator waiting for the same maintenance mutex.
     return dict(status='HELD_EXCLUSIVE_CLIENT',sql_invoked=False)
   with ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(another,range(2)))
   check('two concurrent local operators safely hold or verify without SQL replay and release ownership',all(x in(dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False),dict(status='HELD_EXCLUSIVE_CLIENT',sql_invoked=False))for x in results)and not core.GLOBAL_OWNER.exists())
   check('clean retry after competing operators verifies target without SQL',another(None)==dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False))
   with setup.admin()as c:
    check('candidate startup validates state left by real psql installer',readiness.ready(c))
    from app import aset_gate62 as actual_asset_gate
    expected=next(x['successor_expected']for x in readiness.reference()['old75_query_expectations']if x['query_sha256']=='8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f')
    check('existing asset readiness and System catalogue consumers select verified76 through legacy75 bridge',actual_asset_gate.worker_ready(c)and actual_asset_gate.system_catalogue(c)==expected)
    committed_facts=candidate.facts(core,c,time.monotonic()+90)
   raw=(artifact/'approved76.psql').read_bytes();(artifact/'approved76.psql').write_bytes(raw+b'\n-- corrupt candidate test\n')
   try:candidate.load_artifact(artifact)
   except candidate.StartupHeld:rejected=True
   else:rejected=False
   (artifact/'approved76.psql').write_bytes(raw)
   check('tampered artifact rejected before any database operation',rejected and candidate.load_artifact(artifact)[1]==raw)
   with setup.admin()as c:
    candidate.same_facts(committed_facts,candidate.facts(core,c,time.monotonic()+90))
    rows=[list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
    check('closed target registry and canonical facts remain intact after replay and negative cases',rows==bundle.rows()+[[bundle.after.MODULE,bundle.after.REGISTRY_SHA]]and readiness.ready(c))
    count=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
    check('all owned installer and replay connections released',count==0)
   # Use the actual shared worker Spec/engine, with only the official local
   # fixture connection seam. No stub ready function or production TLS override.
   import asyncio,psycopg
   from psycopg import sql
   from app import jadwal_runner as engine,aset_susut62_runner as actual_runner
   async def connect(role=None):
    c=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=False)
    await c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role or'lajur_pilot_identity')))
    await c.commit();return c
   with setup.admin()as c:ledger_before=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   async def scan():return await engine.tick(engine.State(),asyncio.Event(),actual_runner.spec(),connect=connect)
   scan_result=asyncio.run(scan())
   with setup.admin()as c:
    ledger_after=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
    connections=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check('actual shared worker scans two company System roles with full identity preflight and no posting on empty due queue',not scan_result.get('not_ready')and not scan_result['timed_out']and scan_result['errors']==scan_result['failed']==scan_result['selected']==scan_result['committed']==0 and scan_result['scanned_roles']==2 and scan_result['health_updates']==2 and scan_result['health_errors']==0 and ledger_after==ledger_before and connections==0)
   print('NEXT110_SUCCESSOR_INSTALLER_RESULT='+json.dumps(dict(worker_scan=scan_result,status='VERIFIED_NATIVE_IMMUTABLE_OPERATOR76_NOT_ACTIVATED',checks=checks,artifact=built,operator_sha256=hashlib.sha256(Path(candidate.__file__).read_bytes()).hexdigest(),full_ci=False,beta_changed=False,release_ready=False,limits=['Not wired into real database startup or Railway activation','Not normal recovery forward images, RustHTTP or full Reports oracle']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_SUCCESSOR_INSTALLER_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1600],passed=checks)),flush=True);raise

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_SUCCESSOR_INSTALLER_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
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
 name='lajur-successor-installer110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_successor_installer110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_SUCCESSOR_INSTALLER_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_SUCCESSOR_INSTALLER110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-successor-installer110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_SUCCESSOR_INSTALLER110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
