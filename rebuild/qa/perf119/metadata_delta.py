"""Metadata-only normal-execution and TIMING OFF measurements; no new product SQL."""
import json,time,math
def run(ctx):
 from app import catalogue_reads118 as product,catalogue_projection111 as scopes,startup76,migration_ownership_core as core
 from app.read_snapshot95 import _checks
 from app.health_catalogue import _key
 spec=scopes.spec(tuple(sorted(_key(q,p)for q,p,e in _checks())))
 assert spec is not None
 selected,params=spec;rows=[];plans=[]
 from grouped_catalogue import grouped
 original=getattr(product,'UNGROUPED_QUERY',product.QUERY)
 candidate=product.QUERY if hasattr(product,'UNGROUPED_QUERY')else grouped(product.QUERY)
 with ctx['setup'].admin()as c:before=startup76.facts(core,c,time.monotonic()+90)
 for role in('lajur_pilot_a','lajur_pilot_b'):
  with ctx['connect'](role)as c:
   c.prepare_threshold=None
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   expected=c.execute(original,params).fetchall()
   assert len(expected)==len(selected)==31
   for label in('baseline','candidate','candidate','baseline'):
    query=original if label=='baseline'else candidate
    for _ in range(10):
     started=time.perf_counter();actual=c.execute(query,params).fetchall();elapsed=1000*(time.perf_counter()-started)
     assert actual==expected
     rows.append(dict(role=role,label=label,ms=elapsed))
   for label,query in(('baseline',original),('candidate',candidate)):
    result=c.execute('EXPLAIN(ANALYZE,TIMING OFF,BUFFERS,FORMAT JSON)'+query,params).fetchone()[0][0]
    plan=result['Plan']
    plans.append(dict(role=role,label=label,execution_ms=result['Execution Time'],planning_ms=result['Planning Time'],shared_hits=plan.get('Shared Hit Blocks'),shared_reads=plan.get('Shared Read Blocks'),temp_reads=plan.get('Temp Read Blocks'),temp_writes=plan.get('Temp Written Blocks')))
   c.execute('ROLLBACK')
 summary=[]
 for role in('lajur_pilot_a','lajur_pilot_b'):
  for label in('baseline','candidate'):
   values=sorted(r['ms']for r in rows if(r['role'],r['label'])==(role,label));assert len(values)==20
   quantile=lambda q:round(values[math.ceil(q*len(values))-1],3)
   summary.append(dict(role=role,label=label,n=20,p50_ms=quantile(.5),p95_ms=quantile(.95),p99_ms=quantile(.99),max_ms=quantile(1)))
 with ctx['setup'].admin()as c:startup76.same_facts(before,startup76.facts(core,c,time.monotonic()+90))
 print('PERF119_METADATA_RESULT='+json.dumps(dict(status='VERIFIED_METADATA_NORMAL_TIMING_OFF',order='ABBA10',summaries=summary,plans=plans,canonical_hashes=31,canonical_facts_unchanged=True,beta_changed=False,full_ci=False,limits=['Same RR/RO snapshot, ownedPG18.7 .5CPU/500MB','Normal execute includes fetchall; automatic prepare disabled equally to match fresh request connections','SQL-only, not HTTP/browser or hosted latency']),sort_keys=True),flush=True)
