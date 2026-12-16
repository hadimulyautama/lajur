"""Incremental capacity profile; canonical public seed, real ASGI, owned PG18.7 only."""
import asyncio,contextvars,cProfile,hashlib,io,json,math,os,pstats,re,secrets,statistics,sys,threading,time
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path[:0]=['/app','/qa108/src/rebuild','/qa108/src/rebuild/qa/perf119']
def emit(kind,v):print('PERF119_'+kind+'='+json.dumps(v,sort_keys=True,default=str),flush=True)
def seed(ctx):
 import psycopg,httpx
 from psycopg.types.json import Jsonb
 from psycopg import sql
 import native_pages
 from app import db,web,identity_pool118,jurnal_umum
 started=time.monotonic();checks=[];seeded={};seeds={};resource_samples=[];stop=threading.Event()
 def check(name,value):assert value,name;checks.append(name)
 def cgroup():
  events=dict(line.split()for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
  stat=dict(line.split()for line in Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines())
  return dict(oom=int(events.get('oom',0)),oom_kill=int(events.get('oom_kill',0)),memory_max_events=int(events.get('max',0)),cpu_usec=int(stat['usage_usec']),memory=int(Path('/sys/fs/cgroup/memory.current').read_text()),throttled_usec=int(stat.get('throttled_usec',0)))
 def stats():
  with ctx['setup'].admin()as c:
   return dict(zip(('commits','rollbacks','blocks_read','blocks_hit','temp_files','temp_bytes','deadlocks','database_bytes'),c.execute("SELECT xact_commit,xact_rollback,blks_read,blks_hit,temp_files,temp_bytes,deadlocks,pg_database_size(current_database())FROM pg_stat_database WHERE datname=current_database()").fetchone()))
 # Actual existing public writer; no direct inserts into journal/stock/audit.
 seed_start=time.monotonic()
 def seed_tenant(entry):
  role,target=entry
  actor,company=ctx['read'](role,'SELECT *FROM lajur.konteks()')
  seeds[role]=dict(actor=actor,company=company);seeded[role]=[]
  with ctx['connect'](role)as c:
   c.execute('SET statement_timeout=60000')
   while len(seeded[role])<target:
    size=10 if not seeded[role]else 100 if len(seeded[role])<110 else 1000
    ids=[uuid4()for _ in range(min(size,target-len(seeded[role])))]
    began=time.monotonic()
    try:
     c.execute('BEGIN')
     c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)SELECT d,%s,%s,'Owned capacity ledger',%s FROM unnest(%s::uuid[])d",(company,actor,Jsonb([dict(akun='1110',debit=1,kredit=0),dict(akun='3100',debit=0,kredit=1)]),ids))
     rows=c.execute('SELECT lajur.posting_draf(d,1,%s,d)FROM unnest(%s::uuid[])d',(ctx['start'],ids)).fetchall()
     check('public seed count '+role+' '+str(len(seeded[role])),len(rows)==len(ids))
     c.execute('COMMIT');seeded[role].extend(ids)
    except psycopg.errors.QueryCanceled:
     c.execute('ROLLBACK');emit('SCALE_SEED_LIMIT',dict(role=role,reason='60s public writer batch timeout; rollback retained',committed=len(seeded[role])));break
    emit('SCALE_SEED_BATCH',dict(role=role,committed=len(seeded[role]),batch=len(ids),ms=round(1000*(time.monotonic()-began),3)))
  emit('SCALE_SEED_TENANT',dict(role=role,rows=len(seeded[role]),requested=target))
  # Keep time for a second company sentinel, even if the large seed budget ends.
  if not seeded[role]:
   ident=uuid4()
   with ctx['connect'](role)as c:
    c.execute('BEGIN');c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,'Owned second tenant capacity sentinel',%s)",(ident,company,actor,Jsonb([dict(akun='1110',debit=1,kredit=0),dict(akun='3100',debit=0,kredit=1)])))
    c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,ctx['start'],ident));c.execute('COMMIT')
   seeded[role].append(ident)
 from concurrent.futures import ThreadPoolExecutor
 with ThreadPoolExecutor(max_workers=2)as executor:list(executor.map(seed_tenant,(('lajur_pilot_a',63110),('lajur_pilot_b',20000))))
 assert {k:len(v)for k,v in seeded.items()}=={'lajur_pilot_a':63110,'lajur_pilot_b':20000},'Exact83110 fixture not established'
 seed_seconds=round(time.monotonic()-seed_start,3)
 with ctx['setup'].admin()as c:
  for table in('draf','jurnal','baris_jurnal','audit_posting'):c.execute(sql.SQL('ANALYZE lajur.{}').format(sql.Identifier(table)))

 state=dict(seeded={k:list(map(str,v))for k,v in seeded.items()},seeds={k:{f:str(vv)for f,vv in v.items()}for k,v in seeds.items()},seed_seconds=seed_seconds,company=str(ctx['company']),other=str(ctx['other']),start=str(ctx['start']),end=str(ctx['end']))
 path=Path('/qa124/state.json');path.write_text(json.dumps(state));path.chmod(0o600)
 emit('SCALE_SEED_READY',dict(counts={k:len(v)for k,v in seeded.items()},seconds=seed_seconds,read_phase_not_started=True,seed_only_cpu_limit=2))

def read_phase(ctx,seeded,seeds,seed_seconds):
 import psycopg,httpx
 from psycopg.types.json import Jsonb
 from psycopg import sql
 import native_pages
 from app import db,web,identity_pool118,jurnal_umum
 started=time.monotonic();checks=[];resource_samples=[];stop=threading.Event()
 def check(name,value):assert value,name;checks.append(name)
 def cgroup():
  stat=dict(line.split()for line in Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines())
  return dict(cpu_usec=int(stat['usage_usec']),memory=int(Path('/sys/fs/cgroup/memory.current').read_text()),throttled_usec=int(stat.get('throttled_usec',0)))
 def stats():
  with ctx['setup'].admin()as c:
   return dict(zip(('commits','rollbacks','blocks_read','blocks_hit','temp_files','temp_bytes','deadlocks','database_bytes'),c.execute("SELECT xact_commit,xact_rollback,blks_read,blks_hit,temp_files,temp_bytes,deadlocks,pg_database_size(current_database())FROM pg_stat_database WHERE datname=current_database()").fetchone()))
 owned_sessions=[]
 for role,meta in seeds.items():
  token,csrf=secrets.token_urlsafe(40),secrets.token_urlsafe(40)
  meta.update(token=token,csrf=csrf);owned_sessions.append(hashlib.sha256(token.encode()).hexdigest())
  with ctx['setup'].admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(owned_sessions[-1],meta['actor'],meta['company'],hashlib.sha256(csrf.encode()).hexdigest()))
  with ctx['connect'](role)as c:
   count,debit,credit=c.execute("SELECT count(DISTINCT j.id),sum(b.debit),sum(b.kredit)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE j.id=ANY(%s::uuid[])",(seeded[role],)).fetchone()
   check('canonical seed balanced '+role,(count,int(debit),int(credit))==(len(seeded[role]),len(seeded[role]),len(seeded[role])))
   other='lajur_pilot_b'if role.endswith('_a')else'lajur_pilot_a'
   if seeded.get(other):check('RLS seed isolation '+role,c.execute('SELECT count(*)FROM lajur.jurnal WHERE id=ANY(%s::uuid[])',(seeded[other],)).fetchone()[0]==0)
 # Read-only authorized-role query plans on the real RLS relation.
 from app.list_paging import sql as limit_sql
 plans={}
 with ctx['connect']('lajur_pilot_a')as c:
  c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');c.execute('SET LOCAL statement_timeout=15000')
  for label,query,args in [('journal_first',limit_sql(jurnal_umum.GENERAL_SQL),(0,)),('journal_deep',limit_sql(jurnal_umum.GENERAL_SQL),(max(0,len(seeded['lajur_pilot_a'])-100),)),('manual_first',limit_sql(jurnal_umum.LIST_SQL),(0,))]:
   plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON,TIMING OFF)'+query,args).fetchone()[0]
   plans[label]=plan
  c.execute('ROLLBACK')
 emit('SCALE_PLANS',dict(plans=plans,scope='actual tenant RLS; unchanged SQL; no added indexes'))
 query=Path('/qa108/src/backend/src/persistence/dao/canonical_reports.sql').read_text().replace('$1','%(payload)s')
 for kind in('balance','cash'):
  began=time.monotonic();result=None;error=None
  try:
   with ctx['connect']('lajur_pilot_a')as c:
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');c.execute('SET LOCAL statement_timeout=15000')
    result=c.execute(query,dict(payload=Jsonb(dict(company_id=str(ctx['company']),kind=kind,**{'from':str(ctx['start']),'to':str(ctx['end'])},page=1,per_page=20,q='')))).fetchone()[0];c.execute('ROLLBACK')
  except psycopg.errors.QueryCanceled:error='statement timeout15s'
  emit('SCALE_REPORT_SQL',dict(kind=kind,ms=round(1000*(time.monotonic()-began),3),valid=result is not None,error=error,scope='exact Rust DAO SQL as tenant on native PG; not HTTP/Rust ingress latency'))

 flags=set(re.findall(r"['\"]"+"(LAJUR_[A-Z0-9_]+)"+"['\"]",'\n'.join(p.read_text()for p in Path('/app/app').glob('*.py'))))
 for k in flags:
  if k.endswith(('_ENABLED','_POSTING')):os.environ[k]='0'if any(x in k for x in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 from app import main
 os.environ['LAJUR_FRONTEND_DIST']='/opt/lajur-perf119-frontend'
 def connect(role):
  began=time.perf_counter();raw=ctx['connect'](role);raw.autocommit=False
  # Bound each actual request's SQL, without changing product code.
  raw.execute("SET statement_timeout=15000");raw.commit()
  trace=native_pages.TRACE.get()
  if trace is not None:trace['connects']+=1;trace['connect_ms']+=1000*(time.perf_counter()-began)
  return native_pages.Connection(raw)
 def monitor():
  with ctx['setup'].admin()as c:
   while not stop.wait(.2):
    n,active,waiting,idle=c.execute("SELECT count(*),count(*)FILTER(WHERE state='active'),count(*)FILTER(WHERE wait_event_type='Lock'),count(*)FILTER(WHERE state LIKE'idle in transaction%')FROM pg_stat_activity WHERE datname=current_database()AND pid<>pg_backend_pid()").fetchone()
    resource_samples.append(dict(connections=n,active=active,lock_waits=waiting,idle_tx=idle,**cgroup()))
 async def request(client,url,index):
  role='lajur_pilot_a'if index%5 else'lajur_pilot_b';meta=seeds[role]
  trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.,connects=0,connect_ms=0.,slow_sql=[],faults=[],url=url,request_id=str(uuid4()))
  marker=native_pages.TRACE.set(trace);response=None;error=None;status=None
  try:
   response=await client.get(url,headers={'cookie':'lajur_session='+meta['token']+'; lajur_csrf='+meta['csrf'],'x-lajur-company':str(meta['company'])})
   status=response.status_code
  except Exception as exc:error=type(exc).__name__
  finally:native_pages.TRACE.reset(marker)
  elapsed=1000*(time.perf_counter()-trace.pop('start'))
  return dict(ms=round(elapsed,3),status=status,error=error,valid=status==200 and'Data belum dapat ditampilkan.'not in(response.text if response else'') and bool(trace.get('data_ms')),bytes=len(response.content)if response else 0,**trace)
 def summary(rows,elapsed):
  def p(field,q):
   a=sorted(r[field]for r in rows);return round(a[max(0,math.ceil(q*len(a))-1)],3)
  return dict(n=len(rows),p50_ms=p('ms',.5),p95_ms=p('ms',.95),p99_ms=p('ms',.99),max_ms=p('ms',1),seconds=round(elapsed,3),requests_per_second=round(len(rows)/elapsed,3),errors=sum(not x['valid']for x in rows),over_1s=sum(x['ms']>1000 for x in rows),median_sql_ms=p('sql_ms',.5),median_connect_ms=p('connect_ms',.5),sql_calls=sorted(set(x['sql_calls']for x in rows)),connects=sorted(set(x['connects']for x in rows)),payload_max=max(x['bytes']for x in rows),statuses={str(s):sum(r['status']==s for r in rows)for s in set(r['status']for r in rows)})
 async def http_cases():
  # No lifespan startup; no background worker, external endpoint or Rust proxy.
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=native_pages.Observe(main.app)),base_url='https://fixture.invalid',follow_redirects=False)as client:
   deep=max(1,min(10000,len(seeded['lajur_pilot_a'])//20))
   urls=dict(manual_first='/jurnal-manual?per_page=20',journal_first='/jurnal-umum?per_page=20',journal_deep='/jurnal-umum?per_page=20&page='+str(deep),ledger='/buku-besar?awal='+str(ctx['start'])+'&akhir='+str(ctx['end'])+'&akun=1110&mode=expanded&per_page=20&baris_per_page=20')
   for label,url in urls.items():
    first=await request(client,url,1);emit('SCALE_COLD',dict(case=label,**first))
    rows=[await request(client,url,1)for _ in range(5)];emit('SCALE_WARM',dict(case=label,**summary(rows,sum(r['ms']for r in rows)/1000)))
   profiler=cProfile.Profile();profiler.enable()
   profiled=await request(client,urls['journal_first'],1)
   profiler.disable();out=io.StringIO();pstats.Stats(profiler,stream=out).strip_dirs().sort_stats('cumtime').print_stats(18)
   emit('SCALE_PROFILE',dict(case='one warm journal request; async caller profile excludes worker-thread CPU attribution',ms=profiled['ms'],profile=out.getvalue()))
   profile=cProfile.Profile()
   def loader():
    from app import jurnal_umum_gate as gate
    meta=seeds['lajur_pilot_a']
    with web._principal((meta['actor'],meta['company'],hashlib.sha256(meta['csrf'].encode()).hexdigest()),read_snapshot=True)as c:
     assert gate.ready(c);return jurnal_umum.general_listing(c,1)
   profile.runcall(loader);out=io.StringIO();pstats.Stats(profile,stream=out).strip_dirs().sort_stats('cumtime').print_stats(60)
   emit('SCALE_LOADER_PROFILE',dict(scope='same authorized gate and business loader on caller thread, HTML rendering excluded',profile=out.getvalue()))
   mixed=[urls['journal_first'],urls['manual_first'],urls['journal_deep'],urls['ledger']]
   for concurrency in(5,5,5):
    if time.monotonic()-started>235:
     emit('SCALE_STOP',dict(reason='235s owned callback budget',not_run_from_concurrency=concurrency));break
    semaphore=asyncio.Semaphore(concurrency)
    async def item(i):
     async with semaphore:return await request(client,mixed[i%len(mixed)],i)
    before=cgroup();began=time.monotonic()
    rows=await asyncio.gather(*(item(i)for i in range(max(20,concurrency))))
    after=cgroup();result=summary(rows,time.monotonic()-began)
    for row in rows:emit('REPRO125_REQUEST',row)
    emit('SCALE_CONCURRENCY',dict(concurrency=concurrency,closed_loop_no_think_time=True,roles=2,sql_source='real application GETs and RLS; local socket; no network RTT',resources_before=before,resources_after=after,**result))
    if result['p95_ms']>30000:
     emit('SCALE_STOP',dict(reason='error or p95 over10s capacity threshold',after_concurrency=concurrency));break
 def fault(exc,phase):
  trace=native_pages.TRACE.get()
  if trace is not None:
   import traceback
   trace['faults'].append(dict(phase=phase,type=type(exc).__name__,sqlstate=getattr(exc,'sqlstate',None),http_status=getattr(exc,'status_code',None),frames=[dict(file=Path(x.filename).name,function=x.name,line=x.lineno)for x in traceback.extract_tb(exc.__traceback__)[-7:]]))
 original_execute=native_pages.Connection.execute
 def execute(connection,query,params=None,**kwargs):
  trace=native_pages.TRACE.get()
  if trace is not None and isinstance(query,str)and"statement_timeout"in query.lower():
   trace.setdefault('timeouts',[]).append(query if len(query)<150 else hashlib.sha256(query.encode()).hexdigest())
  try:return original_execute(connection,query,params,**kwargs)
  except Exception as exc:
   fault(exc,'sql:'+hashlib.sha256(str(query).encode()).hexdigest());raise
 original_session=web._session
 original_principal=web._principal
 def session(*args,**kwargs):
  try:return original_session(*args,**kwargs)
  except Exception as exc:fault(exc,'fresh-session');raise
 def principal(*args,**kwargs):
  try:return original_principal(*args,**kwargs)
  except Exception as exc:fault(exc,'fresh-principal');raise
 original_stream=web._stream_page
 def stream(title,session,request,loader,*args,**kwargs):
  def observed_loader():
   try:return loader()
   except Exception as exc:fault(exc,'loader');raise
  return original_stream(title,session,request,observed_loader,*args,**kwargs)
 before_db=stats();thread=threading.Thread(target=monitor,daemon=True)
 with ExitStack()as stack:
  stack.enter_context(patch.object(native_pages.Connection,'execute',new=execute))
  stack.enter_context(patch.object(web,'_stream_page',new=stream))
  stack.enter_context(patch.object(web,'_session',new=session))
  stack.enter_context(patch.object(web,'_principal',new=principal))
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-scale124'))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(40))))
  thread.start()
  try:asyncio.run(http_cases())
  finally:stop.set();thread.join(3);identity_pool118.close_idle()
 after_db=stats()
 with ctx['setup'].admin()as c:c.execute('DELETE FROM lajur.sesi WHERE id_hash=ANY(%s)',(owned_sessions,))
 emit('FOCUSED_RESULT',dict(status='VERIFIED_REPRO125_OBSERVATIONS_NOT_LOAD_ACCEPTANCE',seeded={k:len(v)for k,v in seeded.items()},seed_seconds=seed_seconds,checks=checks,pg_before=before_db,pg_after=after_db,peak_connections=max((x['connections']for x in resource_samples),default=0),peak_active=max((x['active']for x in resource_samples),default=0),peak_memory_bytes=max((x['memory']for x in resource_samples),default=0),peak_lock_waits=max((x['lock_waits']for x in resource_samples),default=0),peak_idle_transaction=max((x['idle_tx']for x in resource_samples),default=0),beta_changed=False,full_ci=False,limits=['Owned .5CPU/500MB combines application, PostgreSQL and test client unlike separate hosted services','Two existing human principals, concurrent virtual clients; not100 distinct people/tenants','Canonical legacy journal growth; commercial documents/assets/stock remain the original small fixture, not a mixed million-row workload','Cold means process/metadata first access, not OS cache eviction','Warm5 and burst20-100 observations are exploratory, not stable p99/SLA proof','No interactive browser, network RTT, real TLS or Rust report proxy claimed','1million/10million and heavy full-module scales remain unmeasured']))

def inside_read():
 from datetime import date
 import native_startup75 as setup
 from psycopg import sql
 state=json.loads(Path('/qa124/state.json').read_text())
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 ctx=dict(setup=setup,connect=connect,company=__import__('uuid').UUID(state['company']),other=__import__('uuid').UUID(state['other']),start=date.fromisoformat(state['start']),end=date.fromisoformat(state['end']))
 seeded={k:[__import__('uuid').UUID(v)for v in values]for k,values in state['seeded'].items()}
 seeds={k:{f:__import__('uuid').UUID(v)for f,v in values.items()}for k,values in state['seeds'].items()}
 read_phase(ctx,seeded,seeds,state['seed_seconds'])
if __name__=='__main__':
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 sys.path[:0]=['/qa108/src/rebuild/qa/next108','/qa108/src/rebuild/qa/startup108']
 try:
  if sys.argv[1:]==['--seed']:
   import native_combined119;native_combined119.inside(seed)
  elif sys.argv[1:]==['--read']:inside_read()
  else:raise ValueError('Owned staged profile only')
 except BaseException as error:
  import traceback
  emit('SCALE_FAILURE',dict(type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None),message=str(error)[:250],frames=[dict(file=Path(f.filename).name,function=f.name,line=f.lineno)for f in traceback.extract_tb(error.__traceback__)[-7:]]));raise
