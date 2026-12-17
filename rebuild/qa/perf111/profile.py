"""One bounded metadata76 performance experiment; no hosted data or deploy.

Real official Actions PG18.7, socket-only owned fixture. HTTP uses the genuine
ASGI journal entry points, sessions, tenant roles and SQL through a documented
fixture connection seam. This does NOT measure public TLS, browser rendering,
Rust or production network latency. Source, schema, workload and limits match
between ABBA variants. No cached verdict and no production config impersonation.
"""
import asyncio, contextvars, hashlib, json, math, os, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path
from uuid import uuid4,uuid5,NAMESPACE_URL
BASE='de47b740961d0a3d24329bf6a5f2ce073f7ec408'
ROOT=Path(__file__).resolve().parents[3]
TRACE=contextvars.ContextVar('perf111_trace',default=None)
def digest(x):return hashlib.sha256(x if isinstance(x,bytes)else x.encode()).hexdigest()
def run(args,timeout=120,input=None):
 p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,input=input)
 if p.returncode:
  for line in p.stdout.splitlines():
   if line.startswith('PERF111_FAILURE='):print(line,flush=True)
  raise RuntimeError('Owned fixture command failed: '+Path(args[0]).name)
 return p.stdout
def emit(tag,data):print(tag+'='+json.dumps(data,sort_keys=True,default=str),flush=True)
def metric(values):
 x=sorted(values);n=len(x)
 return dict(n=n,p50=round(x[math.ceil(n*.50)-1],3),p95=round(x[math.ceil(n*.95)-1],3),p99=round(x[math.ceil(n*.99)-1],3),maximum=round(x[-1],3))
class Cursor:
 def __init__(self,raw):self.raw=raw
 def __getattr__(self,k):return getattr(self.raw,k)
 def fetchone(self):
  t=time.perf_counter()
  try:return self.raw.fetchone()
  finally:
   trace=TRACE.get()
   if trace is not None:trace['fetch_ms']+=(time.perf_counter()-t)*1000
 def fetchall(self):
  t=time.perf_counter()
  try:return self.raw.fetchall()
  finally:
   trace=TRACE.get()
   if trace is not None:trace['fetch_ms']+=(time.perf_counter()-t)*1000
class Connection:
 def __init__(self,raw):self.raw=raw
 def __getattr__(self,k):return getattr(self.raw,k)
 def __enter__(self):self.raw.__enter__();return self
 def __exit__(self,*a):
  try:return self.raw.__exit__(*a)
  finally:
   trace=TRACE.get()
   if trace is not None:trace['closes']+=1
 def close(self):
  self.raw.close()
  trace=TRACE.get()
  if trace is not None:trace['closes']+=1
 def execute(self,q,p=None,**kw):
  t=time.perf_counter()
  try:return Cursor(self.raw.execute(q,p,**kw))
  finally:
   trace=TRACE.get()
   if trace is not None:
    ms=(time.perf_counter()-t)*1000;key=digest(str(q))
    trace['queries']+=1;trace['sql_ms']+=ms
    trace['hash_ms'][key]=trace['hash_ms'].get(key,0)+ms
class HTTP:
 def __init__(self,app):self.app=app
 async def __call__(self,scope,receive,send):
  async def reply(m):
   trace=TRACE.get()
   if trace is not None and m['type']=='http.response.body':
    body=m.get('body',b'');now=(time.perf_counter()-trace['start'])*1000
    if b'<main 'in body:trace.setdefault('framework_ms',now)
    if b'#loading-state,#page-scaffold{display:none}'in body:trace['data_ms']=now
    if b'Data belum dapat ditampilkan.'in body:trace['held']=True
   await send(m)
  await self.app(scope,receive,reply)
def sample(source,label,block):
 # Separate process imports the exact source variant; no warm module swapping.
 sys.path[:0]=[str(Path(source)/'rebuild'),str(Path(source)/'rebuild/tools'),'/tmp/perf111-http-deps']
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 private=json.load(sys.stdin)
 import psycopg
 from psycopg import sql
 from unittest.mock import patch
 from fastapi import FastAPI
 from starlette.testclient import TestClient
 from app import db,web,jurnal_umum as domain,jurnal_umum_web as routes,jadwal_runner
 from app.list_paging import ListPreferences
 os.environ['LAJUR_JURNAL_MANUAL_ENABLED']='1'
 def connect(role):
  started=time.perf_counter()
  raw=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
  raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
  raw.autocommit=False
  trace=TRACE.get()
  if trace is not None:
   trace['connects']+=1;trace['connect_ms']+=(time.perf_counter()-started)*1000
  return Connection(raw)
 app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.add_middleware(ListPreferences);app.include_router(routes.router)
 observations=[]
 from contextlib import ExitStack
 with ExitStack()as stack:
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(32))))
  # No auth/session/validator is stubbed: all run on actual fixture roles and RLS.
  for name in ('listing','general_listing'):
   fn=getattr(domain,name)
   def measured(*args,_fn=fn,**kwargs):
    result=_fn(*args,**kwargs);trace=TRACE.get()
    if trace is not None:trace['rows']=len(result);trace['identities']=digest(json.dumps(result,sort_keys=True,default=str))
    return result
   stack.enter_context(patch.object(domain,name,side_effect=measured))
  client=TestClient(HTTP(app),base_url='https://fixture.invalid')
  try:
   for who in ('A','B'):
    for route in ('/jurnal-manual','/jurnal-umum'):
     for i in range(6): # one primer then five measured per route/tenant/block
      t=dict(start=time.perf_counter(),queries=0,sql_ms=0,fetch_ms=0,connects=0,closes=0,connect_ms=0,hash_ms={})
      token=TRACE.set(t)
      try:r=client.get(route+'?per_page=20',headers={'cookie':'lajur_session='+private['tokens'][who]+'; lajur_csrf='+private['csrf']})
      finally:TRACE.reset(token)
      elapsed=(time.perf_counter()-t.pop('start'))*1000
      assert r.status_code==200 and not t.get('held')and t.get('rows')==21,'Actual journal route did not return requested page20 plus lookahead'
      assert t['connects']==t['closes'],'Connection not released'
      assert 'data_ms'in t and 'framework_ms'in t,'Missing complete ASGI streamed data'
      t.update(ms=elapsed,framework_to_data_ms=t['data_ms']-t['framework_ms'],route=route,tenant=who,label=label,block=block,primer=i==0)
      observations.append(t)
  finally:client.close()
 # Metadata-only cohort: four actual validators, no due picker or job dispatch.
 from app import biaya_dimuka_runner as prepaid,jurnal_berulang_runner as recurring,biaya_berulang58_runner as expense,aset_susut62_runner as asset
 async def cohort():
  opened=0;closed=0;queries=0
  async def factory():
   nonlocal opened;opened+=1
   raw=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
   await raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier('lajur_pilot_identity')))
   await raw.set_autocommit(False)
   class Async:
    async def execute(self,*a,**kw):
     nonlocal queries;queries+=1;return await raw.execute(*a,**kw)
    async def close(self):
     nonlocal closed;closed+=1;await raw.close()
   return Async()
  validators=[m.spec().ready for m in (prepaid,recurring,expense,asset)]
  started=time.perf_counter();result=await asyncio.gather(*(jadwal_runner.metadata_ready(v,factory)for v in validators))
  assert result==[True]*4 and opened==closed==1,'Real metadata cohort drift/connection regression'
  return dict(ms=(time.perf_counter()-started)*1000,queries=queries,connects=opened,closes=closed)
 import resource
 usage=resource.getrusage(resource.RUSAGE_SELF)
 emit('PERF111_SAMPLE',dict(label=label,block=block,observations=observations,worker=asyncio.run(cohort()),
  python_cpu_seconds=usage.ru_utime+usage.ru_stime,python_max_rss_kib=usage.ru_maxrss))
def inside():
 assert os.geteuid()!=0 and os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current
 baseline=Path('/qa111/base/rebuild/app/next110_registry.sql').read_text()
 candidate=current.REGISTRY_SQL
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 check('Exact source127 baseline registry SQL',digest(baseline)=='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3')
 check('Exact reviewed candidate SQL and startup pin',digest(candidate)==current.REGISTRY_SQL_SHA=='82442ff9cf44c5c7bfa272754d6c4e66b9842f1ce9324e4bc14dbafa824c92e5')
 check('Current canonical120 identity/hash contract remains pinned',current.pinned()and current.REGISTRY_SHA=='7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a')
 with tempfile.TemporaryDirectory(prefix='perf137-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   check('Exact native schema76 ready',current.ready(c))
   snapshot=startup76.facts(core,c,time.monotonic()+90)
  for role in ('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity'):
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    check('Exact unchanged positive hash and startup ready '+role,c.execute(baseline).fetchone()==c.execute(candidate).fetchone()==(current.REGISTRY_SHA,)and current.ready(c))
    c.execute('ROLLBACK')
  # Independent controlled metadata drift, confined to rollback-only owner fixture transactions.
  with setup.admin()as c:
   old=c.execute("SELECT provolatile FROM pg_proc WHERE oid='lajur._angka_penyesuaian_aset(text,integer,integer)'::regprocedure").fetchone()[0]
   volatility='IMMUTABLE'if old!='i'else'VOLATILE'
   probes=[('function volatility',"ALTER FUNCTION lajur._angka_penyesuaian_aset(text,integer,integer) "+volatility),
    ('controlled relation column',"ALTER TABLE lajur.aset_register ADD COLUMN perf137_probe text"),
    ('current module marker',"UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi='0076_laporan_periode_aset'")]
   for label,statement in probes:
    c.execute('BEGIN')
    try:
     c.execute(statement)
     left=c.execute(baseline).fetchone();right=c.execute(candidate).fetchone()
     check('Same fail-closed drift result '+label,left==right and not current.ready(c))
     if label!='current module marker':check('Registry hash rejects controlled '+label,left==(None,))
    finally:c.execute('ROLLBACK')
   for label,statement in [
    ('unrelated relation',"CREATE TABLE lajur.perf137_unrelated(id integer)"),
    ('unrelated function',"CREATE FUNCTION lajur.perf137_unrelated()RETURNS integer LANGUAGE sql AS 'SELECT 1'"),
    ('noncontrolled overload',"CREATE FUNCTION lajur._angka_penyesuaian_aset(boolean)RETURNS integer LANGUAGE sql AS 'SELECT 1'")]:
    c.execute('BEGIN')
    try:
     c.execute(statement)
     check('Unchanged exact scope ignores '+label,c.execute(baseline).fetchone()==c.execute(candidate).fetchone()==(current.REGISTRY_SHA,)and current.ready(c))
    finally:c.execute('ROLLBACK')
   check('Every probe rolled back and exact ready again',current.ready(c))
  observations=[];plans=[]
  def cpu():
   return sum(float(Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines()[i].split()[1])for i in range(1)if Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines()[i].split()[0]=='usage_usec')/1000000
  with setup.admin()as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   for block,label in enumerate(('baseline','candidate','candidate','baseline')):
    query=baseline if label=='baseline'else candidate
    c.execute(query).fetchone()
    before_cpu=cpu();started=time.perf_counter()
    samples=[]
    for i in range(8):
     t=time.perf_counter();value=c.execute(query).fetchone();ms=(time.perf_counter()-t)*1000
     assert value==(current.REGISTRY_SHA,);samples.append(ms)
    observations.append(dict(block=block,label=label,latency_ms=samples,wall_ms=(time.perf_counter()-started)*1000,cgroup_cpu_seconds=cpu()-before_cpu))
   for label,query in [('baseline',baseline),('candidate',candidate)]:
    plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,TIMING FALSE,FORMAT JSON) '+query).fetchone()[0][0]
    plans.append(dict(label=label,query_sha256=digest(query),plan=plan))
   c.execute('ROLLBACK')
   startup76.same_facts(snapshot,startup76.facts(core,c,time.monotonic()+90))
   check('Canonical facts unchanged after metadata-only test',True)
   check('No leaked clients/idle transactions',c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,))
  summary={label:dict(latency_ms=metric([x for b in observations if b['label']==label for x in b['latency_ms']]),cgroup_cpu_seconds=sum(b['cgroup_cpu_seconds']for b in observations if b['label']==label))for label in ('baseline','candidate')}
  emit('PERF111_RESULT',dict(status='VERIFIED_COMPONENT_ONLY_NOT_RELEASE_ACCEPTANCE',experiment='perf137-registry-pushdown',baseline=BASE,candidate=os.environ['CANDIDATE_SHA'],schema='0076',postgres='18.7',
   resources=dict(cpu=.5,ram_bytes=500000000,network='none'),checks=checks,observations=observations,metrics=summary,plans=plans,
   reused_proofs=['No unchanged UI/paging/accounting/identity or lease tests repeated; source127 baseline facts compared directly'],
   limits=['Native component query only, not HTTP or TLS latency','No production data, no business posting or new grants','New startup hash/delta tested, old scalar cache not used','Mixed application load delta still required if this hypothesis merits further work'],
   full_ci=False,beta_changed=False))
def owned_name():
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT']
 assert run_id.isdigit()and attempt.isdigit()
 return 'lajur-perf111-'+run_id+'-'+attempt
def cleanup():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 name=owned_name();p=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if p.returncode:return
 info=json.loads(p.stdout)[0]
 assert info['Config']['Labels'].get('lajur.qa.run')==os.environ['GITHUB_RUN_ID']and info['Config']['Labels'].get('lajur.qa.scope')=='perf111'
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 emit('PERF111_CLEANUP',dict(container_removed=True,fixture_volumes_removed=True))
def host():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/perf111-catalogue'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'
 head=os.environ['CANDIDATE_SHA'];assert re.fullmatch('[0-9a-f]{40}',head)and head==run(['git','rev-parse','HEAD']).strip()
 assert run(['git','merge-base',BASE,head]).strip()==BASE
 changed=set(run(['git','diff','--name-only',BASE,head]).splitlines())
 # PERF137 successor scope explicitly requested for official review on 17 Dec2026.
 # The old PERF111 BASE110 allowlist is preserved in its immutable commit09b95c4.
 # This is a new exact source127 experiment, not an allowlist relaxation for arbitrary code.
 allowed={'rebuild/app/next110_registry.sql','rebuild/app/next110_startup.py','rebuild/tools/next110_ap_bundle.py','rebuild/tools/next110_registry76_installer.sql','rebuild/qa/perf111/profile.py','docs/qa/perf137/REVIEW.md'}
 assert changed==allowed
 for path in ('rebuild/qa/perf111/profile.py','rebuild/app/next110_startup.py','rebuild/tools/next110_ap_bundle.py'):
  import ast
  ast.parse((ROOT/path).read_text(),filename=path)
 assert digest((ROOT/'rebuild/tools/next110_registry76_installer.sql').read_bytes())=='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
 from hashlib import sha1
 def blob(path):
  data=(ROOT/path).read_bytes()
  return sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
 frozen={'.github/workflows/perf111-catalogue.yml':'4c2f0478085dc040ebbc8ee7a16d8b1e89d1a075',
  'rebuild/app/catalogue_epoch120.py':'8593d72167142ff49466489c349476199fd95f05',
  'rebuild/app/catalogue_reads118.py':'b7af816cbe805bbaa198f0392008306a4213e5f6',
  'rebuild/app/catalogue_projection111.py':'12b94aa25d89acaa564e392526739ad9ee2d0f01',
  'rebuild/app/jurnal_umum.py':'ea378112a13e6fdf73006f0c149de73f3ae9f433'}
 assert all(blob(path)==value for path,value in frozen.items())
 assert digest((ROOT/'rebuild/app/next110_registry.sql').read_bytes())=='82442ff9cf44c5c7bfa272754d6c4e66b9842f1ce9324e4bc14dbafa824c92e5'
 out=Path(os.environ['PROFILE_OUT']);assert out.parent==Path(os.environ['RUNNER_TEMP'])and out.name=='lajur-perf111'and not out.exists()
 out.mkdir(mode=0o700);name=owned_name();image=os.environ['PERF111_IMAGE']
 assert image=='lajur-perf111:'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+os.environ['GITHUB_RUN_ID'],'--label','lajur.qa.scope=perf111','--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src','/qa111/base'])
  for part in ('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  # Code-only baseline from the known remote parent, without git history or env.
  with tempfile.TemporaryDirectory(prefix='perf111-code-')as tmp:
   archive=Path(tmp)/'base.tar'
   with archive.open('wb')as dst:subprocess.run(['git','archive',BASE,'rebuild','backend','docs'],stdout=dst,check=True)
   run(['docker','cp',str(archive),name+':/qa111/base.tar'])
   run(['docker','exec',name,'tar','-xf','/qa111/base.tar','-C','/qa111/base'])
   run(['docker','exec',name,'rm','/qa111/base.tar'])
  wheels=Path(os.environ['PERF111_WHEELS'])
  assert wheels.parent==Path(os.environ['RUNNER_TEMP'])and wheels.name=='lajur-perf111-wheels'
  run(['docker','cp',str(wheels),name+':/qa111/wheels'])
  run(['docker','exec','--user','postgres',name,'/usr/local/bin/python','-m','pip','install','--no-index','--no-deps','--find-links','/qa111/wheels','--target','/tmp/perf111-http-deps','httpx==0.28.1','httpcore==1.0.9','certifi'])
  (out/'fixture-dependencies.json').write_text(json.dumps(dict(wheels=sorted(p.name for p in wheels.glob('*.whl')),production_requirements_changed=False)))
  (out/'unit.json').write_text(json.dumps(dict(status='NOT_REPEATED_UNCHANGED_SCOPE',scope='Old PERF111 units are not claimed as new registry proof; new native checks below')))
  raw=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+os.environ['GITHUB_RUN_ID'],'-e','CANDIDATE_SHA='+head,name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf111/profile.py','--inside'],timeout=900)
  lines=[s for s in raw.splitlines()if s.startswith(('PERF111_RESULT=','PERF111_PROGRESS='))]
  result=[s for s in lines if s.startswith('PERF111_RESULT=')];assert len(result)==1
  (out/'result.json').write_text(result[0].split('=',1)[1])
  for line in lines:print(line,flush=True)
 finally:cleanup()
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--inside']:inside()
  elif sys.argv[1:]==['--cleanup']:cleanup()
  elif len(sys.argv)==5 and sys.argv[1]=='--sample':sample(sys.argv[2],sys.argv[3],int(sys.argv[4]))
  else:assert not sys.argv[1:];host()
 except BaseException as e:
  emit('PERF111_FAILURE',dict(type=type(e).__name__,message=str(e)[:180]));raise
