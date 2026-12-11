"""API1 source-map rehearsal only. Pin constants require independent review.
No grant, checker bypass, financial write or Beta installer is involved.
"""
from pathlib import Path
import hashlib,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());assert m['status']=='ACTIVE_API74_PRIVATE_DDL_PIN_HOLD';o=Q/'API74-LOT-MAP-DRAFT.json';assert not o.exists()
cleanup=json.loads((Q/'UNBILLED74-SQL-CLEANUP.json').read_text());archive=Path(cleanup['archive']);assert hashlib.sha256(archive.read_bytes()).hexdigest()=='a2081c267621bd471d940c6c17cc0384fbc83dd7d98ae6a0c8e864b05c1cc020'
with tarfile.open(archive)as tf:old=tf.extractfile('evidence/UNBILLED74-NATIVE-LOT-PIN-DELTA.sql').read().decode()
prior,=json.loads(old.split('$payload_return74$')[1]);a,p,b=(Q/'API74-NATIVE-LOT-PIN-CANDIDATE.sql').read_text().split('$payload_return74$');r,=json.loads(p);assert prior['semantic_attributes']==r['semantic_attributes'];r.update(old=prior['new'],old_sha256=hashlib.sha256(prior['new'].encode()).hexdigest());delta=a+'$payload_return74$'+json.dumps([r],ensure_ascii=False)+'$payload_return74$'+b
f=Q/'API74-LOT-CATALOGUE-DELTA.sql';assert not f.exists();f.write_text(delta)
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin)
def facts(c):
 tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 c.execute('BEGIN READ ONLY');before=facts(c);old=c.execute('SELECT lajur._pin_instalasi_lot72()').fetchone()[0];pin=c.execute("SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-'prosrc'FROM pg_proc p WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone();c.execute('ROLLBACK')
 with c.transaction(force_rollback=True):
  c.execute(p['delta']);c.execute('SET LOCAL ROLE postgres')
  body=c.execute("SELECT prosrc FROM pg_proc WHERE oid='lajur._pin_sumber_lot72(text)'::regprocedure").fetchone()[0]
  pins=dict(c.execute("SELECT m,lajur._pin_sumber_lot72(m)FROM unnest(ARRAY['opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return'])m").fetchall());pins['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0]
  assert all(pins[k]==old[k]for k in pins if k not in('sales_return','_shared'))
 c.execute('BEGIN READ ONLY');assert facts(c)==before;c.execute('ROLLBACK')
 print(json.dumps(dict(status='DRAFT_API1_MAP_REHEARSED_NOT_REVIEWED_NOT_APPLIED',pins=pins,old_pins=old,source_body_sha256=hashlib.sha256(body.encode()).hexdigest(),installed_pin_function=dict(body=pin[0],body_sha256=hashlib.sha256(pin[0].encode()).hexdigest(),definition=pin[1],attrs=pin[2]),rollback_exact=True,eight_other_module_pins_unchanged=True,financial_write=False,full_ci=False,beta_release_approved=False)))
'''
o.write_text(json.dumps(dict(status='INTENT_API1_CATALOGUE_REHEARSAL',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(delta=delta)),capture_output=True,text=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
r=json.loads(x.stdout)if x.returncode==0 else dict(status='FAIL_STOP_API1_MAP_REHEARSAL',error=x.stderr[-2200:]);r.update(operation=m['operation'],fixture_delta_sha256=hashlib.sha256(delta.encode()).hexdigest());o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='installed_pin_function'}));raise SystemExit(x.returncode)
