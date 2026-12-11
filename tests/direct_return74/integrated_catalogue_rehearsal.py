"""Full purchase+Sales74 catalogue rehearsal; rollback only, never approves pins.
Owned disposable73 fixture, no grants, transactions or hosted access.
"""
from pathlib import Path
import sys,json,hashlib,subprocess,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
sys.path[:0]=[str(W/'rebuild/tools'),str(W/'rebuild')]
import financial74_source as source
from app import payment_correction_startup73 as prior,financial_startup74 as draft
from migrasi_indeks_buku_besar import BASE_CATALOG
mp=Q/'FIXTURE74-SOURCE73-integrated2.json';m=json.loads(mp.read_text())
assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
o=Q/'INTEGRATED74-CATALOGUE-DRAFT.json';assert not o.exists(),'Read prior result before another attempt'
raw,sha,_,rows=source.probe_source();assert len(rows)==70 and len(source.FRAGMENTS)==31
checks=list(prior.catalogue_checks())
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']=={'lajur.fixture':'synthetic','lajur.operation':m['operation'],'lajur.owner':'root'}
assert meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
fragments={n:(W/'backend/migrations'/n).read_text()for n in source.FRAGMENTS}
registry=source.registry(rows,{k:'0'*64 for k in source.MODULES+('_shared',)})
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin);out=Path('/var/lib/postgresql/return74-bootstrap/integrated-catalogue.json');assert not out.exists()
r=dict(status='INTENT_FULL_COMPOSITION_ROLLBACK',source_input_sha256=p['sha'],full_ci=False,beta_touched=False,release_approved=False,not_authorized_for_apply=True)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def facts(c):
 tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall()
  tables[name]=dict(count=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
def catalogues(c):return [c.execute(q,a).fetchone()[0]for q,a,e in p['checks']]
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
  c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
  before=facts(c);old=catalogues(c);assert old==[e for q,a,e in p['checks']]
  assert c.execute(p['footprint']).fetchone()==(False,);c.execute('ROLLBACK');r['before']=before;save()
  with c.transaction(force_rollback=True):
   c.execute("SET LOCAL statement_timeout='20s'")
   for name,s in p['fragments'].items():
    r['current_fragment']=name;save();c.execute(s)
    # Native Sales DDL is present even before its registry: detect the footprint.
    if name=='0074_sales_unbilled_return_sources.sql':
     c.execute('SET LOCAL ROLE postgres');assert c.execute(p['footprint']).fetchone()==(True,);r['sales_partial_footprint']=True;save()
   r['current_fragment']='registry';save();c.execute(p['registry'])
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(p['version'],p['sha']))
   c.execute('SET LOCAL ROLE postgres');r['after_checks']=catalogues(c)
   r['pins']=dict(c.execute('SELECT x,lajur._pin_sumber_lot72(x)FROM unnest(%s::text[])x',(p['modules'],)).fetchall());r['pins']['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0]
   r['catalogue']=c.execute(p['catalogue']).fetchone()[0];r['core']=c.execute(p['core']).fetchone()[0]
   r['after_table_count']=c.execute("SELECT count(*)FROM pg_tables WHERE schemaname='lajur'").fetchone()[0]
  c.execute('BEGIN READ ONLY');after=facts(c);assert before==after;assert catalogues(c)==old;assert c.execute(p['footprint']).fetchone()==(False,);c.execute('ROLLBACK')
  r.update(status='DRAFT_FULL_COMPOSITION_ROLLBACK_MEASURED_NOT_REVIEWED',current_fragment=None,all_business_rows_sequences_functions_exact=True,rollback_checks_exact=True,checks=[dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),before=e,after=r['after_checks'][i])for i,(q,a,e)in enumerate(p['checks'])]);save();print(json.dumps({k:v for k,v in r.items()if k!='before'}))
except BaseException as e:r.update(status='FAIL_FULL_COMPOSITION_ROLLED_BACK_RECONCILE',error_type=type(e).__name__,error=str(e));save();raise
'''
payload=dict(sha=sha,fragments=fragments,registry=registry,version=source.VERSION,modules=source.MODULES,checks=checks,catalogue=draft.CATALOG,core=BASE_CATALOG,footprint=draft.FOOTPRINT)
o.write_text(json.dumps(dict(status='INTENT_FULL_COMPOSITION_ROLLBACK',operation=m['operation'],source_input_sha256=sha),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=120)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/integrated-catalogue.json'],capture_output=True,text=True,timeout=10)
r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1600:]);r['operation']=m['operation'];r['functions']=draft.FUNCTIONS;r['tables']=draft.TABLES
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after_checks','functions','tables','checks']}));raise SystemExit(x.returncode)
