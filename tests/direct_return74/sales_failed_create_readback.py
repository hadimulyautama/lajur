"""Read the definite deferred-check rejection before any retry or pin change."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-FAILED-CREATE-READBACK.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_PREVIEW_ONLY'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
prior=json.loads(Path('/var/lib/postgresql/return74-bootstrap/unbilled-native-create.json').read_text())
assert prior['status']=='FAIL_STOP_READBACK_TYPED_CREATE'and prior['error_type']=='CheckViolation'and 'Pin sumber lot' in prior['error']and len(prior['intents'])==1
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 c.execute('BEGIN READ ONLY');tables={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall();tables[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 assert tables==prior['before']['tables']
 key=prior['command']['key'];doc=prior['command']['akar'];assert c.execute('SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id=%s OR akar_id=%s',(key,doc)).fetchone()==(0,)
 sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall()
 c.execute('ROLLBACK')
print(json.dumps(dict(status='PASS_DEFINITE_DEFERRED_REJECTION_ALL_BUSINESS_ROWS_ROLLED_BACK',request_id=key,document_id=doc,tables=len(tables),current_sequences=sequences,before_sequences=prior['before']['sequences'],no_ack_or_event=True,financial_retry=False,beta_touched=False,full_ci=False),default=str))
'''
x=subprocess.run(d+['exec','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=45);assert x.returncode==0,x.stderr
r=json.loads(x.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
m.update(status='ACTIVE_UNBILLED74_CREATE_PIN_HOLD_NO_EVENT',create_receipt='UNBILLED74-NATIVE-CREATE.json',rejection_readback=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
