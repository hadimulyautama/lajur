"""Resume confirmed OOM build only; same owned container/source, no business IO."""
from pathlib import Path
import subprocess,json,hashlib
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';items=list(F.glob('RUST73-CACHED-*.json'));assert len(items)==1
base=json.loads(items[0].read_text());assert base['status']=='FAIL_BUILD_RECONCILE'
out=items[0].with_name(items[0].stem+'-memory2g.json');log=out.with_suffix('.log');assert not out.exists()
D=['/usr/local/bin/docker','--context','desktop-linux'];cid=base['container'];meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0]
assert meta['State']['OOMKilled']and not meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'and meta['HostConfig']['Memory']==1073741824
assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in base['pins'].items())
r=dict(status='INTENT_RESUME_CONFIRMED_OOM',container=cid,source_sha=base['source_sha'],pins=base['pins'],prior_receipt=items[0].name,memory=2147483648,network='none',full_ci=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();subprocess.run(D+['update','--memory','2g','--memory-swap','2g',cid],check=True,capture_output=True)
with log.open('xb')as stream:
 p=subprocess.Popen(D+['start','-a',cid],stdout=stream,stderr=subprocess.STDOUT);r.update(status='BUILD_RUNNING',pid=p.pid);save();code=p.wait()
r.update(status='PASS_CACHED_LINUX_ARM_BUILD'if code==0 else'FAIL_BUILD_RECONCILE',exit_code=code,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest());save();print(json.dumps({k:v for k,v in r.items()if k!='pins'}));print(log.read_text()[-1600:]);raise SystemExit(code)
