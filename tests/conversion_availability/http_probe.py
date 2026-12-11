"""Reuse the proved normal-login transport; direct in-fixture HTTP timing.
No business POST, no hosted requests and no duplicate accepted writes.
"""
from pathlib import Path
import ast,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux'];r=json.loads((W/'docs/qa/direct_return74/HTTP-AVAILABILITY-PRESENTATION.json').read_text());seed=json.loads((Q/'AVERAGE-SOURCE.json').read_text());out=Q/'HTTP-PROBE.json';assert not out.exists()
m=ast.parse((W/'tests/conversion96/http_readonly.py').read_text());child=next(n.value.value for n in m.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='child'for t in n.targets))
child=child.replace("for who in ['a','b']:","for who in ['b']:",1)
needle="after=facts();assert before==after"
extra=r'''
import time,math,statistics
from decimal import Decimal
ctx=p['seed']['context'];params={k:str(ctx[k])for k in ['warehouse_id','date','manufactured_product_id','formula_revision']};h={'X-Lajur-Company':ctx['company_id']};samples=[]
for i in range(12):
 started=time.perf_counter();r=client.get(prefix+'/availability',params=params,headers=h);duration=(time.perf_counter()-started)*1000
 assert r.status_code==200,(r.status_code,r.text[:160]);v=r.json();assert all(x['available_quantity_base']=='10000.025'for x in v['materials']);assert r.headers['cache-control']=='no-store';samples.append(round(duration,3))
ids=[];total=Decimal(0)
for page in [1,2]:
 r=client.get(prefix+'/available-lots',params={**params,'product_id':p['seed']['ids']['raw'],'page':str(page),'per_page':'20'},headers=h);assert r.status_code==200,r.text[:160];v=r.json();assert v['pagination']['total']==26 and len(v['items'])==(20 if page==1 else 6)
 for lot in v['items']:ids.append(lot['lot_id']);total+=Decimal(lot['available_quantity_base'])
assert len(set(ids))==26 and total==Decimal('10000.025')
for extra in [{'company_id':ctx['company_id']},{'page':'2'},{'date':'2026-12-10'}]:
 # Repeating the date parameter is rejected, rather than accepting one silently.
 pairs=list(params.items())+list(extra.items());rr=client.get(prefix+'/availability',params=pairs,headers=h);assert rr.status_code==422,rr.status_code
warm=sorted(samples[1:]);timing=dict(samples_ms=samples,first_ms=samples[0],warm_p50_ms=statistics.median(warm),warm_p95_ms=warm[math.ceil(.95*len(warm))-1],warm_p99_ms=warm[math.ceil(.99*len(warm))-1],maximum_ms=max(samples),profile='Debug runtime/native PG18.7 0.5CPU fixture, direct in-cluster HTTP, 12 samples only; not Railway or representative load',sql_query_count='not measured')
'''
# Extra probes must run while the same authenticated client context remains open.
needle="  results.append(dict(role=who,normal_login=True,company_selected=True,shell=200,bootstrap=200,choices=counts,cross_tenant_header=409,missing_company=409))"
assert needle in child
# Indent added block inside the with-clause.
child=child.replace(needle,needle+'\n'+'\n'.join('  '+line if line else ''for line in extra.splitlines()),1)
child=child.replace("business_posts=0,workers_enabled=False", "api_timing=timing,dated_lot_pages=2,unique_lots=26,business_posts=0,workers_enabled=False",1)
p=subprocess.run(D+['exec','-i','-u','postgres',r['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(port=r['port'],seed=seed)),text=True,capture_output=True,timeout=100)
v=json.loads(p.stdout)if p.returncode==0 else dict(status='FAIL_STOP_READONLY_HTTP',exit=p.returncode,error=p.stderr[-2200:]);v['source_sha256']=r['source_sha256'];out.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps({k:v[k]for k in v if k not in ['requests']}));raise SystemExit(p.returncode)
