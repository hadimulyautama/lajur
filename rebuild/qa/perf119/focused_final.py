"""Native delta for change-stamped metadata reuse; no hosted operations."""
import hashlib,io,json,math,runpy,secrets,shutil,subprocess,time,unittest
from pathlib import Path
def run(ctx):
 from app import catalogue_epoch120 as reuse,catalogue_reads118,read_snapshot95,startup76,migration_ownership_core as core,next110_startup
 from psycopg import sql
 unit=runpy.run_path('/qa108/src/rebuild/tests/test_catalogue_epoch120.py')
 result=None #16 unit delta passed in49784300589; product is unchanged here
 checks=[]
 def check(name,ok):
  assert ok,name
  checks.append(name)
 stats={}
 class Meter:
  def __init__(self,raw):self.raw=raw;self.info=raw.info
  def __getattr__(self,k):return getattr(self.raw,k)
  def __enter__(self):self.raw.__enter__();return self
  def __exit__(self,*a):return self.raw.__exit__(*a)
  def execute(self,q,p=None,**kw):
   stats[str(q)]=stats.get(str(q),0)+1
   return self.raw.execute(q,p,**kw)
 def ready(role):
  stats.clear()
  with ctx['connect'](role)as raw:
   raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   with read_snapshot95.ReadSnapshot(Meter(raw))as c:
    valid=next110_startup.ready(c)
    bound=c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
  return valid,dict(stats),bound
 with ctx['setup'].admin()as c:before=startup76.facts(core,c,time.monotonic()+90)
 reuse.clear()
 initial,initial_stats,_=ready(ctx['role'])
 check('prime actual current76 validation before DDL regression',initial)
 from app import metadata_catalogue,catalogue_projection111
 from app.health_catalogue import _key
 selected,scope_params=catalogue_projection111.spec(tuple(sorted(_key(q,p)for q,p,e in metadata_catalogue.checks())))
 names=sorted({n for scope in json.loads(scope_params[0])for n in scope['functions']})
 with ctx['setup'].admin()as c:
  target=c.execute("SELECT p.proname,p.procost FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname=ANY(%s)AND p.pronargs=0 ORDER BY(p.proname LIKE 'registri_%%')DESC,p.proname LIMIT 1",(names,)).fetchone()
  assert target is not None,'No actual controlled zero-argument function for owned cost drift'
  name,cost=target
  c.execute(sql.SQL('ALTER FUNCTION lajur.{}()COST {}').format(sql.Identifier(name),sql.Literal(float(cost)+1)));c.commit()
 try:
  try:drift=ready(ctx['role'])[0]
  except (ValueError,RuntimeError):drift=False
  check('DDL drift invalidates prior success and current canonical validator rejects it',drift is False)
 finally:
  with ctx['setup'].admin()as c:
   c.execute(sql.SQL('ALTER FUNCTION lajur.{}()COST {}').format(sql.Identifier(name),sql.Literal(float(cost))));c.commit()
 restored,restore_stats,_=ready(ctx['role'])
 check('compatible rollback revalidates completely before reuse',restored and restore_stats.get(catalogue_reads118.QUERY,0)>0)
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 # Real async metadata path; the current helpers and role remain unmodified.
 import asyncio,psycopg
 from app.worker_metadata import AsyncCatalogue
 async def asynchronous():
  observations=[]
  for i in range(2):
   raw=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
   try:
    await raw.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(ctx['role'])))
    await raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    class AsyncMeter:
     def __init__(self):self.info=raw.info;self.calls=0
     def __getattr__(self,k):return getattr(raw,k)
     async def execute(self,q,p=None,**kw):
      if str(q)==catalogue_projection111.QUERY:self.calls+=1
      return await raw.execute(q,p,**kw)
    meter=AsyncMeter();cat=AsyncCatalogue(meter,metadata_catalogue.checks())
    ok=await next110_startup.async_ready(cat)
    observations.append(dict(ready=ok,full_projection=meter.calls))
    await raw.rollback()
   finally:await raw.close()
  return observations
 async_proof=asyncio.run(asynchronous())
 check('actual async validator retains success and avoids repeat catalogue assembly',all(x['ready']for x in async_proof)and async_proof[-1]['full_projection']==0)
 print('PERF119_CACHE_BOUNDARY_RESULT='+json.dumps(dict(checks=checks,async_proof=async_proof,canonical_facts_unchanged=True)),flush=True)
 # Only the affected real HTTP paths are benchmarked against frozen119.
 import native_pages
 state=native_pages.seed_documents(ctx)
 root=Path('/qa108/src');base=Path(__import__('tempfile').mkdtemp(prefix='catalogue120-owned-'))/'base';shutil.copytree(root,base)
 for filename in('catalogue_reads118.py','catalogue_projection111.py'):
  shutil.copyfile(root/'rebuild/qa/perf120/baseline119'/filename,base/'rebuild/app'/filename)
 token=secrets.token_urlsafe(40);csrf=secrets.token_urlsafe(40);other_token=secrets.token_urlsafe(40);other_csrf=secrets.token_urlsafe(40)
 digest=lambda x:hashlib.sha256(x.encode()).hexdigest()
 other_actor=ctx['read']('lajur_pilot_b','SELECT pengguna_id FROM lajur.konteks()')[0]
 with ctx['setup'].admin()as c:
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(token),state['role_actor'],ctx['company'],digest(csrf)))
  c.execute("INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada)VALUES(%s,%s,%s,%s,now()+interval'2 hours')",(digest(other_token),other_actor,ctx['other'],digest(other_csrf)))
  c.commit();before_http=startup76.facts(core,c,time.monotonic()+90)
 data=dict(passwords={},ca='',token=token,csrf=csrf,company=str(ctx['company']),urls=[],other_session=dict(token=other_token,csrf=other_csrf,company=str(ctx['other'])),extra_probe_urls=['/kas-bank/1110/rekonsiliasi/pilihan?sisi=bank'],benchmark_urls=dict(journal_list='/jurnal-umum',shipping_edit='/penjualan/pengiriman/'+str(state['shipment'])+'/ubah'))
 samples=[];probes=[]
 for label,source in(('baseline',str(base)),('candidate','/qa108/src'),('candidate','/qa108/src'),('baseline',str(base))):
  p=subprocess.run(['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/native_pages.py','--bench',source,label],input=json.dumps(data),text=True,capture_output=True,timeout=100)
  for line in p.stdout.splitlines():
   if line.startswith('PERF119_BENCH='):
    samples.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
   if line.startswith('PERF119_PRIME_HTTP='):
    probes.append(json.loads(line.split('=',1)[1]));print(line,flush=True)
  assert p.returncode==0,'Affected HTTP composition failed: '+label+' '+p.stderr[-900:]
 summaries=[]
 for case in('journal_list','shipping_edit'):
  for label in('baseline','candidate'):
   r=[x for x in samples if x['case']==case and x['label']==label]
   assert len(r)==20 and all(x['valid']for x in r)
   def pct(key,q):
    v=sorted(x[key]for x in r if x[key]is not None)
    return v[math.ceil(len(v)*q)-1]if v else None
   summaries.append(dict(case=case,label=label,n=len(r),p50_ms=pct('ms',.5),p95_ms=pct('ms',.95),p99_ms=pct('ms',.99),max_ms=pct('ms',1),median_container_cpu_ms=pct('container_cpu_ms',.5),median_python_cpu_ms=pct('python_cpu_ms',.5),sql_calls=sorted({x['sql_calls']for x in r}),connects=sorted({x['connects']for x in r})))
 for who in('a','b'):
  rows=[x for x in probes if x['scope']==who]
  check('HTTP bank JSON output remains identical for tenant '+who,len(rows)==4 and all(x['valid']for x in rows)and len({x['json_sha256']for x in rows})==1)
 with ctx['setup'].admin()as c:startup76.same_facts(before_http,startup76.facts(core,c,time.monotonic()+90))
 shutil.rmtree(base.parent)
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_CHANGE_STAMP_DDL_ASYNC_AND_AFFECTED_HTTP',reused_run=49784300589,reused_unit_cases=16,reused_native_cases=4,checks=checks,async_proof=async_proof,summaries=summaries,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Owned PG18.7 .5CPU/500MB, native canonical validators; HTTP ASGI/socket principal seam','ABBA10; cold first requests included; no hosted/TLS/browser latency claim','Cache invalidates conservatively on every write, including business/background writes']),sort_keys=True),flush=True)
