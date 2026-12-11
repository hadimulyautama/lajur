"""Compare baseline and prototype under the same genuine fixture role and defaults."""
from pathlib import Path
import json, subprocess, sys
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'rebuild'), str(Path(__file__).parent)]
from app import financial_startup74
from trigger_lookup_prototype import rewrite
checks = tuple(financial_startup74.catalogue_checks())
query, params = None, None
manifest = json.loads((ROOT / 'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95trace1.json').read_text())
docker = ['/usr/local/bin/docker', '--context', 'desktop-linux']
container = manifest['container']
meta = json.loads(subprocess.check_output(docker + ['inspect', container]))[0]
assert meta['Config']['Labels']['lajur.operation'] == manifest['operation']
assert meta['HostConfig']['NetworkMode'] == 'none'
child = r'''import json,sys,time
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
p=json.load(sys.stdin)
auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
roles=['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']+sorted(x for x in auth['db_passwords'] if x.startswith('lajur_sistem_'))
for role in roles:
 results={}
 for variant in ['baseline','batch']:
  with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,options='-c statement_timeout=15000') as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
   started=time.perf_counter()
   try:
    if variant=='baseline':
     values=[c.execute(q,params).fetchone()[0] for q,params,want in p['checks']]
    else:
     values=[c.execute(q,params).fetchone()[0] for q,params,want in p['candidate']]
    expected=[want for q,params,want in p['checks']]
    mismatch=[i for i,(v,w) in enumerate(zip(values,expected)) if type(v)is not type(w) or v!=w]
    results[variant]=dict(status='PASS' if len(values)==len(expected) and not mismatch else 'MISMATCH',mismatch=mismatch,checks=len(values))
   except psycopg.Error as e:
    results[variant]=dict(status='SQL_ERROR',sqlstate=e.sqlstate,error_class=type(e).__name__)
   results[variant]['ms']=(time.perf_counter()-started)*1000
 print(json.dumps(dict(role=role,results=results)),flush=True)
'''
output=ROOT/'docs/audit-performa/20261211/phase95/TRIGGER-LOOKUP-ROLE-PARITY.json'
assert not output.exists(), 'Read existing evidence first'
payload=dict(sql=query,params=params,checks=checks,candidate=[(rewrite(q),params,e) for q,params,e in checks])
r=subprocess.run(docker+['exec','-i','-u','postgres',container,'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload).encode(),capture_output=True,timeout=160)
output.with_suffix('.stderr.log').write_bytes(r.stderr)
rows=[json.loads(line) for line in r.stdout.splitlines()]
output.write_text(json.dumps(dict(prototype_only=True,runtime_changed=False,default_jit_preserved=True,exit=r.returncode,rows=rows),indent=2)+'\n')
print(json.dumps(dict(exit=r.returncode,rows=rows)))
if r.returncode: raise SystemExit(r.returncode)
