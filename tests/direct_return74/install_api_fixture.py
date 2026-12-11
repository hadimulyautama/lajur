"""Rehearse and install only the new private API adapter on a NEW synthetic lab.
No reseeding/replaying old transactions, grants, source DB or hosted access.
"""
from pathlib import Path
import hashlib,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-api1.json';m=json.loads(mp.read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
o=Q/'API74-INSTALL.json';assert not o.exists(),'Read receipt and reconcile; never repeat uncertain install'
cleanup=json.loads((Q/'UNBILLED74-SQL-CLEANUP.json').read_text());archive=Path(cleanup['archive']);assert hashlib.sha256(archive.read_bytes()).hexdigest()=='a2081c267621bd471d940c6c17cc0384fbc83dd7d98ae6a0c8e864b05c1cc020'
with tarfile.open(archive)as tf:old_entry=tf.extractfile('source/0074_sales_return_entry.sql').read().decode()
new_entry=(W/'backend/migrations/0074_sales_return_entry.sql').read_text();prior={r['signature']:r for r in json.loads(old_entry.split('$payload_return74$')[1])};a,body,b=new_entry.split('$payload_return74$');changes=[]
for r in json.loads(body):
 old=prior[r['signature']];assert old['semantic_attributes']==r['semantic_attributes'];changes.append(dict(r,old=old['new'],old_sha256=hashlib.sha256(old['new'].encode()).hexdigest()))
entry=a+'$payload_return74$'+json.dumps(changes,ensure_ascii=False)+'$payload_return74$'+b
names=['0074_sales_return_api_intent.sql','0074_sales_return_api_source.sql','0074_sales_return_api_read.sql','0074_sales_return_api_preview.sql']
fragments={n:(W/'backend/migrations'/n).read_text()for n in names};fragments['entry_delta']=entry;pins={n:hashlib.sha256(v.encode()).hexdigest()for n,v in fragments.items()}
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin);out=Path('/var/lib/postgresql/return74-bootstrap/api-install.json');assert not out.exists()
r=dict(status='INTENT_API_PRIVATE_DDL',pins=p['pins'],financial_write=False,full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def facts(c):
 tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0],registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0])
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
  c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);before=facts(c);c.execute('ROLLBACK');r['before']=before;save()
  def apply():
   for name,source in p['fragments'].items():r['current']=name;save();c.execute(source)
   c.execute('SET LOCAL ROLE postgres')
   assert c.execute("SELECT NOT EXISTS(SELECT FROM pg_proc f CROSS JOIN LATERAL aclexplode(coalesce(f.proacl,acldefault('f',f.proowner)))a WHERE f.pronamespace='lajur'::regnamespace AND f.proname LIKE '%retur_api74'AND a.grantee<>f.proowner)").fetchone()==(True,)
  with c.transaction(force_rollback=True):apply()
  c.execute('BEGIN READ ONLY');assert facts(c)==before;c.execute('ROLLBACK');r['rollback_exact']=True;save()
  r['status']='BEFORE_SOLE_API_PRIVATE_DDL_COMMIT';save()
  with c.transaction():apply()
  c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before['tables']==after['tables']and before['sequences']==after['sequences']and before['registry']==after['registry'];r['after']=after
  r.update(status='PASS_PRIVATE_API_DDL_FIXTURE_ONLY_LOT_PIN_HOLD',current=None,all_business_rows_sequences_registry_unchanged=True);save();print(json.dumps(r,default=str))
except BaseException as e:r.update(status='FAIL_STOP_API_PRIVATE_DDL',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_API_PRIVATE_DDL',operation=m['operation'],pins=pins),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(fragments=fragments,pins=pins)),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-install.json'],capture_output=True,text=True,timeout=10)
r=json.loads(read.stdout)if read.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1800:]);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after']}))
if r['status']=='PASS_PRIVATE_API_DDL_FIXTURE_ONLY_LOT_PIN_HOLD':m.update(status='ACTIVE_API74_PRIVATE_DDL_PIN_HOLD',api_install=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
