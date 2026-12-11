"""Bounded five-concurrent-reader comparison with cgroup memory/CPU/OOM evidence."""
from pathlib import Path
import json,subprocess
ROOT=Path(__file__).resolve().parents[3];Q=ROOT/'docs/audit-performa/20261211/phase95'
m=json.loads((ROOT/'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95snapshot2.json').read_text());docker=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container']
meta=json.loads(subprocess.check_output(docker+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
out=Q/'READSNAPSHOT95-CONCURRENT5.json';assert not out.exists()
child=r'''import sys,json,time,threading,concurrent.futures
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/perf95snapshot/'+sys.argv[1]]
import psycopg
from app import aset_gate62 as gate,financial_startup74 as schema
if sys.argv[1]=='candidate':from app.read_snapshot95 import ReadSnapshot
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def stats(name):
 p=Path('/sys/fs/cgroup/'+name)
 return {k:int(v)for k,v in(x.split()for x in p.read_text().splitlines())} if p.exists()else{}
def memory():return int(Path('/sys/fs/cgroup/memory.current').read_text())
stop=threading.Event();samples=[]
def monitor():
 while not stop.wait(.03):samples.append(memory())
before=stats('memory.events');cpu=stats('cpu.stat');thread=threading.Thread(target=monitor);thread.start();start=time.perf_counter();barrier=threading.Barrier(5)
def run(i):
 role='lajur_pilot_a' if i%2==0 else 'lajur_pilot_b';barrier.wait();started=time.perf_counter()
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',options='-c statement_timeout=15000')
 try:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  who=c.execute('SELECT session_user,current_user,perusahaan_id::text FROM lajur.konteks()').fetchone();assert who[0]==who[1]==role
  with (ReadSnapshot(c) if sys.argv[1]=='candidate' else c) as scoped:
   assert gate.ready(scoped);assert gate.contract(scoped)is schema
   assert scoped.execute('SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id::text<>%s',(who[2],)).fetchone()==(0,)
  return dict(role=role,company=who[2],ms=(time.perf_counter()-started)*1000,foreign_journals=0)
 finally:c.close()
rows=[];errors=[]
try:
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  futures=[pool.submit(run,i)for i in range(5)]
  for future in futures:
   try:rows.append(future.result())
   except Exception as e:errors.append(type(e).__name__)
finally:
 stop.set();thread.join()
after=stats('memory.events');cpu_after=stats('cpu.stat')
print(json.dumps(dict(variant=sys.argv[1],concurrency=5,success=len(rows),errors=errors,rows=rows,wall_ms=(time.perf_counter()-start)*1000,memory_current_sampled_peak_bytes=max(samples)if samples else memory(),memory_samples=len(samples),oom_kill_delta=after.get('oom_kill',0)-before.get('oom_kill',0),cpu_usage_usec=cpu_after.get('usage_usec',0)-cpu.get('usage_usec',0),memory_limit_bytes=int(Path('/sys/fs/cgroup/memory.max').read_text()),client_in_same_container=True)))
'''
result=dict(status='RUNNING',blocks=[],scope='5 concurrent read-only synthetic clients; not a scale/production benchmark',beta_touched=False,full_ci=False)
for variant in ['baseline','candidate']:
 p=subprocess.run(docker+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child,variant],capture_output=True,timeout=100)
 out.with_suffix('.'+variant+'.stderr.log').write_bytes(p.stderr);assert p.returncode==0,p.stderr.decode()[-1200:]
 block=json.loads(p.stdout);result['blocks'].append(block);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in block.items()if k!='rows'}),flush=True)
 assert block['success']==5 and not block['errors'] and block['oom_kill_delta']==0,block
result['status']='PASS_FIVE_CONCURRENT_READERS_NO_OOM';out.write_text(json.dumps(result,indent=2)+'\n')
