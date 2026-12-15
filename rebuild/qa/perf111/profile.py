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
BASE='ee920125fa415c0d97dcd164acd1294c1148791e'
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
 import psycopg
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current,jurnal_umum
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 with tempfile.TemporaryDirectory(prefix='perf111-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   check('Exact native schema76 ready before measurement',current.ready(c))
   before=startup76.facts(core,c,time.monotonic()+90)
  # Source seed only: ordinary current local business date, canonical manual writer.
  roots={};tokens={};csrf=secrets.token_urlsafe(36)
  for who in ('A','B'):
   role='lajur_pilot_'+who.lower();roots[who]=[]
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
    actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
    choices=c.execute("SELECT r.kode FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE child.induk_kode=r.kode AND child.aktif)ORDER BY r.kode LIMIT 2").fetchall()
    assert len(choices)==2
    for i in range(60):
     root=uuid5(NAMESPACE_URL,'lajur-perf111-'+os.environ['GITHUB_RUN_ID']+who+str(i));roots[who].append(root)
     values=dict(tanggal=day.strftime('%d-%m-%Y'),nomor='',referensi='Synthetic performance '+who+' '+str(i),permintaan=str(uuid5(root,'request')),revisi='0',
      baris=[dict(akun=choices[0][0],deskripsi='Synthetic debit',debit='100.00',kredit='0'),dict(akun=choices[1][0],deskripsi='Synthetic credit',debit='0',kredit='100.00')])
     jurnal_umum.store(c,root,values,'buat')
   token=secrets.token_urlsafe(36);tokens[who]=token
   with setup.admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'1 hour')",(digest(token),actor,company,digest(csrf)))
  for who in ('A','B'):
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier('lajur_pilot_'+who.lower())))
    check('Tenant '+who+' sees its60 manual journals only',c.execute('SELECT count(*)FROM lajur.jurnal_manual').fetchone()==(60,)and c.execute('SELECT count(*)FROM lajur.jurnal_manual WHERE akar_id=%s',(roots['B'if who=='A'else'A'][0],)).fetchone()==(0,))
  with setup.admin()as c:
   check('Canonical debit equals credit after canonical fixture seeding',c.execute('SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal').fetchone()==(0,))
   snapshot=startup76.facts(core,c,time.monotonic()+90)
  blocks=[]
  for block,label in enumerate(('baseline','candidate','candidate','baseline')):
   source='/qa111/base'if label=='baseline'else'/qa108/src'
   out=run(['/usr/local/bin/python','-B',__file__,'--sample',source,label,str(block)],timeout=150,input=json.dumps(dict(tokens=tokens,csrf=csrf)))
   lines=[s for s in out.splitlines()if s.startswith('PERF111_SAMPLE=')];assert len(lines)==1
   blocks.append(json.loads(lines[0].split('=',1)[1]))
   emit('PERF111_PROGRESS',dict(block=block,label=label,requests=len(blocks[-1]['observations'])))
  # Only the owned fixture registry is perturbed; next real RR/RO request must
  # reject it. Restore in finally, and compare every canonical table afterwards.
  from app.read_snapshot95 import ReadSnapshot
  try:
   with setup.admin()as c:c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(current.MODULE,))
   for role in ('lajur_pilot_a','lajur_pilot_identity'):
    c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    with ReadSnapshot(c)as snap:check('Fresh '+role+' snapshot rejects changed76 marker after positive requests',not current.ready(snap))
  finally:
   with setup.admin()as c:c.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',(current.REGISTRY_SHA,current.MODULE))
  with setup.admin()as c:
   check('Restored exact marker revalidates without verdict cache',current.ready(c))
   startup76.same_facts(snapshot,startup76.facts(core,c,time.monotonic()+90))
   check('All measured reads preserve canonical facts and System authority',True)
   check('No leaked application connections or idle transactions',c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,))
  observations=[x for b in blocks for x in b['observations']if not x['primer']]
  for who in ('A','B'):
   for route in ('/jurnal-manual','/jurnal-umum'):
    check('Identical complete page data for '+who+route,len({x['identities']for x in observations if x['tenant']==who and x['route']==route})==1)
  summary={}
  for label in ('baseline','candidate'):
   summary[label]={}
   for route in ('/jurnal-manual','/jurnal-umum'):
    rows=[x for x in observations if x['label']==label and x['route']==route]
    summary[label][route]={k:metric([x[k]for x in rows])for k in ('ms','framework_to_data_ms','queries','sql_ms','fetch_ms','connect_ms','connects')}
   workers=[b['worker']for b in blocks if b['label']==label]
   summary[label]['worker']={k:metric([x[k]for x in workers])for k in ('ms','queries','connects')}
   summary[label]['python_cpu_seconds']=metric([b['python_cpu_seconds']for b in blocks if b['label']==label])
   summary[label]['python_max_rss_kib']=metric([b['python_max_rss_kib']for b in blocks if b['label']==label])
  plans=[]
  by_hash={}
  for x in observations:
   if x['label']=='baseline':
    for key,ms in x['hash_ms'].items():by_hash[key]=by_hash.get(key,0)+ms
  queries={digest(q):(q,p)for q,p,e in current.catalogue_checks()}
  top=[key for key in sorted(by_hash,key=by_hash.get,reverse=True)if key in queries][:3]
  for key in top:
   q,p=queries[key]
   with setup.admin()as c:
    c.execute('SET SESSION AUTHORIZATION lajur_pilot_a');c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    c.execute("SET LOCAL statement_timeout='5s'")
    plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,TIMING FALSE,FORMAT JSON) '+q,p).fetchone()[0][0]
    plans.append(dict(query_sha256=key,planning_ms=plan['Planning Time'],execution_ms=plan['Execution Time'],
     root_node=plan['Plan']['Node Type'],shared_hits=plan['Plan'].get('Shared Hit Blocks'),shared_reads=plan['Plan'].get('Shared Read Blocks'),jit=bool(plan.get('JIT'))))
    c.execute('ROLLBACK')
  emit('PERF111_RESULT',dict(status='VERIFIED_SCOPED_NATIVE_METADATA76',baseline=BASE,candidate=os.environ['CANDIDATE_SHA'],
   schema='0076',postgres='18.7',order=['A','B','B','A'],resource_limits=dict(cpu=.5,ram_bytes=500000000,network='none'),
   workload=dict(tenants=2,manual_journals_per_tenant=60,displayed_rows=20,lookahead_rows=1,concurrent_http_users=1,worker_validators=4),
   metrics=summary,metadata_plans=plans,checks=checks,observations=observations,
   limits=['ASGI TestClient plus real socket-only PostgreSQL; not public-network or TLS latency','No browser or Rust code delta; prior exact proofs reused','Cold database/100k/1m/10m/concurrency-scale matrix not measured','p99 at n20 is sample maximum, not a stable production tail','Worker n2 each is descriptive, not a production SLA'],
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
 allowed={'rebuild/app/metadata_catalogue.py','rebuild/app/read_snapshot95.py','rebuild/app/jadwal_runner.py','rebuild/app/main.py','rebuild/tests/test_metadata_catalogue111.py','rebuild/qa/perf111/profile.py','.github/workflows/perf111-catalogue.yml','docs/qa/perf111/REVIEW.md'}
 assert changed<=allowed and {'rebuild/app/metadata_catalogue.py','rebuild/qa/perf111/profile.py'}<=changed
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
  prior='a7d20a7e1f8e24dd8b33428a8600c138cc06ea01'
  same=not run(['git','diff','--name-only',prior,head,'--','rebuild/app/metadata_catalogue.py','rebuild/app/read_snapshot95.py','rebuild/app/jadwal_runner.py','rebuild/app/main.py','rebuild/tests/test_metadata_catalogue111.py']).strip()
  if not same:run(['docker','exec','--user','postgres',name,'/usr/local/bin/python','-B','/qa108/src/rebuild/tests/test_metadata_catalogue111.py'],timeout=60)
  (out/'unit.json').write_text(json.dumps(dict(status='REUSED_PASS'if same else'PASS',tests=5,proof_run=49600874983 if same else os.environ['GITHUB_RUN_ID'],scope='current76 metadata keys and unchanged lifetime boundaries')))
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
