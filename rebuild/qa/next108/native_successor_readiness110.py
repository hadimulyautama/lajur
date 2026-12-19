"""NEW five-principal readiness proof only; existing workflows/tests unchanged.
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
 import tempfile,asyncio
 from uuid import uuid4
 import psycopg
 from psycopg import sql
 # The five-principal checks must compile the same source120 as the app pins;
 # an older renderer is not evidence for current readiness or System metadata.
 import native_startup75 as setup,ap_improvement_successor110 as source
 from app import startup75 as driver,migration_ownership_core as core,next110_startup as candidate,pajak_pasangan_startup as old
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 with tempfile.TemporaryDirectory(prefix='successor76-readiness-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  try:
   setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
   plan=source.compose()
   # Only the changed startup selector needs fresh evidence for old75 business
   # receipts. All old SQL/ACL/source inputs remain independently hash-checked.
   for label,role in [('staff_A','lajur_pilot_a'),('staff_B','lajur_pilot_b'),('identity','lajur_pilot_identity')]:
    with setup.admin()as c:
     c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
     c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
     valid=not candidate.present(c)and old.ready(c)
     if label=='identity':valid=valid and old.expected_system_catalogue(c)==old.SYSTEM_AFTER
     check(label+' intact75 startup preserves original ready and System contract before successor install',valid)
     c.execute('ROLLBACK')
   with setup.admin()as c:
    assert old.ready(c)and not candidate.present(c)
    before=driver.facts(core,c,time.monotonic()+90)
    c.execute('BEGIN');c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)');c.execute(plan.source_sql);c.execute('COMMIT')
    check('frozen startup source and combined metadata query accept exact installed76',candidate.pinned()and candidate.ready(c))
    system=[r[0]for r in c.execute('SELECT role_name::text FROM lajur.eksekutor_perusahaan41 ORDER BY perusahaan_id')]
    assert len(system)==2
   roles=[('staff_A','lajur_pilot_a'),('staff_B','lajur_pilot_b'),('identity','lajur_pilot_identity'),('System_A',system[0]),('System_B',system[1])]
   for label,role in roles:
    with setup.admin()as c:
     c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
     c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
     if label.startswith('System'):
      # Real runner preflight uses identity; System only uses its curated registry.
      valid=candidate.feature_ready(c)
     else:valid=candidate.ready(c)
     if label=='identity':
      expected=next(x['successor_expected']for x in candidate.reference()['old75_query_expectations']if x['query_sha256']==old.SYSTEM_QUERY_SHA)
      valid=valid and candidate.expected_system_catalogue(c)==expected
     check(label+' can validate combined startup and curated registry without raw registry or private RPC access',valid and candidate.feature_ready(c)and c.execute("SELECT has_table_privilege(current_user,'lajur.migrasi_modul','SELECT'),has_function_privilege(current_user,'lajur._metadata_penyesuaian108(text[])','EXECUTE')").fetchone()==(False,False))
     c.execute('ROLLBACK')
   async def async_read(role):
    async with await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)as c:
     await c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
     await c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
     valid=(await(await c.execute(candidate.REGISTRY_SQL)).fetchone()==(candidate.REGISTRY_SHA,))if role in system else await candidate.async_ready(c)
     await c.execute('ROLLBACK');return valid
   check('actual async staff preflight and System registry validate the same frozen successor',asyncio.run(async_read('lajur_pilot_a'))and asyncio.run(async_read(system[0])))
   with setup.admin()as c:
    c.execute('BEGIN');c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.module,))
    check('new startup and feature readers refuse wrong76 marker',not candidate.ready(c)and not candidate.feature_ready(c))
    c.execute('ROLLBACK')
    check('restored marker revalidates source without changing canonical facts',candidate.ready(c))
    driver.same_facts(before,driver.facts(core,c,time.monotonic()+90))
    check('all metadata-only principal checks preserve canonical records and System authority',True)
    connections=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
    check('all principal and asynchronous fixture connections released',connections==0)
   from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
   with setup.admin()as c:
    base_core=c.execute(BASE_CATALOG).fetchone()[0];index_ready=c.execute(INDEX_READY).fetchone()[0]
   assert len(base_core)==64 and index_ready is True
   print('NEXT110_SUCCESSOR_READINESS_RESULT='+json.dumps(dict(base_core_sha256=base_core,index_ready=index_ready,status='VERIFIED_NATIVE_COMPILED_CANDIDATE_READINESS_NOT_MOUNTED_OR_RELEASED',checks=checks,module=plan.module,registry_sha256=plan.registry_sha256,reference_sha256=candidate.REFERENCE_SHA,registry_sql_sha256=candidate.REGISTRY_SQL_SHA,full_ci=False,beta_changed=False,release_ready=False,limits=['Not mounted into existing startup selection or final immutable installer','Not Rust HTTP, normal-recovery-forward image or full Reports oracle']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_SUCCESSOR_READINESS_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1400],passed=checks)),flush=True);raise

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_SUCCESSOR_READINESS_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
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
 name='lajur-successor-readiness110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_successor_readiness110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_SUCCESSOR_READINESS_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_SUCCESSOR_READINESS110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-successor-readiness110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_SUCCESSOR_READINESS110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
