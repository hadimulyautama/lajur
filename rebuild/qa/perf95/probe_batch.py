"""Five genuine fixture roles; compare every original expected value in one statement."""
from pathlib import Path
import json
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'rebuild'), str(Path(__file__).parent)]
from app import financial_startup74
from metadata_batch_prototype import compile_batch
checks = tuple(financial_startup74.catalogue_checks())
query, params = compile_batch(checks)
manifest = json.loads((ROOT / 'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95small.json').read_text())
docker = ['/usr/local/bin/docker', '--context', 'desktop-linux']
container = manifest['container']
meta = json.loads(subprocess.check_output(docker + ['inspect', container]))[0]
assert meta['Config']['Labels']['lajur.operation'] == manifest['operation'] and meta['HostConfig']['NetworkMode'] == 'none'
child = r'''import json,sys,time
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
payload=json.load(sys.stdin)
auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
roles=['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']+sorted(x for x in auth['db_passwords']if x.startswith('lajur_sistem_'))
results=[]
for role in roles:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,options='-c statement_timeout=15000')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  c.execute('SET LOCAL jit=off')
  started=time.perf_counter()
  row=c.execute(payload['sql'],payload['params']).fetchone()
  elapsed=(time.perf_counter()-started)*1000
  expected=payload['expected']
  mismatch=[i for i,(value,want)in enumerate(zip(row,expected))if type(value)is not type(want)or value!=want]
  assert len(row)==len(expected)and not mismatch,dict(role=role,mismatch=mismatch)
  results.append(dict(role=role,checks=len(row),all_types_and_values_equal=True,ms=elapsed,tls=c.pgconn.ssl_in_use))
print(json.dumps(results))
'''
output = ROOT / 'docs/audit-performa/20261211/phase95/BATCH-FIRST-PROBE.json'
assert not output.exists(), 'Read existing profile before repeating'
payload = dict(sql=query, params=params, expected=[expected for sql, values, expected in checks])
result = subprocess.run(docker + ['exec', '-i', '-u', 'postgres', container, '/usr/local/bin/python', '-B', '-c', child], input=json.dumps(payload).encode(), capture_output=True, timeout=100)
output.with_suffix('.stderr.log').write_bytes(result.stderr)
if result.returncode:
    output.write_text(json.dumps({'status': 'PROTOTYPE_FAILED_NOT_APPLIED', 'exit': result.returncode}, indent=2))
    print(result.stderr.decode()[-2200:])
    raise SystemExit(result.returncode)
rows = json.loads(result.stdout)
output.write_text(json.dumps({'status': 'PASS_ALL69_VALUES_AND_TYPES_FIVE_ROLES', 'prototype_only': True, 'runtime_changed': False, 'schema': 74, 'sql_bytes': len(query), 'jit': 'off in fixture transaction only', 'rows': rows}, indent=2) + '\n')
print(json.dumps(rows))
