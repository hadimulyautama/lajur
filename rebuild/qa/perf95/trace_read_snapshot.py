"""Bounded component ABBA on owned tiny PG18.7 fixture, not a load/scale benchmark."""
from pathlib import Path
import argparse,hashlib,io,json,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[3];Q=ROOT/'docs/audit-performa/20261211';BASE='3aacba514d5daec688f157c925e06a3ee86ba300'
p=argparse.ArgumentParser();p.add_argument('--samples',type=int,default=5);args=p.parse_args();assert 1<=args.samples<=25
manifest=json.loads((ROOT/'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95snapshot2.json').read_text());cid=manifest['container'];d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==manifest['operation']and meta['HostConfig']['NetworkMode']=='none'
archive=io.BytesIO();pins={}
with tarfile.open(fileobj=archive,mode='w')as tar:
 for variant in ['baseline','candidate']:
  for file in sorted((ROOT/'rebuild/app').glob('*.py')):
   if variant=='baseline' and file.name=='read_snapshot95.py':continue
   raw=subprocess.check_output(['git','show',BASE+':rebuild/app/'+file.name],cwd=ROOT)if variant=='baseline'else file.read_bytes();name=variant+'/app/'+file.name;pins[name]=hashlib.sha256(raw).hexdigest();info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.uid=info.gid=999;tar.addfile(info,io.BytesIO(raw))
subprocess.run(d+['exec','-u','postgres',cid,'mkdir','-p','/var/lib/postgresql/perf95snapshot'],check=True,capture_output=True)
subprocess.run(d+['exec','-i','-u','postgres',cid,'tar','-C','/var/lib/postgresql/perf95snapshot','-xf','-'],input=archive.getvalue(),check=True,capture_output=True)
child=r'''import sys,json,time,hashlib,resource
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/perf95snapshot/'+sys.argv[1]]
import psycopg
from app import aset_gate62 as asset,financial_startup74 as schema
secrets=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
class Trace:
 def __init__(self,c):self.c=c;self.calls=[]
 def execute(self,q,p=None,**kw):
  start=time.perf_counter();result=self.c.execute(q,p,**kw);self.calls.append({'sql_sha256':hashlib.sha256(q.encode()).hexdigest(),'ms':(time.perf_counter()-start)*1000});return result
 def __getattr__(self,name):return getattr(self.c,name)
 def __enter__(self):return self
 def __exit__(self,*args):return None
rows=[]
for role in ['lajur_pilot_a','lajur_pilot_b']:
 for index in range(int(sys.argv[2])):
  start=time.perf_counter()
  with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=secrets['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,options='-c statement_timeout=12000')as c:
   connected=time.perf_counter();c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert who[0]==who[1]==role and c.pgconn.ssl_in_use
   traced=Trace(c);run=time.perf_counter()
   if sys.argv[1]=='candidate':
    from app.read_snapshot95 import ReadSnapshot
    with ReadSnapshot(traced) as snapshot:
     assert asset.ready(snapshot);assert asset.contract(snapshot)is schema
   else:
    assert asset.ready(traced);assert asset.contract(traced)is schema
   elapsed=(time.perf_counter()-run)*1000
   assert c.execute(schema.REGISTRY).fetchone()==(schema.MIGRATION_SHA,)
   row=dict(role=role,index=index,company=who[2],connect_ms=(connected-start)*1000,ready_ms=elapsed,query_ms=sum(x['ms']for x in traced.calls),queries=len(traced.calls),calls=traced.calls)
  row['total_ms']=(time.perf_counter()-start)*1000;rows.append(row)
print(json.dumps(dict(variant=sys.argv[1],rows=rows,maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))
'''
result={'status':'RUNNING_BOUNDED_COMPONENT_ABBA','baseline':BASE,'candidate_file_sha256':pins['candidate/app/read_snapshot95.py'],'source_pins':pins,'operation':manifest['operation'],'container':cid,'samples_per_role_per_block':args.samples,'scale':'existing tiny synthetic source; no 100k/1m/10m claim','cold_cache':False,'fresh_tls_connection_per_sample':True,'limits':{'memory':500000000,'cpus':.5},'blocks':[],'beta_touched':False};out=Q/'phase95/READSNAPSHOT95-NATIVE-ABBA.json';assert not out.exists(),'Read previous profile instead of repeating';out.write_text(json.dumps(result,indent=2)+'\n')
for i,variant in enumerate(['baseline','candidate','candidate','baseline']):
 x=subprocess.run(d+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child,variant,str(args.samples)],capture_output=True,timeout=110);assert x.returncode==0,x.stderr.decode()[-1500:];block=json.loads(x.stdout);block['order']=i;result['blocks'].append(block);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'block':i,'variant':variant,'n':len(block['rows']),'queries':sorted(set(r['queries']for r in block['rows']))}),flush=True)
result['status']='PASS_NATIVE_READ_ONLY_COMPONENT_ABBA';out.write_text(json.dumps(result,indent=2)+'\n')
