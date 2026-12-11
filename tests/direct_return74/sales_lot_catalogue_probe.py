"""Observe the proposed fixture-only lot source catalogue under rollback.
This never trusts or applies the observed map. Independent review comes next.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-LOT-CATALOGUE-DRAFT.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='ACTIVE_UNBILLED74_CREATE_PIN_HOLD_NO_EVENT'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
p=Q/'UNBILLED74-NATIVE-LOT-PIN-DELTA.sql';raw=p.read_text();source_hash=hashlib.sha256(raw.encode()).hexdigest();assert source_hash=='c347deb9eeaad25e1a08ee8ea01d10e6fb146c9fb48b9628ae8c3a8c8caa75d6'
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
payload=json.load(sys.stdin)
def facts(c):
 tables={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall();tables[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 c.execute('BEGIN READ ONLY');before=facts(c)
 installed=c.execute("SELECT jsonb_build_object('signature',p.oid::regprocedure::text,'definition',pg_get_functiondef(p.oid),'body',p.prosrc,'body_sha256',encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),'attributes',to_jsonb(p)-'prosrc')FROM pg_proc p WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone()[0];c.execute('ROLLBACK')
 with c.transaction(force_rollback=True):
  c.execute(payload['source']);c.execute('SET LOCAL ROLE postgres')
  pins=dict(c.execute("SELECT m,lajur._pin_sumber_lot72(m)FROM unnest(ARRAY['opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return'])m").fetchall())
  pins['_shared']=c.execute('SELECT lajur._pin_bersama_lot72()').fetchone()[0]
 c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before==after
 assert len(pins)==10 and all(len(x)==64 and set(x)<=set('0123456789abcdef')and x!='0'*64 for x in pins.values())
print(json.dumps(dict(status='DRAFT_FIXTURE_LOT_MAP_NOT_REVIEWED_NOT_APPLIED',before=before,after=after,pins=pins,installed_pin_function=installed,all_business_rows_sequences_functions_unchanged=True,financial_write=False,full_ci=False,beta_touched=False),default=str))
'''
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(source=raw)),capture_output=True,text=True,timeout=80)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
assert x.returncode==0,x.stderr
r=json.loads(x.stdout);r.update(operation=m['operation'],fixture_delta_sha256=source_hash);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('before','after','installed_pin_function')}))
