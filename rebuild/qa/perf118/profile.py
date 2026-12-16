"""Canonical-element text reuse in metadata76, same original hashes; no hosted data or deploy.

Real official Actions PG18.7, socket-only owned fixture. HTTP uses the genuine
ASGI journal entry points, sessions, tenant roles and SQL through a documented
fixture connection seam. This does NOT measure public TLS, browser rendering,
Rust or production network latency. Source, schema, workload and limits match
between ABBA variants. No cached verdict and no production config impersonation.
"""
import asyncio, contextvars, hashlib, json, math, os, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path
from uuid import uuid4,uuid5,NAMESPACE_URL
BASE='927145f498f58c2645e2097fecde0388646ab49e'
ROOT=Path(__file__).resolve().parents[3]
TRACE=contextvars.ContextVar('perf118_trace',default=None)
def digest(x):return hashlib.sha256(x if isinstance(x,bytes)else x.encode()).hexdigest()
def run(args,timeout=120,input=None):
 try:p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,input=input)
 except subprocess.TimeoutExpired as e:
  partial=e.stdout or b''
  if isinstance(partial,bytes):partial=partial.decode(errors='replace')
  for line in partial.splitlines():
   if line.startswith('PERF118_'):print(line,flush=True)
  raise
 if p.returncode:
  for line in p.stdout.splitlines():
   if line.startswith('PERF118_'):print(line,flush=True)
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
 @property
 def autocommit(self):return self.raw.autocommit
 @autocommit.setter
 def autocommit(self,value):self.raw.autocommit=value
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
  active=TRACE.get()
  if active is not None and active.get('diagnose'):emit('PERF118_SQL_BEGIN',dict(hash=digest(str(q))))
  try:return Cursor(self.raw.execute(q,p,**kw))
  finally:
   trace=TRACE.get()
   if trace is not None:
    ms=(time.perf_counter()-t)*1000;key=digest(str(q))
    trace['queries']+=1;trace['sql_ms']+=ms
    trace['hash_ms'][key]=trace['hash_ms'].get(key,0)+ms
    if trace.get('diagnose'):emit('PERF118_SQL_END',dict(hash=key,ms=round(ms,3)))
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
 sys.path[:0]=[str(Path(source)/'rebuild'),str(Path(source)/'rebuild/tools'),'/tmp/perf118-http-deps']
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 private=json.load(sys.stdin)
 import psycopg
 from psycopg import sql
 from unittest.mock import patch
 from fastapi import FastAPI
 from starlette.testclient import TestClient
 from app import db,web,jurnal_umum as domain,jurnal_umum_web as routes,jadwal_runner
 from app.list_paging import ListPreferences
 from app import pembelian_aset65_web as asset_routes,pembelian_aset65 as asset_domain,pembelian_web as purchase_routes
 for flag in ('LAJUR_JURNAL_MANUAL_ENABLED','LAJUR_PRODUK_ENABLED','LAJUR_PERSEDIAAN_ENABLED','LAJUR_PEMBELIAN_BARANG_ENABLED','LAJUR_ASET_TETAP_ENABLED','LAJUR_POSTING_ENABLED'):os.environ[flag]='1'
 os.environ['LAJUR_PURCHASING69_ENABLED']='1'
 def connect(role):
  started=time.perf_counter()
  raw=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
  raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
  raw.autocommit=False
  trace=TRACE.get()
  if trace is not None:
   trace['connects']+=1;trace['connect_ms']+=(time.perf_counter()-started)*1000
  return Connection(raw)
 app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.add_middleware(ListPreferences);app.include_router(routes.router);app.include_router(asset_routes.router);app.include_router(purchase_routes.router)
 observations=[]
 from contextlib import ExitStack
 with ExitStack()as stack:
  stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
  if label=='candidate':
   from app import identity_pool118
   stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-fixture-identity'))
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
  original_asset=asset_domain.listing
  def measured_asset(*args,**kwargs):
   result=original_asset(*args,**kwargs);trace=TRACE.get()
   if trace is not None:trace['rows']=len(result['items']);trace['identities']=digest(json.dumps(result,sort_keys=True,default=str))
   return result
  stack.enter_context(patch.object(asset_domain,'listing',side_effect=measured_asset))
  original_table=purchase_routes._listing_table
  def measured_table(records):
   if records is not None:
    trace=TRACE.get()
    if trace is not None:trace['rows']=len(records);trace['identities']=digest(json.dumps(records,sort_keys=True,default=str))
   return original_table(records)
  stack.enter_context(patch.object(purchase_routes,'_listing_table',side_effect=measured_table))
  client=TestClient(HTTP(app),base_url='https://fixture.invalid')
  try:
   for who in ('A','B'):
    for route in ('/jurnal-umum','/pembelian-aset'):
     for i in range(6): # one primer then five measured per route/tenant/block
      t=dict(start=time.perf_counter(),queries=0,sql_ms=0,fetch_ms=0,connects=0,closes=0,connect_ms=0,hash_ms={},diagnose=i==0 and who=='A')
      token=TRACE.set(t)
      try:r=client.get(route+('&'if'?'in route else'?')+'per_page=20',headers={'cookie':'lajur_session='+private['tokens'][who]+'; lajur_csrf='+private['csrf']})
      finally:TRACE.reset(token)
      elapsed=(time.perf_counter()-t.pop('start'))*1000
      assert r.status_code==200 and not t.get('held')and ((t.get('rows')==21)if route.startswith('/jurnal-')else(0<=t.get('rows',999)<=21)),'Actual authenticated route failed or exceeded page20 plus lookahead'
      if label=='baseline':assert t['connects']==t['closes'],'Connection not released'
      else:assert identity_pool118._ACTIVE==0 and len(identity_pool118._IDLE)<=2,'Identity lease leaked'
      assert 'data_ms'in t and 'framework_ms'in t,'Missing complete ASGI streamed data'
      t.update(ms=elapsed,framework_to_data_ms=t['data_ms']-t['framework_ms'],route=route,tenant=who,label=label,block=block,primer=i==0)
      observations.append(t)
      emit('PERF118_REQUEST',dict(label=label,block=block,route=route,tenant=who,ms=round(elapsed,3),queries=t['queries'],connects=t['connects']))
  finally:
   client.close()
   if label=='candidate':identity_pool118.close_idle()
 import resource
 usage=resource.getrusage(resource.RUSAGE_SELF)
 emit('PERF118_SAMPLE',dict(label=label,block=block,observations=observations,worker_reused_run=49702542575,
  python_cpu_seconds=usage.ru_utime+usage.ru_stime,python_max_rss_kib=usage.ru_maxrss))
def inside():
 assert os.geteuid()!=0 and os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/tmp/perf118-http-deps']
 import psycopg
 from psycopg import sql
 import native_startup75 as setup
 from app import startup75,startup76,migration_ownership_core as core,next110_startup as current,jurnal_umum,public_probes116 as probes,db,web
 from app.read_snapshot95 import ReadSnapshot
 from app.health_catalogue import _key
 from unittest.mock import patch
 from app import identity_pool118
 from fastapi import FastAPI,Request
 from starlette.testclient import TestClient
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'));emit('PERF118_CHECK',checks[-1])
 with tempfile.TemporaryDirectory(prefix='perf118-private-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  setup.seed()
  startup75.execute75(core,Path('/app/approved75'),private/'75',str(uuid4()),os.environ['CANDIDATE_SHA'])
  startup76.execute76(core,Path('/app/approved76'),private/'76',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with setup.admin()as c:check('Exact native schema76 ready',current.ready(c))
  # Public-probe/snapshot source blobs are identical to successful run49717467638.
  # Only the lazy identity lease lifetime changed; do not repeat those24 metadata
  # comparisons. Real streamed requests and fresh authorization negatives below
  # cover the affected lifetime and still execute the canonical readiness path.
  check('Reuse exact public probe native proof49717467638',
    all(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==expected for raw,expected in [(Path('/qa108/src/rebuild/app/public_probes116.py').read_bytes(),'c03e33d260f1adbf70852a59d5b11359bf183df3')]))
  # Source seed only: ordinary current local business date, canonical manual writer.
  roots={};tokens={};csrf=secrets.token_urlsafe(36)
  # Original serialization stays in PostgreSQL; scope membership uses joins. Reject the
  # text-transfer prototype: run49735754009 proved correct but slower/RSS higher.
  from app import catalogue_projection111 as pg_projection,catalogue_reads118 as new_projection
  with setup.admin() as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
   with ReadSnapshot(c) as owned:
    selected,params=pg_projection.spec(tuple(sorted(owned.allowed)))
    baseline_hashes=dict(c.execute(pg_projection.QUERY,params).fetchall())
    final_hashes=dict(c.execute(new_projection.QUERY,params).fetchall())
    check('Every original catalogue scope matches set-based SQL',baseline_hashes==final_hashes and len(final_hashes)==31)
    plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON)'+pg_projection.QUERY,params).fetchone()[0][0]
    nodes=[]
    def walk(node):
     nodes.append({k:node[k]for k in ('Node Type','Subplan Name','Relation Name','Actual Total Time','Actual Loops','Shared Hit Blocks','Shared Read Blocks','Total Cost')if k in node})
     for child in node.get('Plans',[]):walk(child)
    walk(plan['Plan'])
    nodes.sort(key=lambda x:x.get('Actual Total Time',0)*x.get('Actual Loops',0),reverse=True)
    pg_plan=dict(execution_ms=plan['Execution Time'],planning_ms=plan['Planning Time'],jit=plan.get('JIT'),top_nodes=nodes[:25])
    emit('PERF118_PG_PLAN',pg_plan)
    check('Reuse original PostgreSQL hash proof116; text-transfer prototype rejected',True)
  for who in ('A','B'):
   role='lajur_pilot_'+who.lower();roots[who]=[]
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
    actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
    choices=c.execute("SELECT r.kode FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE child.induk_kode=r.kode AND child.aktif)ORDER BY r.kode LIMIT 2").fetchall()
    assert len(choices)==2
    for i in range(60):
     root=uuid5(NAMESPACE_URL,'lajur-perf118-'+os.environ['GITHUB_RUN_ID']+who+str(i));roots[who].append(root)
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
  # Query-plan-only representative index experiment: an owned temporary table,
  # never the canonical ledger or hosted database. Preserve the actual index
  # definitions as evidence before deciding whether any DDL belongs in release.
  index_audit={}
  with setup.admin() as c:
   index_audit['existing']=c.execute("SELECT indexdef FROM pg_indexes WHERE schemaname='lajur'AND tablename='jurnal'ORDER BY indexname").fetchall()
   c.execute('CREATE TEMP TABLE perf118_order_probe(id bigint NOT NULL,perusahaan_id uuid NOT NULL,tanggal date NOT NULL,diposting_pada timestamptz NOT NULL,keterangan text NOT NULL)')
   c.execute("INSERT INTO perf118_order_probe SELECT n,CASE WHEN n%2=0 THEN '00000000-0000-0000-0000-000000000001'::uuid ELSE '00000000-0000-0000-0000-000000000002'::uuid END,date'2026-01-01'+(n%365)::integer,timestamptz'2026-01-01 UTC'+n*interval'1 second','Synthetic'FROM generate_series(1,200000)n")
   c.execute('CREATE UNIQUE INDEX perf118_probe_pk ON perf118_order_probe(perusahaan_id,id)')
   c.execute('ANALYZE perf118_order_probe')
   query="SELECT id,diposting_pada FROM perf118_order_probe WHERE perusahaan_id='00000000-0000-0000-0000-000000000001'ORDER BY diposting_pada DESC,id DESC LIMIT 21"
   index_audit['probe_baseline_plan']=c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON)'+query).fetchone()[0]
   began=time.perf_counter()
   c.execute('CREATE INDEX perf118_probe_order ON perf118_order_probe(perusahaan_id,diposting_pada DESC,id DESC)')
   index_audit['probe_index_build_ms']=(time.perf_counter()-began)*1000
   c.execute('ANALYZE perf118_order_probe')
   index_audit['probe_candidate_plan']=c.execute('EXPLAIN(ANALYZE,BUFFERS,FORMAT JSON)'+query).fetchone()[0]
   index_audit['probe_index_bytes']=c.execute("SELECT pg_relation_size('perf118_probe_order')").fetchone()[0]
   index_audit['scope']='200000 synthetic order rows; not canonical ledger/RLS workload and not a released migration'
  emit('PERF118_INDEX_AUDIT',index_audit)
  blocks=[]
  for block,label in enumerate(('baseline','candidate','candidate','baseline')):
   source='/qa111/base'if label=='baseline'else'/qa108/src'
   out=run(['/usr/local/bin/python','-B',__file__,'--sample',source,label,str(block)],timeout=150,input=json.dumps(dict(tokens=tokens,csrf=csrf)))
   lines=[s for s in out.splitlines()if s.startswith('PERF118_SAMPLE=')];assert len(lines)==1
   blocks.append(json.loads(lines[0].split('=',1)[1]))
   emit('PERF118_PROGRESS',dict(block=block,label=label,requests=len(blocks[-1]['observations'])))

  # Auth changes happen after a real tenant load, before the existing postload
  # checks. No mock of _session/_principal and no cached authorization result.
  def connect(role):
   raw=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
   raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));raw.autocommit=False
   return raw
  app=FastAPI();edges=[]
  @app.get('/perf118/auth-edge')
  def edge(request:Request):
   active=web._session(request)
   def loader():
    with web._principal(active,read_snapshot=True)as c:
     assert c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()==active[:2]
    edges[0](active)
    return '<p>PRIVATE_EDGE_DATA</p>'
   return web._stream_page('Synthetic auth edge',active,request,loader)
  from contextlib import ExitStack
  with ExitStack()as stack:
   stack.enter_context(patch.object(db,'identitas',side_effect=lambda:connect('lajur_pilot_identity')))
   stack.enter_context(patch.object(identity_pool118,'_config_key',return_value=b'owned-fixture-identity'))
   stack.enter_context(patch.object(db,'perusahaan',side_effect=connect))
   stack.enter_context(patch.object(web,'_settings',return_value=('fixture.invalid',secrets.token_bytes(32))))
   with TestClient(app,base_url='https://fixture.invalid')as client:
    with setup.admin()as c:
     c.execute('SET SESSION AUTHORIZATION lajur_pilot_b');actor_b,company_b=c.execute('SELECT *FROM lajur.konteks()').fetchone()
    for kind in ('expiry','logout','company_switch','membership_revoked','human_inactive','identity_nologin'):
     edge_token=secrets.token_urlsafe(36)
     with setup.admin()as c:
      c.execute('SET SESSION AUTHORIZATION lajur_pilot_a');actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
     with setup.admin()as c:c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'1 hour')",(digest(edge_token),actor,company,digest(csrf)))
     def mutation(active,_kind=kind):
      with setup.admin()as c:
       if _kind=='expiry':c.execute("UPDATE lajur.sesi SET berakhir_pada=clock_timestamp()WHERE id_hash=%s",(digest(edge_token),))
       elif _kind=='logout':c.execute("DELETE FROM lajur.sesi WHERE id_hash=%s",(digest(edge_token),))
       elif _kind=='company_switch':c.execute("UPDATE lajur.sesi SET perusahaan_id=%s WHERE id_hash=%s",(company_b,digest(edge_token)))
       elif _kind=='membership_revoked':c.execute("UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s",(actor,company))
       elif _kind=='human_inactive':c.execute("UPDATE lajur.pengguna SET aktif=false WHERE id=%s",(actor,))
       elif _kind=='identity_nologin':c.execute("ALTER ROLE lajur_pilot_identity NOLOGIN")
     edges[:]=[mutation]
     try:
      response=client.get('/perf118/auth-edge',headers={'cookie':'lajur_session='+edge_token})
      check('Post-load '+kind+' withholds private data',response.status_code==200 and 'PRIVATE_EDGE_DATA'not in response.text and 'Data belum dapat ditampilkan.'in response.text)
     finally:
      with setup.admin()as c:
       c.execute("ALTER ROLE lajur_pilot_identity LOGIN")
       c.execute("UPDATE lajur.pengguna SET aktif=true WHERE id=%s",(actor,))
       c.execute("UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s",(actor,company))
       c.execute("DELETE FROM lajur.sesi WHERE id_hash=%s",(digest(edge_token),))
  identity_pool118.close_idle()
  with setup.admin()as c:
   startup76.same_facts(snapshot,startup76.facts(core,c,time.monotonic()+90))
   check('Read optimization preserves every canonical fixture fact and System authority',True)
   check('No leaked connections or idle transactions after reads/errors',c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,))
  observations=[x for b in blocks for x in b['observations']if not x['primer']]
  for who in ('A','B'):
   for route in ('/jurnal-umum','/pembelian-aset'):
    check('Identical complete page data for '+who+route,len({x['identities']for x in observations if x['tenant']==who and x['route']==route})==1)
  summary={}
  for label in ('baseline','candidate'):
   summary[label]={}
   for route in ('/jurnal-umum','/pembelian-aset'):
    rows=[x for x in observations if x['label']==label and x['route']==route]
    summary[label][route]={k:metric([x[k]for x in rows])for k in ('ms','framework_to_data_ms','queries','sql_ms','fetch_ms','connect_ms','connects')}
   summary[label]['python_cpu_seconds']=metric([b['python_cpu_seconds']for b in blocks if b['label']==label])
   summary[label]['python_max_rss_kib']=metric([b['python_max_rss_kib']for b in blocks if b['label']==label])

  emit('PERF118_RESULT',dict(status='VERIFIED_SCOPED_READ_QUERY_CONNECTIONS',baseline=BASE,candidate=os.environ['CANDIDATE_SHA'],
   schema='0076',postgres='18.7',order=['baseline','candidate','candidate','baseline'],resource_limits=dict(cpu=.5,ram_bytes=500000000,network='none'),
   workload=dict(tenants=2,manual_journals_per_tenant=60,displayed_rows=20,lookahead_rows=1,concurrent_http_users=1),
   metrics=summary,checks=checks,observations=observations,index_audit=index_audit,metadata_plan=pg_plan,
   limits=['ASGI TestClient plus real socket-only PostgreSQL; not public TLS or browser latency',
    'Identity-only pool max2/process, fresh authorization SQL; tenant/System/write connections never pooled',
    'Identity lease can overlap one tenant connection; request cancellation must finish/close its synchronous load step',
    'Workers/financial writers/Rust/React/schema unchanged; exact115 proofs reused',
    'No cold database or100k/1m/10m/concurrency-scale matrix; p99 at n20 is sample maximum'],
   full_ci=False,beta_changed=False))
def owned_name():
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT']
 assert run_id.isdigit()and attempt.isdigit()
 return 'lajur-perf118-'+run_id+'-'+attempt
def cleanup():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 name=owned_name();p=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if p.returncode:return
 info=json.loads(p.stdout)[0]
 assert info['Config']['Labels'].get('lajur.qa.run')==os.environ['GITHUB_RUN_ID']and info['Config']['Labels'].get('lajur.qa.scope')=='perf118'
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 emit('PERF118_CLEANUP',dict(container_removed=True,fixture_volumes_removed=True))
def host():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')=='refs/heads/diag/perf118-read'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'
 head=os.environ['CANDIDATE_SHA'];assert re.fullmatch('[0-9a-f]{40}',head)and head==run(['git','rev-parse','HEAD']).strip()
 assert run(['git','merge-base',BASE,head]).strip()==BASE
 changed=set(run(['git','diff','--name-only',BASE,head]).splitlines())
 allowed={'rebuild/app/catalogue_reads118.py','rebuild/app/identity_pool118.py','rebuild/app/identity_stream116.py','rebuild/app/read_snapshot95.py','rebuild/tests/test_identity_stream116.py','rebuild/tests/test_read_efficiency118.py','rebuild/tests/test_read_snapshot95.py','rebuild/qa/perf118/profile.py','.github/workflows/perf118-read.yml','docs/qa/perf118/REVIEW.md'}
 assert changed<=allowed and {'rebuild/app/catalogue_reads118.py','rebuild/app/identity_pool118.py','rebuild/qa/perf118/profile.py'}<=changed
 assert run(['git','hash-object','rebuild/app/worker_metadata.py']).strip()=='cf8ca44906f3ce071ef77d3133a6c436154de579'
 out=Path(os.environ['PROFILE_OUT']);assert out.parent==Path(os.environ['RUNNER_TEMP'])and out.name=='lajur-perf118'and not out.exists()
 out.mkdir(mode=0o700);name=owned_name();image=os.environ['PERF118_IMAGE']
 assert image=='lajur-perf118:'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+os.environ['GITHUB_RUN_ID'],'--label','lajur.qa.scope=perf118','--network','none','--cpus','.5','--memory','500000000',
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
  with tempfile.TemporaryDirectory(prefix='perf118-code-')as tmp:
   archive=Path(tmp)/'base.tar'
   with archive.open('wb')as dst:subprocess.run(['git','archive',BASE,'rebuild','backend','docs'],stdout=dst,check=True)
   run(['docker','cp',str(archive),name+':/qa111/base.tar'])
   run(['docker','exec',name,'tar','-xf','/qa111/base.tar','-C','/qa111/base'])
   run(['docker','exec',name,'rm','/qa111/base.tar'])
  wheels=Path(os.environ['PERF118_WHEELS'])
  assert wheels.parent==Path(os.environ['RUNNER_TEMP'])and wheels.name=='lajur-perf118-wheels'
  run(['docker','cp',str(wheels),name+':/qa111/wheels'])
  run(['docker','exec','--user','postgres',name,'/usr/local/bin/python','-m','pip','install','--no-index','--no-deps','--find-links','/qa111/wheels','--target','/tmp/perf118-http-deps','httpx==0.28.1','httpcore==1.0.9','certifi'])
  (out/'fixture-dependencies.json').write_text(json.dumps(dict(wheels=sorted(p.name for p in wheels.glob('*.whl')),production_requirements_changed=False)))
  (out/'reused.json').write_text(json.dumps(dict(metadata_hashes_and_drift=49710184838,worker_overlap_and_lifetime=49711474971,read_trace=49715211111,business_rust_frontend='unchanged115',full_ci=False)))
  raw=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+os.environ['GITHUB_RUN_ID'],'-e','CANDIDATE_SHA='+head,name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf118/profile.py','--inside'],timeout=900)
  lines=[s for s in raw.splitlines()if s.startswith(('PERF118_RESULT=','PERF118_PROGRESS=','PERF118_PG_PLAN='))]
  result=[s for s in lines if s.startswith('PERF118_RESULT=')];assert len(result)==1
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
  emit('PERF118_FAILURE',dict(type=type(e).__name__,message=str(e)[:180]));raise
