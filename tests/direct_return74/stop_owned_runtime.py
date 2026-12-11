"""Drain exact owned fixture web/Rust after independent browsers have closed."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';r=json.loads((Q/'HTTP74-RUNTIME-PRESENTATION3.json').read_text());assert r['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING';qa=json.loads((Q/'browser/ASSET74-PRESENTATION3-P2-READONLY.json').read_text());assert qa['status'].startswith('PASS_');o=Q/'HTTP74-RUNTIME-DRAIN.json';assert not o.exists();m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());assert m['container']==r['container'];d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',r['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none';o.write_text(json.dumps(dict(status='INTENT_DRAIN_OWNED_RUNTIME',container=r['container'],pid=r['pid'],full_ci=False,beta_touched=False),indent=2)+'\n')
child='''from pathlib import Path
import hashlib,json,sys,os,signal,time
r=json.loads(sys.stdin.read());assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in r['source_manifest'].items())
pid=r['pid'];p=Path('/proc')/str(pid);args=(p/'cmdline').read_bytes().decode().split(chr(0));assert '/app/start.py'in args and os.getpgid(pid)==pid
assert next(x for x in(p/'status').read_text().splitlines()if x.startswith('Uid:')).split()[1:]==['65532']*4
os.killpg(pid,signal.SIGTERM);deadline=time.monotonic()+55
while time.monotonic()<deadline:
 alive=[]
 for n in [pid]+[x['pid']for x in r['children']]:
  q=Path('/proc')/str(n)
  if(q/'status').exists()and next(x for x in(q/'status').read_text().splitlines()if x.startswith('State:')).split()[1]!='Z':alive.append(n)
 if not alive:break
 time.sleep(.1)
assert not alive;print(json.dumps(dict(status='PASS_EXACT_OWNED_RUNTIME_DRAINED',container=r['container'],stopped_pids=[pid]+[x['pid']for x in r['children']],full_ci=False,beta_touched=False)))
''';x=subprocess.run(d+['exec','-i',r['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(r).encode(),capture_output=True,text=False,timeout=60)
if x.returncode:raise RuntimeError('Drain outcome needs reconciliation: '+x.stderr.decode()[-1200:])
v=json.loads(x.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v))
