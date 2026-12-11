"""Prove the known SQL rejection rolled back; never retry a financial command."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'API74-FAILED-CREATE-READBACK.json';assert not o.exists();m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());r=json.loads((Q/'API74-LIFECYCLE.json').read_text());assert r['status']=='STOP_RECONCILE_API_LIFECYCLE_NO_RETRY'and r['current']=='create'and r['error_type']=='CheckViolation'and list(r['steps'])==['create_preview'];intent,=r['intents'];cmd=intent['command']
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');tables={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
 assert tables==p['before']['tables']
 assert c.execute('SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id=%s OR akar_id=%s',(p['command']['request_id'],p['command']['document_id'])).fetchone()==(0,)
 sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall()
 print(json.dumps(dict(status='PASS_DEFINITE_API_CREATE_REJECTION_NO_EVENT_ALL_TABLES_ROLLED_BACK',all_business_rows_unchanged=True,event_count=0,sequences_before=p['before']['sequences'],sequences_after=sequences,sequence_gaps_kept=True,financial_retry=False,full_ci=False)))
'''
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(command=cmd,before=r['before'])),capture_output=True,text=True,timeout=60);assert x.returncode==0,x.stderr;r=json.loads(x.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
