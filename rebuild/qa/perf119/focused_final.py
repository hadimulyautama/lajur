"""SQL-only follow-up: reduce materialized catalogue row width, no product edit."""
import json,math,time
def run(ctx):
 from app import catalogue_reads118 as current,catalogue_projection111 as prior,metadata_catalogue,startup76,migration_ownership_core as core
 from app.health_catalogue import _key
 baseline=current.QUERY
 selected,params=prior.spec(tuple(sorted(_key(q,p)for q,p,e in metadata_catalogue.checks())))
 old="funcs AS MATERIALIZED(SELECT p.* FROM pg_proc p"
 assert baseline.count(old)==1 and baseline.count("md5(p.prosrc)")==1
 # Keep the same public catalogues and MD5 input; avoid carrying every pg_proc
 # column and the full source body through two materialized intermediate rows.
 fields="p.oid,p.proname,p.proargtypes,p.procost,p.prorows,p.prorettype,p.proowner,p.prolang,p.prosecdef,p.provolatile,p.proisstrict,p.proparallel,p.proleakproof,p.proretset,p.proconfig,p.proacl,md5(p.prosrc) AS source_md5"
 candidate=baseline.replace("md5(p.prosrc)","p.source_md5").replace(old,"funcs AS MATERIALIZED(SELECT "+fields+" FROM pg_proc p")
 results=[];plans=[]
 with ctx['setup'].admin()as c:before=startup76.facts(core,c,time.monotonic()+90)
 for role in(ctx['role'],'lajur_pilot_b'):
  with ctx['connect'](role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   assert c.execute('SHOW transaction_read_only').fetchone()[0]=='on'
   expected=c.execute(baseline,params,prepare=False).fetchall()
   got=c.execute(candidate,params,prepare=False).fetchall()
   assert prior.decoded(selected,got)==prior.decoded(selected,expected)
   for label,query in(('baseline',baseline),('candidate',candidate),('candidate',candidate),('baseline',baseline)):
    for sample in range(5):
     t=time.perf_counter();rows=c.execute(query,params,prepare=False).fetchall()
     elapsed=1000*(time.perf_counter()-t)
     assert rows==expected
     results.append(dict(role=role,label=label,ms=round(elapsed,3)))
   for label,query in(('baseline',baseline),('candidate',candidate)):
    plan=c.execute('EXPLAIN(ANALYZE,BUFFERS,TIMING OFF,FORMAT JSON) '+query,params,prepare=False).fetchone()[0][0]
    p=plan['Plan'];plans.append(dict(role=role,label=label,execution_ms=plan['Execution Time'],planning_ms=plan['Planning Time'],shared_hits=p.get('Shared Hit Blocks'),shared_reads=p.get('Shared Read Blocks'),temp_reads=p.get('Temp Read Blocks'),temp_writes=p.get('Temp Written Blocks'),jit=plan.get('JIT')))
   c.execute('ROLLBACK')
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 summaries=[]
 for role in(ctx['role'],'lajur_pilot_b'):
  for label in('baseline','candidate'):
   v=sorted(x['ms']for x in results if x['role']==role and x['label']==label)
   summaries.append(dict(role=role,label=label,n=len(v),p50_ms=v[math.ceil(len(v)*.5)-1],p95_ms=v[math.ceil(len(v)*.95)-1],p99_ms=v[-1],max_ms=v[-1]))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_SQL_WIDTH_EXPERIMENT_NOT_PRODUCT',canonical_hashes=len(selected),summaries=summaries,plans=plans,raw_samples=results,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Same owned PG18.7 .5CPU/500MB RRRO, two principals, normal execute ABBA5 prepare=False','SQL only; no HTTP/Rust/TLS/browser latency assertion','No production/source/config/DDL/view/index changes; implement only after measured benefit']),sort_keys=True),flush=True)
