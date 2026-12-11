"""Bounded metadata formation/serialization/hash attribution. Synthetic fixture only."""
from pathlib import Path
import json,subprocess,sys,hashlib
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'rebuild'))
from app import financial_startup74 as f
m=json.loads((ROOT/'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95trace1.json').read_text())
docker=['/usr/local/bin/docker','--context','desktop-linux']
meta=json.loads(subprocess.check_output(docker+['inspect',m['container']]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
q=f.CATALOG
suffix="SELECT encode(sha256(convert_to(body::text,'UTF8')),'hex') FROM metadata"
assert q.endswith(suffix)
prefix=q[:-len(suffix)]
queries={'json':prefix+'SELECT body FROM metadata','text':prefix+'SELECT body::text FROM metadata','hash':q}
child=r'''import sys,json,time,statistics
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin);a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());rows=[];conns=[]
for role in ['lajur_pilot_a','lajur_pilot_b']:
 start=time.perf_counter()
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',options='-c statement_timeout=12000') as c:
  conns.append(dict(role=role,connect_ms=(time.perf_counter()-start)*1000,tls=c.pgconn.ssl_in_use))
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  tenant=c.execute('SELECT perusahaan_id::text FROM lajur.konteks()').fetchone()[0]
  for block,order in enumerate([['json','text','hash'],['hash','text','json'],['hash','text','json'],['json','text','hash']]):
   for mode in order:
    plan=c.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+p['queries'][mode]).fetchone()[0][0]
    rows.append(dict(role=role,tenant=tenant,block=block,mode=mode,planning_ms=plan['Planning Time'],execution_ms=plan['Execution Time'],shared_hits=plan['Plan']['Shared Hit Blocks'],temp_read_blocks=plan['Plan']['Temp Read Blocks'],temp_written_blocks=plan['Plan']['Temp Written Blocks'],jit=plan.get('JIT')))
  assert c.execute(p['queries']['hash']).fetchone()==(p['expected'],)
  size=c.execute(p['queries']['json'].replace('SELECT body FROM metadata','SELECT octet_length(body::text) FROM metadata')).fetchone()[0]
  conns[-1]['metadata_json_text_bytes']=size
print(json.dumps(dict(connections=conns,rows=rows,expected_catalogue_equal=True)))
'''
out=ROOT/'docs/audit-performa/20261211/phase95/HASH-COST-ATTRIBUTION.json'
assert not out.exists()
r=subprocess.run(docker+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(queries=queries,expected=f.EXPECTED)).encode(),capture_output=True,timeout=90)
out.with_suffix('.stderr.log').write_bytes(r.stderr)
assert r.returncode==0,r.stderr.decode()[-1500:]
result=json.loads(r.stdout)
result.update(status='VERIFIED_BOUNDED_COMPONENT_ONLY',baseline='3aacba514d5daec688f157c925e06a3ee86ba300',query_sha256=hashlib.sha256(q.encode()).hexdigest(),schema=74,cold_cache=False,jit_default_preserved=True,beta_touched=False,samples_per_mode=8,limits=dict(cpus=.5,memory=500000000),not_http=True)
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(dict(status=result['status'],rows=len(result['rows']),connections=result['connections'])))
