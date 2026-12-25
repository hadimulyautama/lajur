"""PROFILE214 current140 QA observer; no product or FIFO variant change."""
import asyncio,contextvars,hashlib,json,math,os,re,secrets,sys,threading,time
from contextlib import nullcontext
from contextlib import ExitStack
from urllib.parse import parse_qs,urlsplit
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path[:0]=['/app','/qa108/src/rebuild','/qa108/src/rebuild/qa/perf119']
# Fail before fixture bootstrap if the narrow native delta helper cannot parse.
def emit(kind,v):print('PERF119_'+kind+'='+json.dumps(v,sort_keys=True,default=str),flush=True)
def expected_records(url,total):
 if urlsplit(url).path in('/jurnal-umum','/jurnal-manual'):
  page=int(parse_qs(urlsplit(url).query).get('page',['1'])[0])
  return min(20,max(0,total-(page-1)*20))
 return 20

def journal_content_complete(url,expected,observed,content):
 path=urlsplit(url).path
 empty={'/jurnal-umum':'Belum ada jurnal terposting.','/jurnal-manual':'Belum ada jurnal.'}.get(path)
 return empty is not None and observed==expected and (expected>0 or empty in content)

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
  events=dict(line.split()for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
  stat=dict(line.split()for line in Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines())
  return dict(oom=int(events.get('oom',0)),oom_kill=int(events.get('oom_kill',0)),memory_max_events=int(events.get('max',0)),cpu_usec=int(stat['usage_usec']),memory=int(Path('/sys/fs/cgroup/memory.current').read_text()),throttled_usec=int(stat.get('throttled_usec',0)))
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
   meta['expected_journals']=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
   meta['expected_manual']=c.execute("SELECT(SELECT count(DISTINCT akar_id)FROM lajur.jurnal_manual)+(SELECT count(*)FROM lajur.draf d WHERE d.diarsipkan_pada IS NULL AND NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)))").fetchone()[0]
 emit('PROFILE214_REUSED',dict(runtime='cadd16f42f113be3881f2ac7022847c59b96c3c6',observer149='29+2',adapter214=6,reason='No product delta; current140 observer-off/on measurement only. Prior FIFO proof is historical and not rerun.'))

 flags=set(re.findall(r"['\"]"+"(LAJUR_[A-Z0-9_]+)"+"['\"]",'\n'.join(p.read_text()for p in Path('/app/app').glob('*.py'))))
 for k in flags:
  if k.endswith(('_ENABLED','_POSTING')):os.environ[k]='0'if any(x in k for x in('RUNNER','ISOLATED','CANDIDATE','FIXTURE'))else'1'
 from app import main
 os.environ['LAJUR_FRONTEND_DIST']='/opt/lajur-perf119-frontend'
 def connect(role):
  began=time.perf_counter()
  from request214 import CURRENT
  observer=CURRENT.get()
  with observer.span('connection.setup') if observer is not None else nullcontext():
   raw=ctx['connect'](role)
  raw.autocommit=False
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
 async def request(client,url,index,phase='measure'):
  role='lajur_pilot_a'if index%5 else'lajur_pilot_b';meta=seeds[role]
  trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.,connects=0,connect_ms=0.,slow_sql=[],faults=[],url=url,request_id=str(uuid4()),measurement_phase=phase)
  marker=native_pages.TRACE.set(trace);response=None;error=None;status=None
  try:
   response=await client.get(url,headers={'cookie':'lajur_session='+meta['token']+'; lajur_csrf='+meta['csrf'],'x-lajur-company':str(meta['company'])})
   status=response.status_code
  except Exception as exc:error=type(exc).__name__
  finally:native_pages.TRACE.reset(marker)
  body=response.text if response else''
  content=body.rsplit('<style>#loading-state,#page-scaffold{display:none}</style>',1)[-1]
  if url.startswith('/buku-besar'):
   count=len(re.findall(r'<tr data-ledger-journal="',content))
   complete=count==20 and 'data-first="1"'in content
   trace['expected_records']=20
  else:
   prefix='/jurnal-manual/(?:draf/)?'if url.startswith('/jurnal-manual')else'/jurnal/'
   count=len(set(re.findall(r'href="'+prefix+r'([0-9a-f-]{36})"',content)))
   trace['expected_records']=expected_records(url,meta['expected_manual']if url.startswith('/jurnal-manual')else meta['expected_journals'])
   complete=journal_content_complete(url,trace['expected_records'],count,content)
  trace['observed_records']=count;trace['expected_content']=complete
  elapsed=1000*(time.perf_counter()-trace.pop('start'))
  return dict(ms=round(elapsed,3),status=status,error=error,valid=complete and status==200 and'Data belum dapat ditampilkan.'not in(response.text if response else'') and bool(trace.get('data_ms')),bytes=len(response.content)if response else 0,**trace)
 def summary(rows,elapsed):
  def p(field,q):
   a=sorted(r[field]for r in rows);return round(a[max(0,math.ceil(q*len(a))-1)],3)
  return dict(n=len(rows),p50_ms=p('ms',.5),p95_ms=p('ms',.95),p99_ms=p('ms',.99),max_ms=p('ms',1),seconds=round(elapsed,3),requests_per_second=round(len(rows)/elapsed,3),errors=sum(not x['valid']for x in rows),over_1s=sum(x['ms']>1000 for x in rows),median_sql_ms=p('sql_ms',.5),median_connect_ms=p('connect_ms',.5),sql_calls=sorted(set(x['sql_calls']for x in rows)),connects=sorted(set(x['connects']for x in rows)),payload_max=max(x['bytes']for x in rows),statuses={str(s):sum(r['status']==s for r in rows)for s in set(r['status']for r in rows)})
 async def http_cases():
  from app import catalogue_epoch120 as epoch
  # Public-writer edge fixtures above add documents after the initial census.
  # Refresh the same exact canonical oracle; never loosen content validation.
  for role,meta in seeds.items():
   with connect(role)as census:
    meta['expected_journals']=census.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
    meta['expected_manual']=census.execute("SELECT(SELECT count(DISTINCT akar_id)FROM lajur.jurnal_manual)+(SELECT count(*)FROM lajur.draf d WHERE d.diarsipkan_pada IS NULL AND NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)))").fetchone()[0]
    census.rollback()
  phases=[]
  from request214 import ObservedApp
  observed_app=ObservedApp(main.app,native_pages.TRACE.get) if sys.argv[2]=='observed' else main.app
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=native_pages.Observe(observed_app)),base_url='https://fixture.invalid',follow_redirects=False)as client:
   deep=max(1,min(10000,len(seeded['lajur_pilot_a'])//20))
   urls=dict(manual_first='/jurnal-manual?per_page=20',journal_first='/jurnal-umum?per_page=20',journal_deep='/jurnal-umum?per_page=20&page='+str(deep),ledger='/buku-besar?awal='+str(ctx['start'])+'&akhir='+str(ctx['end'])+'&akun=1110&mode=expanded&per_page=20&baris_per_page=20')
   mixed=list(urls.values());case_of={v:k for k,v in urls.items()}
   try:
    for order,(concurrency,label)in [(int(sys.argv[4]),(int(sys.argv[3]),sys.argv[2]))]:
     epoch.clear();identity_pool118.close_idle()
     for who in(0,1):
      for url in mixed:
       row=await request(client,url,who,phase='warmup')
       emit('PROFILE214_WARMUP',dict(label=label,order=order,case=case_of[url],**row))
       assert row['valid'],'Warmup incomplete; keep candidate held'
     semaphore=asyncio.Semaphore(concurrency)
     async def item(i):
      async with semaphore:return await request(client,mixed[i%4],i)
     before=cgroup();began=time.monotonic()
     from request214 import phase_cpu
     with phase_cpu() as qa214_cpu:
      rows=await asyncio.gather(*(item(i)for i in range(20 if concurrency==5 else 28)))
     elapsed=time.monotonic()-began;after=cgroup()
     for row in rows:emit('PROFILE214_REQUEST',dict(label=label,order=order,case=case_of[row['url']],**row))
     record=dict(label=label,order=order,concurrency=concurrency,resources_before=before,resources_after=after,qa214_cpu=qa214_cpu,
         per_case={k:summary([r for r in rows if r['url']==url],elapsed)for k,url in urls.items()},**summary(rows,elapsed))
     phases.append(record);emit('PROFILE214_HTTP_PHASE',record)
   finally:pass
  emit('PROFILE214_ACCEPTANCE',dict(automatic_release=False,phases=phases,
      reason='Current140 observer diagnostic at5/25; report content/error, exclusive spans and explicit missing lease/PG CPU. No product improvement claimed.'))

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
 from app import catalogue_epoch120 as epoch
 real_stamp=epoch._stamp;real_lookup=epoch.lookup
 def stamp(cat,row):
  value=real_stamp(cat,row);trace=native_pages.TRACE.get()
  if trace is not None:
   counters=trace.setdefault('metadata',{})
   def mark(k):counters[k]=counters.get(k,0)+1
   mark('stamp_eligible'if value is not None else'stamp_ineligible')
   if value is None and type(row)is tuple and len(row)==26:
    for i,label in((6,'not_readonly'),(8,'assigned_xid'),(9,'recovery'),(10,'temporary_schema'),(20,'active_writer')):
     if row[i]is not True:mark(label)
    parts=row[4].split(':')if isinstance(row[4],str)else[]
    if len(parts)!=3 or parts[0]!=parts[1]or parts[2]:mark('nonempty_snapshot')
  return value
 def lookup(cat,keys):
  result=real_lookup(cat,keys);trace=native_pages.TRACE.get()
  if trace is not None:
   counters=trace.setdefault('metadata',{})
   k='hit'if result[1]is not None else'miss_eligible'if result[0]is not None else'miss_ineligible'
   counters[k]=counters.get(k,0)+1
  return result
 before_db=stats();thread=threading.Thread(target=monitor,daemon=True)
 with ExitStack()as stack:
  stack.enter_context(patch.object(epoch,'_stamp',new=stamp))
  stack.enter_context(patch.object(epoch,'lookup',new=lookup))
  stack.enter_context(patch.object(native_pages.Connection,'execute',new=execute))
  stack.enter_context(patch.object(web,'_stream_page',new=stream))
  stack.enter_context(patch.object(web,'_session',new=session))
  stack.enter_context(patch.object(web,'_principal',new=principal))
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
  stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-scale124'))
  stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(40))))
  if sys.argv[2]=='observed':
   from request214 import fetch_adapter
   stack.enter_context(fetch_adapter(native_pages,owned_root='/qa108/src',expected_sha256='ac6944948057b5b1fcf9f1b02eb991c8ebe75d41ae766aaf4403996a31aafc19'))
   from request214 import timed_callable
   from app import next110_startup as artifact, catalogue_projection111 as projection, health_catalogue as health
   # Public metadata helpers only. No web/auth/pool hooks or private frame reads.
   for owner,name,kind in ((artifact,'pinned','artifact.pinned'),
                           (health.HealthCatalogue,'__init__','metadata.descriptor_construction'),
                           (projection,'spec','metadata.projection_spec')):
    stack.enter_context(patch.object(owner,name,timed_callable(getattr(owner,name),kind)))

  thread.start()
  try:asyncio.run(http_cases())
  finally:stop.set();thread.join(3);identity_pool118.close_idle()
 after_db=stats()
 assert identity_pool118._ACTIVE==0 and not identity_pool118._IDLE and not getattr(identity_pool118,'_WAITERS',[]),'No identity reservation/ticket may survive completed requests'
 emit('PROFILE214_POOL_STATE',dict(active=identity_pool118._ACTIVE,idle=len(identity_pool118._IDLE),waiters=len(getattr(identity_pool118,'_WAITERS',[])),phase=int(sys.argv[4]),label=sys.argv[2]))
 with ctx['setup'].admin()as c:c.execute('DELETE FROM lajur.sesi WHERE id_hash=ANY(%s)',(owned_sessions,))
 emit('PROFILE214_PHASE_RESULT',dict(status='PROFILE214_DIAGNOSTIC_COMPLETE_REVIEW_METRICS_NOT_AUTOMATIC_RELEASE',seeded={k:len(v)for k,v in seeded.items()},seed_seconds=seed_seconds,checks=checks,pg_before=before_db,pg_after=after_db,peak_connections=max((x['connections']for x in resource_samples),default=0),peak_active=max((x['active']for x in resource_samples),default=0),peak_memory_bytes=max((x['memory']for x in resource_samples),default=0),peak_lock_waits=max((x['lock_waits']for x in resource_samples),default=0),peak_idle_transaction=max((x['idle_tx']for x in resource_samples),default=0),beta_changed=False,full_ci=False,limits=['Owned .5CPU/500MB combines application, PostgreSQL and test client unlike separate hosted services','Two existing human principals, concurrent virtual clients; not100 distinct people/tenants','Canonical legacy journal growth; commercial documents/assets/stock remain the original small fixture, not a mixed million-row workload','Cold means process/metadata first access, not OS cache eviction','Matched Only28 observed reads at25; prior96 full-content cases reused; not production capacity or identity-timeout fix','No interactive browser, network RTT, real TLS or Rust report proxy claimed','1million/10million and heavy full-module scales remain unmeasured']))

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

"""Current140 runtime only; observer on/off changes no product source."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=Path('/qa108/src')
RUNTIME='cadd16f42f113be3881f2ac7022847c59b96c3c6'
CURRENT_POOL='f65be09ea2dc5b47960f428cf2c242145c173851785aa993f0b87b88b57d384a'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def preflight():
 assert digest(ROOT/'rebuild/app/identity_pool118.py')==CURRENT_POOL
 assert digest(ROOT/'rebuild/qa/perf119/native_pages.py')=='ac6944948057b5b1fcf9f1b02eb991c8ebe75d41ae766aaf4403996a31aafc19'
 assert digest(ROOT/'rebuild/app/next110_registry.sql')=='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
 assert not(ROOT/'rebuild/tools/next110_registry76_installer.sql').exists()
 return dict(runtime=RUNTIME,scope='Exact140 product; QA-only observer on/off. No historical pool/SQL variant.',observer149_proofs='reuse29+2',adapter214_proofs='reuse6')
def load_variant(label):
 assert label in('plain','observed')
 assert 'app.web'not in sys.modules and 'app.identity_pool118'not in sys.modules
 # Normal import only. Never replace the identity module or change its limits.
 from app import identity_pool118 as pool
 assert digest(Path(pool.__file__))==CURRENT_POOL
 assert(pool._LIMIT,pool._WAIT_SECONDS,pool._MAX_AGE,pool._IDLE_SECONDS)==(2,3.,60.,15.)
 assert pool._ACTIVE==0 and not pool._IDLE
 print('PERF119_PROFILE214_VARIANT='+json.dumps(dict(label=label,runtime=RUNTIME,control_limits_unchanged=True,source_variant=False)),flush=True)

def read_driver():
 assert Path('/qa124/state.json').is_file()
 phases=[]
 for order,(concurrency,label)in enumerate([(25,'observed')]):
  p=subprocess.run([sys.executable,'-B',str(ROOT/'rebuild/qa/perf119/capacity124.py'),
      '--phase',label,str(concurrency),str(order)],capture_output=True,text=True,timeout=90)
  found=[]
  for line in p.stdout.splitlines():
   if line.startswith('PERF119_'):
    print(line,flush=True)
    if line.startswith('PERF119_PROFILE214_PHASE_RESULT='):
     found.append(json.loads(line.split('=',1)[1]))
  if p.returncode or len(found)!=1:raise RuntimeError('Owned profile214 phase failed '+str(order))
  phases.append(dict(order=order,label=label,concurrency=concurrency,result=found[0]))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='PROFILE214_DIAGNOSTIC_COMPLETE_REVIEW_METRICS_NOT_AUTOMATIC_RELEASE',
  phases=phases,runtime=RUNTIME,product_source_identical=True,
  workload='83110 canonical journals/two companies; same4routes, current140 observed25 only; earlier96 full-content proofs reused',
  resource_limits=dict(cpu=.5,memory_bytes=500000000,network='none'),
  limits=['Perphase process isolation is identical for bothvariants; do not compare absolute latency with previous137 singleprocess measurements',
          'ASGI full content only; not physical browser/public TLS/Rustnetwork or production capacity',
          'Shared fixture CPU includes app, PostgreSQL and client; parallel requests are not people',
          'FIFO alone is not asserted to fix independent Book SQL57014 or every overload error'],
  beta_changed=False,full_ci=False),sort_keys=True),flush=True)

if __name__=='__main__':
 try:
  assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
  sys.path[:0]=['/qa108/src/rebuild/qa/next108','/qa108/src/rebuild/qa/startup108','/qa108/src/rebuild/qa/perf119']
  emit('PROFILE214_BOOT',dict(stage='guarded_main',mode=sys.argv[1:]))
  for url,total,wanted in(('/jurnal-manual?per_page=20',1,1),('/jurnal-manual?per_page=20',0,0),('/jurnal-umum?per_page=20',20002,20),('/jurnal-umum?per_page=20&page=1001',20002,2),('/jurnal-umum?per_page=20&page=3155',20002,0),('/buku-besar?per_page=20&baris_per_page=20',20002,20)):
   assert expected_records(url,total)==wanted, 'Exact query keys must distinguish per_page from page'
  if sys.argv[1:]==['--seed']:
   import native_combined119
   emit('PROFILE214_PREFLIGHT',preflight())
   native_combined119.inside(seed)
  elif sys.argv[1:]==['--read']:
   read_driver()
  elif len(sys.argv)==5 and sys.argv[1]=='--phase':
   load_variant(sys.argv[2])
   inside_read()
  else:raise ValueError('Owned staged profile only')
 except BaseException as error:
  import traceback
  emit('SCALE_FAILURE',dict(type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None),message=str(error)[:250],frames=[dict(file=Path(f.filename).name,function=f.name,line=f.lineno)for f in traceback.extract_tb(error.__traceback__)[-7:]]));raise
