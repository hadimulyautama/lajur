"""Scoped missing execution-plan evidence on unchanged #113 synthetic PG18.7."""
import asyncio,json,os,re,secrets,subprocess,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
BASE='557df0b64f2bf86c77964eaf50509385a53952f9'
ROOT=Path(__file__).resolve().parents[3]
def run(args,timeout=120):
 p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
 if p.returncode:
  for line in p.stdout.splitlines():
   if line.startswith('PERF114_FAILURE='):print(line,flush=True)
  raise RuntimeError('Scoped worker fixture command failed: '+Path(args[0]).name)
 return p.stdout
def emit(tag,value):print(tag+'='+json.dumps(value,sort_keys=True,default=str),flush=True)
def inside():
 assert os.geteuid()!=0 and os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current
 from app import catalogue_projection111 as projection,metadata_catalogue
 from app.health_catalogue import _key
 from psycopg import sql
 with tempfile.TemporaryDirectory(prefix='perf114-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   assert current.ready(c)
   before=startup76.facts(core,c,time.monotonic()+90)
  selected,params=projection.spec(tuple(sorted(_key(q,p)for q,p,e in metadata_catalogue.checks())))
  with setup.admin()as c:
   c.execute('SET SESSION AUTHORIZATION lajur_pilot_a')
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON) '+projection.QUERY,params).fetchone()[0][0]
   c.execute('ROLLBACK')
  with setup.admin()as c:
   startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
   assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
  emit('PERF114_RESULT',dict(status='MEASURED_PLAN_ONLY',candidate=os.environ['CANDIDATE_SHA'],baseline=BASE,schema='0076',plan=plan,scopes=len(selected),resource_limits=dict(cpu=.5,ram_bytes=500000000),facts_unchanged=True,beta_changed=False,full_ci=False))
def name():
 r=os.environ['GITHUB_RUN_ID'];a=os.environ['GITHUB_RUN_ATTEMPT'];assert r.isdigit()and a.isdigit()
 return 'lajur-perf114-'+r+'-'+a
def cleanup():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 n=name();p=subprocess.run(['docker','inspect',n],capture_output=True,text=True)
 if p.returncode:return
 d=json.loads(p.stdout)[0]
 assert d['Config']['Labels'].get('lajur.qa.run')==os.environ['GITHUB_RUN_ID']and d['Config']['Labels'].get('lajur.qa.scope')=='perf114'
 run(['docker','rm','-f','-v',n]);assert not run(['docker','ps','-aq','--filter','name=^/'+n+'$']).strip()
 emit('PERF114_CLEANUP',dict(container_removed=True,fixture_volumes_removed=True))
def host():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/perf114-catalogue'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']
 head=os.environ['CANDIDATE_SHA'];assert re.fullmatch('[0-9a-f]{40}',head)and head==run(['git','rev-parse','HEAD']).strip()
 assert run(['git','merge-base',BASE,head]).strip()==BASE
 changed=set(run(['git','diff','--name-only',BASE,head]).splitlines())
 assert changed=={'rebuild/qa/perf114/catalogue.py','.github/workflows/perf114-catalogue.yml'}
 assert run(['git','hash-object','rebuild/app/worker_metadata.py']).strip()=='116cae5ed07a22f91438372f8a5f7959f036edd5'
 out=Path(os.environ['PROFILE_OUT']);assert out.parent==Path(os.environ['RUNNER_TEMP'])and out.name=='lajur-perf114'and not out.exists()
 out.mkdir(mode=0o700);n=name();image=os.environ['PERF114_IMAGE']
 assert image=='lajur-perf114:'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 try:
  run(['docker','run','-d','--name',n,'--label','lajur.qa.run='+os.environ['GITHUB_RUN_ID'],'--label','lajur.qa.scope=perf114','--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',n,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  d=json.loads(run(['docker','inspect',n]))[0];assert d['HostConfig']['NetworkMode']=='none'and not d['HostConfig']['PortBindings']and d['HostConfig']['NanoCpus']==500000000 and d['HostConfig']['Memory']==500000000
  run(['docker','exec',n,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),n+':/qa108/src/'+part])
  raw=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+os.environ['GITHUB_RUN_ID'],'-e','CANDIDATE_SHA='+head,n,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf114/catalogue.py','--inside'],timeout=360)
  lines=[x for x in raw.splitlines()if x.startswith('PERF114_RESULT=')];assert len(lines)==1
  (out/'result.json').write_text(lines[0].split('=',1)[1]);print(lines[0],flush=True)
 finally:cleanup()
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--inside']:inside()
  elif sys.argv[1:]==['--cleanup']:cleanup()
  else:assert not sys.argv[1:];host()
 except BaseException as e:
  emit('PERF114_FAILURE',dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:180]));raise
