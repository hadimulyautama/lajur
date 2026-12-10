"""Stop only the exact recorded fixture supervisor; no blind signal repeats."""
import json,subprocess,sys
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';tag=sys.argv[1];assert tag in('WIB','FINAL','LOT72');out=F/('HTTP-RUNTIME-STOP-'+tag+'.json');assert not out.exists(),'Read existing stop receipt'
r=json.loads((F/'HTTP-RUNTIME-START.json').read_text());assert r['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING';s=dict(status='STOP_OWNED_FIXTURE_INTENT',container=r['container'],pids=[r['pid']]+[x['pid']for x in r['children']],source_sha256=r['source_sha256'],reason=tag)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save();code="""import os,json,sys,signal,time
from pathlib import Path
r=json.load(sys.stdin);p=Path('/proc/'+str(r['pid']));a=(p/'cmdline').read_bytes().decode().split(chr(0));assert '/app/start.py'in a
os.kill(r['pid'],signal.SIGTERM);deadline=time.monotonic()+15
while time.monotonic()<deadline:
 states=[]
 for pid in[r['pid']]+[x['pid']for x in r['children']]:
  p=Path('/proc/'+str(pid)+'/status');states.append('gone'if not p.exists()else next(x for x in p.read_text().splitlines()if x.startswith('State:')).split()[1])
 if all(x in('gone','Z')for x in states):print(json.dumps(dict(status='PASS_OWNED_FIXTURE_STOPPED',states=states)));break
 time.sleep(.1)
else:raise RuntimeError('Still draining; inspect before any repeat')
"""
x=subprocess.run(DOCKER+['exec','-i',r['container'],'/usr/local/bin/python','-B','-c',code],input=json.dumps(r).encode(),capture_output=True,timeout=20);s.update(result=json.loads(x.stdout)if x.stdout else None,exit_code=x.returncode,status='PASS_OWNED_FIXTURE_STOPPED'if x.returncode==0 else'STOP_UNCONFIRMED');save();print(json.dumps(s));assert x.returncode==0
