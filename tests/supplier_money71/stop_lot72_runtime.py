"""Stop the exact owned lot72 supervisor; never signals an unrecorded process."""
import json,subprocess,sys
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';tag=sys.argv[1];assert tag in('READ_FIX','NUMERIC_FIX','RESUME_CLOCK','FINAL')
out=F/('HTTP-LOT72-STOP-'+tag+'.json');assert not out.exists(),'Reconcile recorded stop'
old=json.loads((F/'HTTP-RUNTIME-LOT72-START.json').read_text());assert old['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and old['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
s=dict(status='INTENT_STOP_EXACT_LOT72_RUNTIME',pids=[old['pid']]+[x['pid']for x in old['children']],source_sha256=old['source_sha256'],container=old['container'])
out.write_text(json.dumps(s,indent=2)+'\n')
code="""import json,os,signal,sys,time
from pathlib import Path
p=json.load(sys.stdin);assert '/app/start.py'in(Path('/proc/'+str(p['pid']))/'cmdline').read_bytes().decode().split(chr(0))
os.kill(p['pid'],signal.SIGTERM);deadline=time.monotonic()+15
while time.monotonic()<deadline:
 states=[]
 for pid in[p['pid']]+[x['pid']for x in p['children']]:
  f=Path('/proc/'+str(pid)+'/status');states.append('gone'if not f.exists()else next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1])
 if all(x in('gone','Z')for x in states):print(json.dumps(dict(status='PASS_EXACT_OWNED_LOT72_STOP',states=states)));break
 time.sleep(.1)
else:raise RuntimeError('Still draining; inspect without repeat')
"""
r=subprocess.run(DOCKER+['exec','-i',old['container'],'/usr/local/bin/python','-B','-c',code],input=json.dumps(old).encode(),capture_output=True,timeout=20)
s.update(status='PASS_EXACT_OWNED_LOT72_STOP'if r.returncode==0 else'STOP_UNCONFIRMED',exit_code=r.returncode,result=json.loads(r.stdout)if r.stdout else None)
out.write_text(json.dumps(s,indent=2)+'\n');print(json.dumps(s));raise SystemExit(r.returncode)
