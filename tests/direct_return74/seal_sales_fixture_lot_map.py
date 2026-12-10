"""Apply only the independently reviewed static map to this disposable fixture.
Never used by an application request, final74 assembler or Beta operator.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-FIXTURE-LOT-SEAL.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_CREATE_PIN_HOLD_NO_EVENT'
review=json.loads((Q/'UNBILLED74-LOT-CATALOGUE-DRAFT.json').read_text());assert review['status']=='DRAFT_FIXTURE_LOT_MAP_NOT_REVIEWED_NOT_APPLIED'and review['operation']==m['operation']
raw=(Q/'UNBILLED74-NATIVE-LOT-PIN-DELTA.sql').read_text();assert hashlib.sha256(raw.encode()).hexdigest()==review['fixture_delta_sha256']=='c347deb9eeaad25e1a08ee8ea01d10e6fb146c9fb48b9628ae8c3a8c8caa75d6'
assert review['installed_pin_function']['body_sha256'].startswith('782df7a8')
review_record=dict(status='INDEPENDENT_QA_REVIEW_ACCEPTED_FIXTURE_ONLY',reviewer='/root/qa_foundation92',scope='synthetic-unbilled1-preview-and-create-only',operation=m['operation'],delta_sha256=review['fixture_delta_sha256'],pins=review['pins'],beta_release_approved=False,final_full_package_requires_new_seal=True)
rp=Q/'PIN-UNBILLED74-FIXTURE-REVIEWED.json';assert not rp.exists();rp.write_text(json.dumps(review_record,indent=2)+'\n')
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin);out=Path('/var/lib/postgresql/return74-bootstrap/unbilled-fixture-lot-seal.json');assert not out.exists()
r=dict(status='INTENT_REVIEWED_FIXTURE_MAP_ONLY',scope='synthetic-unbilled1-preview-and-create-only',full_ci=False,beta_touched=False,financial_write=False,pins=p['review']['pins'])
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def facts(c):
 rows={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  values=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();rows[name]=hashlib.sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()
 return dict(tables=rows,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
def check_map(c):
 actual=dict(c.execute("SELECT m,lajur._pin_sumber_lot72(m)FROM unnest(ARRAY['opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return'])m").fetchall());actual['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0];assert actual==p['review']['pins']
 assert c.execute('SELECT lajur._pin_instalasi_lot72()').fetchone()[0]==actual
 c.execute('SELECT lajur._kontrak_lot72()')
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
  c.execute('BEGIN READ ONLY');before=facts(c)
  definition,body,attrs=c.execute("SELECT pg_get_functiondef(p.oid),p.prosrc,to_jsonb(p)-'prosrc'FROM pg_proc p WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone();c.execute('ROLLBACK')
  assert hashlib.sha256(body.encode()).hexdigest()==p['review']['installed_pin_function']['body_sha256']
  constant='\n SELECT '+sql.Literal(json.dumps(p['review']['pins'],sort_keys=True,separators=(',',':'))).as_string(c)+'::jsonb\n'
  assert definition.count(body)==1;replacement=definition.replace(body,constant)
  def apply():
   c.execute(p['delta']);c.execute(replacement);c.execute('SET LOCAL ROLE postgres');check_map(c)
   assert c.execute("SELECT to_jsonb(p)-'prosrc'FROM pg_proc p WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone()[0]==attrs
  with c.transaction(force_rollback=True):apply()
  c.execute('BEGIN READ ONLY');assert facts(c)==before;c.execute('ROLLBACK');r['rollback_exact']=True;save()
  r['status']='BEFORE_SOLE_FIXTURE_CONSTANT_MAP_COMMIT';save()
  with c.transaction():apply()
  c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before['tables']==after['tables']and before['sequences']==after['sequences']
  r.update(status='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY',all_business_rows_sequences_unchanged=True,old_pin_body_sha256=hashlib.sha256(body.encode()).hexdigest(),constant_body_sha256=hashlib.sha256(constant.encode()).hexdigest(),pin_attributes_acl_unchanged=True);save();print(json.dumps(r))
except BaseException as e:r.update(status='FAIL_STOP_FIXTURE_MAP_SEAL',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_FIXTURE_ONLY_LOT_SEAL',operation=m['operation'],review_sha256=hashlib.sha256(rp.read_bytes()).hexdigest()),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(delta=raw,review=review)),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);assert x.returncode==0,x.stderr
r=json.loads(x.stdout);r.update(operation=m['operation'],review_sha256=hashlib.sha256(rp.read_bytes()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
m.update(status='ACTIVE_UNBILLED74_REVIEWED_FIXTURE_MAP_READY_NO_RETURN',fixture_lot_seal=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
