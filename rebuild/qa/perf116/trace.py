"""Canonical-element text reuse in metadata76, same original hashes; no hosted data or deploy.

Real official Actions PG18.7, socket-only owned fixture. HTTP uses the genuine
ASGI journal entry points, sessions, tenant roles and SQL through a documented
fixture connection seam. This does NOT measure public TLS, browser rendering,
Rust or production network latency. Source, schema, workload and limits match
between ABBA variants. No cached verdict and no production config impersonation.
"""
import asyncio, contextvars, hashlib, inspect, json, math, os, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path
from uuid import uuid4,uuid5,NAMESPACE_URL
BASE='897e7ea310cfed4241196f723a2d527414b32b37'
ROOT=Path(__file__).resolve().parents[3]
TRACE=contextvars.ContextVar('perf115_trace',default=None)
def digest(x):return hashlib.sha256(x if isinstance(x,bytes)else x.encode()).hexdigest()
def run(args,timeout=120,input=None):
 p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,input=input)
 if p.returncode:
  for line in p.stdout.splitlines():
   if line.startswith('PERF116_FAILURE='):print(line,flush=True)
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
    frames=[Path(f.filename).name+':'+f.function+':'+str(f.lineno)for f in inspect.stack()[1:]if '/app/'in f.filename]
    item=trace['sql'].setdefault(key,dict(sql=str(q),params_empty=p is None or p==(),count=0,frames=frames))
    item['count']+=1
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
def inside():
 assert os.geteuid()!=0 and os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/tmp/perf116-http-deps']
 import psycopg
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current,db,web,jurnal_umum_web as routes
 from app.list_paging import ListPreferences
 from unittest.mock import patch
 from contextlib import ExitStack
 from fastapi import FastAPI
 from starlette.testclient import TestClient
 with tempfile.TemporaryDirectory(prefix='perf116-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:assert current.ready(c);before=startup76.facts(core,c,time.monotonic()+90)
  tokens={};csrf=secrets.token_urlsafe(36)
  for who in('a','b'):
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier('lajur_pilot_'+who)))
    actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
   token=secrets.token_urlsafe(36);tokens[who]=token
   with setup.admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'1 hour')",(digest(token),actor,company,digest(csrf)))
  with setup.admin()as c:before=startup76.facts(core,c,time.monotonic()+90)
  def connect(role):
   raw=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
   raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));raw.autocommit=False
   trace=TRACE.get()
   if trace is not None:trace['connects']+=1
   return Connection(raw)
  app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.add_middleware(ListPreferences);app.include_router(routes.router)
  os.environ['LAJUR_JURNAL_MANUAL_ENABLED']='1';cases=[]
  with ExitStack()as stack:
   stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
   stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
   stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(32))))
   with TestClient(HTTP(app),base_url='https://fixture.invalid')as client:
    for who in('a','b'):
     trace=dict(start=time.perf_counter(),queries=0,sql_ms=0,fetch_ms=0,connects=0,closes=0,connect_ms=0,hash_ms={},sql={})
     mark=TRACE.set(trace)
     try:response=client.get('/jurnal-umum?per_page=20',headers={'cookie':'lajur_session='+tokens[who]+'; lajur_csrf='+csrf})
     finally:TRACE.reset(mark)
     assert response.status_code==200 and not trace.get('held')and'data_ms'in trace
     assert trace['connects']==trace['closes']
     trace.pop('start');cases.append(dict(tenant=who,status=200,trace=trace))
  with setup.admin()as c:
   startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
   assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
  emit('PERF116_RESULT',dict(status='MEASURED_QUERY_CONNECTION_TRACE',source=BASE,candidate=os.environ['CANDIDATE_SHA'],cases=cases,schema='0076',facts_unchanged=True,limits=['Instrumented stack capture; not a latency benchmark','No business data, cookie, credential or parameter value emitted'],beta_changed=False,full_ci=False))
def owned_name():
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT']
 assert run_id.isdigit()and attempt.isdigit()
 return 'lajur-perf116-'+run_id+'-'+attempt
def cleanup():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 name=owned_name();p=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if p.returncode:return
 info=json.loads(p.stdout)[0]
 assert info['Config']['Labels'].get('lajur.qa.run')==os.environ['GITHUB_RUN_ID']and info['Config']['Labels'].get('lajur.qa.scope')=='perf116'
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 emit('PERF116_CLEANUP',dict(container_removed=True,fixture_volumes_removed=True))
def host():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/perf116-read'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'
 head=os.environ['CANDIDATE_SHA'];assert re.fullmatch('[0-9a-f]{40}',head)and head==run(['git','rev-parse','HEAD']).strip()
 assert run(['git','merge-base',BASE,head]).strip()==BASE
 changed=set(run(['git','diff','--name-only',BASE,head]).splitlines())
 assert changed=={'rebuild/qa/perf116/trace.py','.github/workflows/perf116-read.yml'}
 assert run(['git','hash-object','rebuild/app/worker_metadata.py']).strip()=='cf8ca44906f3ce071ef77d3133a6c436154de579'
 out=Path(os.environ['PROFILE_OUT']);assert out.parent==Path(os.environ['RUNNER_TEMP'])and out.name=='lajur-perf116'and not out.exists()
 out.mkdir(mode=0o700);name=owned_name();image=os.environ['PERF116_IMAGE']
 assert image=='lajur-perf116:'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+os.environ['GITHUB_RUN_ID'],'--label','lajur.qa.scope=perf116','--network','none','--cpus','.5','--memory','500000000',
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
  with tempfile.TemporaryDirectory(prefix='perf116-code-')as tmp:
   archive=Path(tmp)/'base.tar'
   with archive.open('wb')as dst:subprocess.run(['git','archive',BASE,'rebuild','backend','docs'],stdout=dst,check=True)
   run(['docker','cp',str(archive),name+':/qa111/base.tar'])
   run(['docker','exec',name,'tar','-xf','/qa111/base.tar','-C','/qa111/base'])
   run(['docker','exec',name,'rm','/qa111/base.tar'])
  wheels=Path(os.environ['PERF116_WHEELS'])
  assert wheels.parent==Path(os.environ['RUNNER_TEMP'])and wheels.name=='lajur-perf116-wheels'
  run(['docker','cp',str(wheels),name+':/qa111/wheels'])
  run(['docker','exec','--user','postgres',name,'/usr/local/bin/python','-m','pip','install','--no-index','--no-deps','--find-links','/qa111/wheels','--target','/tmp/perf116-http-deps','httpx==0.28.1','httpcore==1.0.9','certifi'])
  (out/'fixture-dependencies.json').write_text(json.dumps(dict(wheels=sorted(p.name for p in wheels.glob('*.whl')),production_requirements_changed=False)))
  (out/'reused.json').write_text(json.dumps(dict(metadata_allowlist_lifetime=49600874983,unchanged_purchase_routes=49707014962,worker_overlap=49702542575,business_rust_frontend='unchanged113',full_ci=False)))
  raw=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+os.environ['GITHUB_RUN_ID'],'-e','CANDIDATE_SHA='+head,name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf116/trace.py','--inside'],timeout=900)
  lines=[s for s in raw.splitlines()if s.startswith(('PERF116_RESULT=','PERF116_PROGRESS='))]
  result=[s for s in lines if s.startswith('PERF116_RESULT=')];assert len(result)==1
  (out/'result.json').write_text(result[0].split('=',1)[1])
  for line in lines:print(line,flush=True)
 finally:cleanup()
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--inside']:inside()
  elif sys.argv[1:]==['--cleanup']:cleanup()
  else:assert not sys.argv[1:];host()
 except BaseException as e:
  emit('PERF116_FAILURE',dict(type=type(e).__name__,message=str(e)[:180]));raise
