"""One exact source-only delta on the existing owned run; no source reseeding.
Reconciles six-to-seven arguments explicitly, with no GRANT or CASCADE.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-HISTORY-INSTALL.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_NATIVE_CREATE_QA'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
def read(name):return(W/'backend/migrations'/name).read_text()
def before(name):return(Q/('HISTORY74-BEFORE-'+name)).read_text()
def changed_bridge(old,new):
 old_rows={r['signature']:r for r in json.loads(old.split('$payload_return74$')[1])};a,p,b=new.split('$payload_return74$');changes=[]
 for r in json.loads(p):
  prior=old_rows[r['signature']];assert prior['semantic_attributes']==r['semantic_attributes']
  if prior['new']==r['new']:continue
  r=dict(r,old=prior['new'],old_sha256=hashlib.sha256(prior['new'].encode()).hexdigest());changes.append(r)
 if not changes:return ''
 return 'SET LOCAL ROLE lajur_pilot_owner;\n'+a[a.index('DO $bridge_return74$'):]+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+b
old_adapter=before('0074_sales_return_source_adapter.sql').split('$source74$')[1]
old_planner=before('0074_sales_return_planner.sql').split('$returncore74$')[1]
new_planner=read('0074_sales_return_planner.sql').split('$returncore74$')[1]
# Full source helper prefixes must be unchanged; only proof52 is updated here.
assert before('0074_sales_return_write.sql').split('DO $bridge_return74$')[0]==read('0074_sales_return_write.sql').split('DO $bridge_return74$')[0]
oldpin=(Q/'HISTORY74-BEFORE-NATIVE-LOT-PIN-DELTA.sql').read_text();newpin=(Q/'UNBILLED74-NATIVE-LOT-PIN-DELTA.sql').read_text()
fragments={'history':read('0074_sales_return_history.sql'),'source_adapter':read('0074_sales_return_source_adapter.sql'),'correction':read('0074_sales_return_correction.sql'),'write_delta':changed_bridge(before('0074_sales_return_write.sql'),read('0074_sales_return_write.sql')),'entry_delta':changed_bridge(before('0074_sales_return_entry.sql'),read('0074_sales_return_entry.sql')),'lot_catalogue_delta':changed_bridge(oldpin,newpin)}
pins={n:hashlib.sha256(s.encode()).hexdigest()for n,s in fragments.items()};pins['planner_new_body']=hashlib.sha256(new_planner.encode()).hexdigest()
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin);out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-history-install.json');assert not out.exists()
r=dict(status='INTENT_EXACT_HISTORY_FIXTURE_DELTA',pins=p['pins'],financial_write=False,full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def facts(c):
 rows={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  values=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();rows[name]=hashlib.sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()
 return dict(tables=rows,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
def replace_planner(c):
 sig='lajur._snapshot_retur_inti74(uuid,uuid,uuid,jsonb,bigint,uuid,bigint,uuid,text)'
 definition,body,attrs,owner,language=c.execute('SELECT pg_get_functiondef(q.oid),q.prosrc,to_jsonb(q)-\'prosrc\',pg_get_userbyid(q.proowner),l.lanname FROM pg_proc q JOIN pg_language l ON l.oid=q.prolang WHERE q.oid=to_regprocedure(%s)',(sig,)).fetchone()
 assert body==p['old_planner']and owner=='lajur_pilot_owner'and language=='plpgsql'and attrs['prosecdef']is False and attrs['proconfig']==['search_path=pg_catalog']and attrs['provolatile']=='v'
 assert definition.count(body)==1;c.execute(definition.replace(body,p['new_planner']))
 assert c.execute('SELECT to_jsonb(q)-\'prosrc\'FROM pg_proc q WHERE oid=to_regprocedure(%s)',(sig,)).fetchone()[0]==attrs
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
  c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);before=facts(c);c.execute('ROLLBACK');r['before']=before;save()
  def apply():
   c.execute(p['fragments']['history'])
   old=c.execute("SELECT prosrc,prosecdef,provolatile,proconfig,pg_get_userbyid(proowner)FROM pg_proc WHERE oid='lajur._dasar_retur_pengiriman74(uuid,uuid,jsonb,bigint,uuid,uuid)'::regprocedure").fetchone()
   assert old==(p['old_adapter'],False,'s',['search_path=pg_catalog'],'lajur_pilot_owner')
   c.execute('DROP FUNCTION lajur._dasar_retur_pengiriman74(uuid,uuid,jsonb,bigint,uuid,uuid)')
   c.execute(p['fragments']['source_adapter']);replace_planner(c)
   for name in ('correction','write_delta','entry_delta','lot_catalogue_delta'):c.execute(p['fragments'][name])
   c.execute('SET LOCAL ROLE postgres')
   assert c.execute("SELECT count(*),min(pronargdefaults)FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname='_dasar_retur_pengiriman74'").fetchone()==(1,1)
   assert c.execute("SELECT to_regprocedure('lajur._dasar_retur_pengiriman74(uuid,uuid,jsonb,bigint,uuid,uuid)')IS NULL").fetchone()==(True,)
  with c.transaction(force_rollback=True):apply()
  c.execute('BEGIN READ ONLY');assert facts(c)==before;c.execute('ROLLBACK');r['rollback_exact']=True;save()
  r['status']='BEFORE_SOLE_HISTORY_SOURCE_COMMIT';save()
  with c.transaction():apply()
  c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before['tables']==after['tables']and before['sequences']==after['sequences'];r['after']=after
  r.update(status='PASS_EXACT_HISTORY_SOURCE_FIXTURE_ONLY_PIN_HOLD',all_business_rows_sequences_unchanged=True,only_seven_argument_adapter_exists=True,pins_not_accepted=True);save();print(json.dumps(r,default=str))
except BaseException as e:r.update(status='FAIL_STOP_HISTORY_FIXTURE_DELTA',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_EXACT_HISTORY_SOURCE_FIXTURE_DELTA',operation=m['operation'],pins=pins),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(fragments=fragments,pins=pins,old_adapter=old_adapter,old_planner=old_planner,new_planner=new_planner)),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 readout=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-history-install.json'],capture_output=True,text=True,timeout=15);r=json.loads(readout.stdout)if readout.returncode==0 else dict(status='FAIL_STOP_READBACK_UNAVAILABLE',error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('before','after')}))
if r['status']=='PASS_EXACT_HISTORY_SOURCE_FIXTURE_ONLY_PIN_HOLD':m.update(status='ACTIVE_UNBILLED74_HISTORY_PIN_HOLD',history_source_receipt=o.name,history_source_pins=pins);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
