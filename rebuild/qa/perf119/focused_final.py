"""Isolate backend-local cold catalogue cost; no pool or product changes."""
import json,time,math
def run(ctx):
 from app import catalogue_reads118 as current,catalogue_projection111 as prior,metadata_catalogue,startup76,migration_ownership_core as core
 from app.health_catalogue import _key
 selected,params=prior.spec(tuple(sorted(_key(q,p)for q,p,e in metadata_catalogue.checks())))
 with ctx['setup'].admin()as c:before=startup76.facts(core,c,time.monotonic()+90)
 rows=[];expected=None
 for role in(ctx['role'],'lajur_pilot_b'):
  for cycle in range(5):
   t=time.perf_counter()
   with ctx['connect'](role)as c:
    connect_ms=1000*(time.perf_counter()-t)
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    for position in range(3):
     t=time.perf_counter();result=c.execute(current.QUERY,params,prepare=False).fetchall();elapsed=1000*(time.perf_counter()-t)
     decoded=prior.decoded(selected,result)
     if expected is None:expected=decoded
     assert decoded==expected
     rows.append(dict(role=role,cycle=cycle,position=position+1,connect_ms=round(connect_ms,3),sql_ms=round(elapsed,3)))
    c.execute('ROLLBACK')
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 summary=[]
 for role in(ctx['role'],'lajur_pilot_b'):
  for position in range(1,4):
   v=sorted(r['sql_ms']for r in rows if r['role']==role and r['position']==position)
   summary.append(dict(role=role,position=position,n=len(v),p50_ms=v[len(v)//2],max_ms=max(v)))
 print('PERF119_FOCUSED_RESULT='+json.dumps(dict(status='VERIFIED_COLD_BACKEND_METADATA_DIAGNOSTIC_ONLY',canonical_hashes=len(selected),summaries=summary,raw_samples=rows,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Owned PG18.7 .5CPU/500MB, two principals, five separate connections each','Same production119 SQL, RRRO, prepare=False; first versus subsequent executions','Local peer test seam, not real TLS connection acquisition or production pooling','No request validation removed, no product/pool/config/DDL changes']),sort_keys=True),flush=True)
