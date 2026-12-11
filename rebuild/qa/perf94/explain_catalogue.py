"""EXPLAIN ANALYZE only inside the manifest-owned disposable synthetic fixture."""
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'rebuild'))
from app import financial_startup74 as f,lot_startup72 as lot,supplier_money_startup71 as money
m=json.loads((ROOT/'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf94small.json').read_text());d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];v=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert v['Config']['Labels']['lajur.operation']==m['operation']and v['HostConfig']['NetworkMode']=='none'
child=r'''import sys,json,time
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());out=[]
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)as c:
 for name,query,expected in p:
  for mode in ['on','off']:
   with c.transaction():
    c.execute('SET TRANSACTION READ ONLY');c.execute('SET LOCAL jit='+mode)
    plan=c.execute('EXPLAIN (ANALYZE,BUFFERS,SETTINGS,FORMAT JSON) '+query).fetchone()[0][0]
    assert c.execute(query).fetchone()==(expected,)
    out.append(dict(name=name,jit=mode,planning_ms=plan['Planning Time'],execution_ms=plan['Execution Time'],jit_details=plan.get('JIT'),plan=plan))
print(json.dumps(out))
'''
out=ROOT/'docs/audit-performa/20261211/EXPLAIN-CATALOGUE.json';assert not out.exists();rows=[['financial74',f.CATALOG,f.EXPECTED],['lot72',lot.CATALOG,f.PRIOR_AFTER[__import__('hashlib').sha256(lot.CATALOG.encode()).hexdigest()]],['supplier71',money.CATALOG,f.PRIOR_AFTER[__import__('hashlib').sha256(money.CATALOG.encode()).hexdigest()]]]
x=subprocess.run(d+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(rows).encode(),capture_output=True,timeout=80);assert x.returncode==0,x.stderr.decode()[-1200:];r=json.loads(x.stdout);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps([{k:v for k,v in row.items()if k!='plan'}for row in r]))
