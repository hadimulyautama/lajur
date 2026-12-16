"""Incremental capacity profile; canonical public seed, real ASGI, owned PG18.7 only."""
import asyncio,contextvars,cProfile,hashlib,io,json,math,os,pstats,re,secrets,statistics,sys,threading,time
from contextlib import ExitStack
from urllib.parse import parse_qs,urlsplit
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path[:0]=['/app','/qa108/src/rebuild','/qa108/src/rebuild/qa/perf119']
# Fail before fixture bootstrap if the narrow native delta helper cannot parse.
__import__('ast').parse(Path(__file__).with_name('summary132.py').read_text())
def emit(kind,v):print('PERF119_'+kind+'='+json.dumps(v,sort_keys=True,default=str),flush=True)
def expected_records(url,total):
 if urlsplit(url).path in('/jurnal-umum','/jurnal-manual'):
  page=int(parse_qs(urlsplit(url).query).get('page',['1'])[0])
  return min(20,max(0,total-(page-1)*20))
 return 20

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
 emit('PERF126_REUSED',dict(large_parity_run=49824779095,independent_oracle_run=49823565512,unchanged_query_plans_run=49815287873,reason='Reuse exact DETAIL/pager proofs; new SUMMARY132 math/plan and ABBA25 only; no scalar/admission'))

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
   complete=count==trace['expected_records']and(trace['expected_records']>0 or'Belum ada jurnal.'in content)
  trace['observed_records']=count;trace['expected_content']=complete
  elapsed=1000*(time.perf_counter()-trace.pop('start'))
  return dict(ms=round(elapsed,3),status=status,error=error,valid=complete and status==200 and'Data belum dapat ditampilkan.'not in(response.text if response else'') and bool(trace.get('data_ms')),bytes=len(response.content)if response else 0,**trace)
 def summary(rows,elapsed):
  def p(field,q):
   a=sorted(r[field]for r in rows);return round(a[max(0,math.ceil(q*len(a))-1)],3)
  return dict(n=len(rows),p50_ms=p('ms',.5),p95_ms=p('ms',.95),p99_ms=p('ms',.99),max_ms=p('ms',1),seconds=round(elapsed,3),requests_per_second=round(len(rows)/elapsed,3),errors=sum(not x['valid']for x in rows),over_1s=sum(x['ms']>1000 for x in rows),median_sql_ms=p('sql_ms',.5),median_connect_ms=p('connect_ms',.5),sql_calls=sorted(set(x['sql_calls']for x in rows)),connects=sorted(set(x['connects']for x in rows)),payload_max=max(x['bytes']for x in rows),statuses={str(s):sum(r['status']==s for r in rows)for s in set(r['status']for r in rows)})
 async def http_cases():
  from app import buku_besar as ledger,catalogue_epoch120 as epoch,buku_besar_web as book_web
  import ledger125,importlib.util,summary132
  # Both variants keep exact live#125 metadata; only Book SUMMARY_SQL differs.
  previous_path=Path('/qa108/src/rebuild/qa/perf119/previous_buku_besar126.py')
  spec=importlib.util.spec_from_file_location('app._perf126_previous',previous_path)
  previous=importlib.util.module_from_spec(spec);sys.modules[spec.name]=previous;spec.loader.exec_module(previous)
  assert hashlib.sha256(previous.DETAIL_SQL.encode()).hexdigest()=='5c03e2be0fde0232d6237452a99d37448a6bd2db8edac7a7277ff35b78db69c8'
  candidate=ledger.DETAIL_SQL
  assert candidate!=ledger125.BASELINE_SQL
  assert hashlib.sha256(candidate.encode()).hexdigest()=='5c03e2be0fde0232d6237452a99d37448a6bd2db8edac7a7277ff35b78db69c8'
  assert previous.DETAIL_SQL==candidate,'Book query must be unchanged against live#124'
  summary132.verify(ctx,previous,ledger,large=True)
  proofs=[] # Reuse exact14 large parity checks from49824779095.
  emit('LEDGER125_SQL_PARITY',dict(status='REUSED_EXACT_LARGE_DATASET_PARITY',reused_large_parity_run=49824779095,cases=proofs,reused_independent_oracle_run=49823565512,default_candidate_sha256=hashlib.sha256(candidate.encode()).hexdigest(),original_sha256=hashlib.sha256(ledger125.BASELINE_SQL.encode()).hexdigest()))
  emit('LEDGER126_PLAN_REUSED',dict(run=49827654376,sql_sha256=hashlib.sha256(candidate.encode()).hexdigest(),actual_prefix_history_reads=0,previous_ms=243.086,candidate_ms=99.945,scope='Reuse exact83110 query-plan proof; not HTTP latency'))

  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=native_pages.Observe(main.app)),base_url='https://fixture.invalid',follow_redirects=False)as client:
   deep=max(1,min(10000,len(seeded['lajur_pilot_a'])//20))
   urls=dict(manual_first='/jurnal-manual?per_page=20',journal_first='/jurnal-umum?per_page=20',journal_deep='/jurnal-umum?per_page=20&page='+str(deep),ledger='/buku-besar?awal='+str(ctx['start'])+'&akhir='+str(ctx['end'])+'&akun=1110&mode=expanded&per_page=20&baris_per_page=20')
   mixed=list(urls.values());case_of={v:k for k,v in urls.items()};phase_records=[];all_rows=[];cold_done=set()
   for order,label in enumerate(('baseline','candidate','candidate','baseline')):
    book_web.domain=previous if label=='baseline'else ledger
    epoch.clear();identity_pool118.close_idle()
    # Matched cold burst per variant, then matched role/account warmup.
    if label not in cold_done:
     cold_start=time.monotonic()
     cold_rows=await asyncio.gather(*(request(client,mixed[i%4],i)for i in range(10)))
     emit('LEDGER125_COLD_BURST',dict(label=label,rows=cold_rows,**summary(cold_rows,time.monotonic()-cold_start)))
     if label=='candidate':assert all(r['valid']for r in cold_rows),'Candidate cold burst still held'
     control_start=time.monotonic();control=[]
     for i in range(20):control.append(await request(client,mixed[i%4],i))
     for row in control:emit('LEDGER126_ONE_REQUEST',dict(label=label,case=case_of[row['url']],**row))
     emit('LEDGER126_ONE',dict(label=label,**summary(control,time.monotonic()-control_start)))
     assert all(r['valid']for r in control),'Sequential control held'
     cold_done.add(label)
    for who in(1,0):
     warm=await request(client,urls['ledger'],who)
     emit('LEDGER125_WARMUP',dict(label=label,order=order,**warm))
     assert warm['valid'],'Warmup cannot treat incomplete content as success'
    semaphore=asyncio.Semaphore(25)
    async def item(i):
     async with semaphore:return await request(client,mixed[i%4],i)
    before_pg=stats();before=cgroup();began=time.monotonic()
    rows=await asyncio.gather(*(item(i)for i in range(25)))
    elapsed=time.monotonic()-began;after=cgroup();after_pg=stats()
    per_case={}
    for name,url in urls.items():
     chosen=[r for r in rows if r['url']==url]
     per_case[name]=summary(chosen,elapsed)
    for row in rows:emit('LEDGER125_REQUEST',dict(label=label,order=order,case=case_of[row['url']],**row))
    record=dict(label=label,order=order,concurrency=25,resources_before=before,resources_after=after,pg_before=before_pg,pg_after=after_pg,per_case=per_case,**summary(rows,elapsed))
    emit('LEDGER125_BURST',record);phase_records.append(record);all_rows.extend(dict(r,label=label)for r in rows)
   book_web.domain=ledger
   # Verify the actual full-page and progressive-panel entry points and pager.
   meta=seeds['lajur_pilot_a'];headers={'cookie':'lajur_session='+meta['token']+'; lajur_csrf='+meta['csrf'],'x-lajur-company':str(meta['company'])}
   from html.parser import HTMLParser
   class Pager(HTMLParser):
    def __init__(self,body):super().__init__();self.next=None;self.feed(body)
    def handle_starttag(self,tag,attrs):
     a=dict(attrs)
     if tag=='a'and'data-ledger-page'in a and a.get('data-page')=='2':self.next=a.get('href')
   async def pager_read(url):
    trace=dict(start=time.perf_counter(),sql_calls=0,sql_ms=0.,connects=0,connect_ms=0.,slow_sql=[],faults=[])
    token=native_pages.TRACE.set(trace)
    original_detail=book_web.view.detail
    def detail(value,*args,**kwargs):
     trace['ledger_numeric']=dict(carry=value.carry,last=value.account.opening+value.rows[-1].delta)
     return original_detail(value,*args,**kwargs)
    try:
     with patch.object(book_web.view,'detail',new=detail):response=await client.get(url,headers=headers)
     trace['elapsed_ms']=round(1000*(time.perf_counter()-trace.pop('start')),3)
     return response,trace
    finally:native_pages.TRACE.reset(token)
   first,first_trace=await pager_read(urls['ledger'])
   assert first.status_code==200 and'Data belum dapat ditampilkan.'not in first.text and'data-ledger-detail'in first.text
   page2=Pager(first.text).next;assert page2
   second,second_trace=await pager_read(page2)
   assert first_trace['ledger_numeric']['last']==second_trace['ledger_numeric']['carry'],'Pager carry must equal previous page running balance'
   emit('LEDGER127_PAGER',dict(first=first_trace,next=second_trace,carry_equal=True,scope='actual ASGI pager content-ready, not browser rendering'))
   assert second.status_code==200 and'Data belum dapat ditampilkan.'not in second.text and'data-first="21"'in second.text and'Saldo dibawa dari halaman sebelumnya'in second.text
   panel='/buku-besar/rincian?awal='+str(ctx['start'])+'&akhir='+str(ctx['end'])+'&akun=1110&filter_akun=1110&mode=expanded&per_page=20&baris_per_page=20&company='+str(meta['company'])
   response=await client.get(panel,headers=headers)
   assert response.status_code==200 and'data-ledger-detail'in response.text and'data-first="1"'in response.text
   emit('LEDGER125_HTTP_FLOW',dict(full_page=True,followed_real_pager=True,second_page_carry=True,progressive_panel=True,synthetic=True,hosted_browser=False))
   combined={}
   for label in('baseline','candidate'):
    chosen=[r for r in all_rows if r['label']==label];seconds=sum(r['seconds']for r in phase_records if r['label']==label)
    combined[label]=summary(chosen,seconds)
   emit('LEDGER125_MATCHED',dict(order='ABBA',samples_per_variant=50,summaries=combined))
   assert combined['candidate']['errors']==0,'Candidate still has held content'
   assert combined['candidate']['p95_ms']<combined['baseline']['p95_ms'],'No burst p95 improvement observed'
   for concurrency in(50,100):
    if time.monotonic()-started>185:
     emit('LEDGER125_RAMP_STOP',dict(reason='bounded300s reader budget, keep time for cleanup',not_tested_from=concurrency));break
    semaphore=asyncio.Semaphore(concurrency)
    async def ramp(i):
     async with semaphore:return await request(client,mixed[i%4],i)
    began=time.monotonic();before=cgroup()
    rows=await asyncio.gather(*(ramp(i)for i in range(max(20,concurrency))))
    result=summary(rows,time.monotonic()-began)
    for row in rows:emit('LEDGER126_RAMP_REQUEST',dict(concurrency=concurrency,case=case_of[row['url']],**row))
    emit('LEDGER125_RAMP',dict(concurrency=concurrency,virtual_clients=True,principals=2,resources_before=before,resources_after=cgroup(),**result))
    if result['errors']or result['p95_ms']>15000:
     emit('LEDGER125_RAMP_STOP',dict(reason='content error or p95 over15s; not production capacity',tested=concurrency));break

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
  thread.start()
  try:asyncio.run(http_cases())
  finally:stop.set();thread.join(3);identity_pool118.close_idle()
 after_db=stats()
 with ctx['setup'].admin()as c:c.execute('DELETE FROM lajur.sesi WHERE id_hash=ANY(%s)',(owned_sessions,))
 emit('FOCUSED_RESULT',dict(status='VERIFIED132_MATCHED_SUMMARY_25_READ_DELTA_NOT_FULL_CAPACITY_ACCEPTANCE',seeded={k:len(v)for k,v in seeded.items()},seed_seconds=seed_seconds,checks=checks,pg_before=before_db,pg_after=after_db,peak_connections=max((x['connections']for x in resource_samples),default=0),peak_active=max((x['active']for x in resource_samples),default=0),peak_memory_bytes=max((x['memory']for x in resource_samples),default=0),peak_lock_waits=max((x['lock_waits']for x in resource_samples),default=0),peak_idle_transaction=max((x['idle_tx']for x in resource_samples),default=0),beta_changed=False,full_ci=False,limits=['Owned .5CPU/500MB combines application, PostgreSQL and test client unlike separate hosted services','Two existing human principals, concurrent virtual clients; not100 distinct people/tenants','Canonical legacy journal growth; commercial documents/assets/stock remain the original small fixture, not a mixed million-row workload','Cold means process/metadata first access, not OS cache eviction','Warm5 and burst20-100 observations are exploratory, not stable p99/SLA proof','No interactive browser, network RTT, real TLS or Rust report proxy claimed','1million/10million and heavy full-module scales remain unmeasured']))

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
  for url,total,wanted in(('/jurnal-manual?per_page=20',1,1),('/jurnal-manual?per_page=20',0,0),('/jurnal-umum?per_page=20',20002,20),('/jurnal-umum?per_page=20&page=1001',20002,2),('/jurnal-umum?per_page=20&page=3155',20002,0),('/buku-besar?per_page=20&baris_per_page=20',20002,20)):
   assert expected_records(url,total)==wanted, 'Exact query keys must distinguish per_page from page'
  if sys.argv[1:]==['--seed']:
   import native_combined119
   def preflight_then_seed(ctx):
    import importlib.util,summary132
    from app import buku_besar as candidate
    path=Path('/qa108/src/rebuild/qa/perf119/previous_buku_besar126.py')
    spec=importlib.util.spec_from_file_location('app._summary132_previous',path)
    previous=importlib.util.module_from_spec(spec);sys.modules[spec.name]=previous;spec.loader.exec_module(previous)
    summary132.verify(ctx,previous,candidate,large=False)
    seed(ctx)
   native_combined119.inside(preflight_then_seed)
  elif sys.argv[1:]==['--read']:inside_read()
  else:raise ValueError('Owned staged profile only')
 except BaseException as error:
  import traceback
  emit('SCALE_FAILURE',dict(type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None),message=str(error)[:250],frames=[dict(file=Path(f.filename).name,function=f.name,line=f.lineno)for f in traceback.extract_tb(error.__traceback__)[-7:]]));raise
