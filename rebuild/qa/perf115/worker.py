"""Only new115 async queue, fallback and cancellation native delta.
Reuse exact49710184838 synchronous SQL/hash/HTTP evidence by AST/input binding.
Actual4s statements/20s round budget, no clock change, picker or posting.
"""
import asyncio,json,os,re,secrets,subprocess,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
BASE='8fd4e256b216eb9d04edf703c87d8c34cb329169'
ROOT=Path(__file__).resolve().parents[3]
def run(args,timeout=120):
 p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
 if p.returncode:
  for line in p.stdout.splitlines():
   if line.startswith('PERF115WORKER_FAILURE='):print(line,flush=True)
  raise RuntimeError('Scoped worker fixture command failed: '+Path(args[0]).name)
 return p.stdout
def emit(tag,value):print(tag+'='+json.dumps(value,sort_keys=True,default=str),flush=True)
def inside():
 assert os.geteuid()!=0 and os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current
 from app import jadwal_runner as engine,metadata_catalogue,aset_gate62,catalogue_projection111
 from app import biaya_dimuka_runner as prepaid,jurnal_berulang_runner as recurring,biaya_berulang58_runner as expense,aset_susut62_runner as asset
 from app.health_catalogue import HealthCatalogue
 checks=[];rounds=[];opened=0;closed=0;projection_worker=0;max_statement=0.0;max_projection=0.0;projection_active=0;projection_peak=0;statements=0
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 async def connect():
  nonlocal opened
  raw=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True,
   options='-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000',connect_timeout=3)
  await raw.execute('SET SESSION AUTHORIZATION lajur_pilot_identity')
  assert await(await raw.execute('SHOW statement_timeout')).fetchone()==('4s',)
  await raw.set_autocommit(False);opened+=1
  class Connection:
   async def execute(self,q,p=None,**kw):
    nonlocal projection_worker,max_statement,max_projection,projection_active,projection_peak,statements
    projected=q==catalogue_projection111.QUERY
    if projected:projection_worker+=1;projection_active+=1;projection_peak=max(projection_peak,projection_active)
    started=time.perf_counter()
    try:return await raw.execute(q,p,**kw)
    finally:
     elapsed=(time.perf_counter()-started)*1000;statements+=1;max_statement=max(max_statement,elapsed)
     if projected:max_projection=max(max_projection,elapsed);projection_active-=1
   async def close(self):
    nonlocal closed
    try:await raw.close()
    finally:closed+=1
  return Connection()
 def health():
  with setup.admin()as c:
   c.execute('SET SESSION AUTHORIZATION lajur_pilot_identity')
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   cached=HealthCatalogue(c,metadata_catalogue.checks())
   assert aset_gate62.health_readiness(cached)==(True,True,True)
   assert current.ready(cached)
   c.execute('ROLLBACK')
 async def exercise():
  validators=[m.spec().ready for m in(prepaid,recurring,expense,asset)]
  for ordinal in range(3):
   before=(opened,closed,statements);elapsed=[]
   async def worker(i,validator):
    await asyncio.sleep(i*.2)
    started=time.perf_counter()
    value=await engine.metadata_ready(validator,connect)
    elapsed.append((time.perf_counter()-started)*1000)
    return value
   async def overlapping_health():
    await asyncio.sleep(.3);await asyncio.to_thread(health);return True
   started=time.perf_counter()
   result=await asyncio.wait_for(asyncio.gather(*(worker(i,v)for i,v in enumerate(validators)),overlapping_health()),engine.BUDGET_SECONDS)
   check('staggered round '+str(ordinal+1)+' all four actual validators and health complete under unchanged20s',result==[True]*5)
   check('staggered round '+str(ordinal+1)+' four separate worker connections released',opened-before[0]==closed-before[1]==4)
   rounds.append(dict(round=ordinal+1,total_ms=round((time.perf_counter()-started)*1000,3),worker_max_ms=round(max(elapsed),3),queries=statements-before[2],opened=opened-before[0],closed=closed-before[1]))
  check('all twelve independent worker snapshots use verified115 projection',projection_worker==12)
  check('worker projections are queued one at a time',projection_peak==1)
  check('projection retains at least1.5s headroom below4s server limit',max_projection<2500)
  check('all worker statements respect actual4s server timeout',max_statement<4000)
  return validators
 with tempfile.TemporaryDirectory(prefix='perf115worker-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:
   check('exact schema76 and existing posted journals valid',current.ready(c)and c.execute('SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal').fetchone()==(0,))
   before=startup76.facts(core,c,time.monotonic()+90)
  validators=asyncio.run(exercise())
  from unittest.mock import patch
  async def unknown_layout():
   count=projection_worker
   with patch.object(catalogue_projection111,'LAYOUT_MATCH','FALSE'):
    values=await asyncio.wait_for(asyncio.gather(*(engine.metadata_ready(v,connect)for v in validators)),engine.BUDGET_SECONDS)
   check('unknown layout keeps all four original validators and small-query fallback',values==[True]*4 and projection_worker==count and opened==closed)
  asyncio.run(unknown_layout())
  async def cancel_waiter():
   lock=catalogue_projection111._async_projection_lock();await lock.acquire();waiting=asyncio.Event()
   def held_lock():waiting.set();return lock
   try:
    with patch.object(catalogue_projection111,'_async_projection_lock',side_effect=held_lock):
     pending=asyncio.create_task(engine.metadata_ready(validators[0],connect))
     await asyncio.wait_for(waiting.wait(),10);pending.cancel()
     try:await pending
     except asyncio.CancelledError:pass
     check('canceled queued metadata closes its real identity connection',opened==closed)
   finally:
    if lock.locked():lock.release()
   value=await asyncio.wait_for(engine.metadata_ready(validators[0],connect),engine.BUDGET_SECONDS)
   check('metadata continues after canceled waiter without a held queue',value and not lock.locked()and opened==closed)
  asyncio.run(cancel_waiter())

  try:
   with setup.admin()as c:c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(current.MODULE,))
   async def reject():
    values=await asyncio.wait_for(asyncio.gather(*(engine.metadata_ready(v,connect)for v in validators)),engine.BUDGET_SECONDS)
    check('fresh asynchronous readers reject changed76 marker without posting',[False]*4==values)
   asyncio.run(reject())
  finally:
   with setup.admin()as c:c.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',(current.REGISTRY_SHA,current.MODULE))
  with setup.admin()as c:
   check('restored marker validates with all connections closed',current.ready(c)and opened==closed)
   startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
   check('posted journals canonical facts tenant and System authority unchanged',True)
   check('no leaked clients or idle transactions',c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,))
  emit('PERF115WORKER_RESULT',dict(status='VERIFIED_STAGGERED_WORKER_STATEMENT_BUDGET',candidate=os.environ['CANDIDATE_SHA'],checks=checks,rounds=rounds,
   max_worker_statement_ms=round(max_statement,3),max_projection_statement_ms=round(max_projection,3),projection_peak=projection_peak,opened=opened,closed=closed,projection_queries_worker=projection_worker,worker_queries=statements,
   schema='0076',resource_limits=dict(cpu=.5,ram_bytes=500000000),statement_timeout_ms=4000,round_budget_seconds=engine.BUDGET_SECONDS,
   beta_changed=False,posting_invoked=False,full_ci=False,
   reused=dict(http_native_run=49710184838,http_native_commit='8fd4e256b216eb9d04edf703c87d8c34cb329169',synchronous115_run=49710184838),
   limits=['Socket-only synthetic PG18.7 metadata proof; not public TLS or business posting','Journal HTTP/hash/field-drift proofs unchanged and reused; worker old1.61s claim superseded','Hosted verification must cover later polling rounds, not first scan alone']))
def name():
 r=os.environ['GITHUB_RUN_ID'];a=os.environ['GITHUB_RUN_ATTEMPT'];assert r.isdigit()and a.isdigit()
 return 'lajur-perf115worker-'+r+'-'+a
def cleanup():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 n=name();p=subprocess.run(['docker','inspect',n],capture_output=True,text=True)
 if p.returncode:return
 d=json.loads(p.stdout)[0]
 assert d['Config']['Labels'].get('lajur.qa.run')==os.environ['GITHUB_RUN_ID']and d['Config']['Labels'].get('lajur.qa.scope')=='perf115worker'
 run(['docker','rm','-f','-v',n]);assert not run(['docker','ps','-aq','--filter','name=^/'+n+'$']).strip()
 emit('PERF115WORKER_CLEANUP',dict(container_removed=True,fixture_volumes_removed=True))
def host():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/perf115-catalogue'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']
 head=os.environ['CANDIDATE_SHA'];assert re.fullmatch('[0-9a-f]{40}',head)and head==run(['git','rev-parse','HEAD']).strip()
 assert run(['git','merge-base',BASE,head]).strip()==BASE
 changed=set(run(['git','diff','--name-only',BASE,head]).splitlines())
 assert changed=={'rebuild/app/worker_metadata.py','rebuild/app/catalogue_projection111.py','rebuild/qa/perf115/worker.py','.github/workflows/perf115-catalogue.yml'}
 assert run(['git','hash-object','rebuild/app/worker_metadata.py']).strip()=='cf8ca44906f3ce071ef77d3133a6c436154de579'
 import ast
 old=ast.parse(run(['git','show',BASE+':rebuild/app/catalogue_projection111.py']))
 new=ast.parse((ROOT/'rebuild/app/catalogue_projection111.py').read_text())
 for target in('SHAPE','QUERY','LAYOUT_MATCH'):
  def val(tree):return next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id==target for x in n.targets))
  assert val(old)==val(new)
 for target in('_scope','spec','request','decoded','fill'):
  def fn(tree):return next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name==target)
  assert ast.dump(fn(old),include_attributes=False)==ast.dump(fn(new),include_attributes=False)
 out=Path(os.environ['PROFILE_OUT']);assert out.parent==Path(os.environ['RUNNER_TEMP'])and out.name=='lajur-perf115worker'and not out.exists()
 out.mkdir(mode=0o700);n=name();image=os.environ['PERF115WORKER_IMAGE']
 assert image=='lajur-perf115worker:'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 try:
  run(['docker','run','-d','--name',n,'--label','lajur.qa.run='+os.environ['GITHUB_RUN_ID'],'--label','lajur.qa.scope=perf115worker','--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',n,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  d=json.loads(run(['docker','inspect',n]))[0];assert d['HostConfig']['NetworkMode']=='none'and not d['HostConfig']['PortBindings']and d['HostConfig']['NanoCpus']==500000000 and d['HostConfig']['Memory']==500000000
  run(['docker','exec',n,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),n+':/qa108/src/'+part])
  raw=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+os.environ['GITHUB_RUN_ID'],'-e','CANDIDATE_SHA='+head,n,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf115/worker.py','--inside'],timeout=360)
  lines=[x for x in raw.splitlines()if x.startswith('PERF115WORKER_RESULT=')];assert len(lines)==1
  (out/'result.json').write_text(lines[0].split('=',1)[1]);print(lines[0],flush=True)
 finally:cleanup()
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--inside']:inside()
  elif sys.argv[1:]==['--cleanup']:cleanup()
  else:assert not sys.argv[1:];host()
 except BaseException as e:
  emit('PERF115WORKER_FAILURE',dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:180]));raise
