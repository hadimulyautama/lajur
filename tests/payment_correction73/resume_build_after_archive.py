"""One exact build after cold-archive memory release; capped below VM headroom."""
from pathlib import Path
import json,subprocess,hashlib
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';base=json.loads((F/'RUST73-CACHED-9676adc22428.json').read_text());archive=json.loads((F/'COMPLETED-CAPACITY-COLD-ARCHIVE.json').read_text());assert archive['status']=='PASS_THREE_COMPLETED_FIXTURES_COLD_ARCHIVED_MEMORY_RELEASED'
D=['/usr/local/bin/docker','--context','desktop-linux'];cid=base['container'];completed=json.loads((F/'OLD-FIXTURE-CLEANUP.json').read_text());assert len([x for x in completed['results']if x['status']=='PASS_COMPLETED_FIXTURE_REMOVED'])==4
assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in base['pins'].items())
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert not meta['State']['Running']and meta['State']['OOMKilled']
mem=subprocess.check_output(D+['exec','541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5','cat','/proc/meminfo']).decode();available=int(next(x for x in mem.splitlines()if x.startswith('MemAvailable:')).split()[1])*1024
assert available>2*1024**3+256*1024**2,'Need safe build headroom; no global resource change'
out=F/'RUST73-AFTER-COLD-ARCHIVE.json';log=out.with_suffix('.log');assert not out.exists()
r=dict(status='INTENT_EXACT_BUILD_AFTER_ARCHIVE',container=cid,source_sha=base['source_sha'],pins=base['pins'],available_before=available,memory=2*1024**3,network='none',full_ci=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();subprocess.run(D+['update','--memory','2g','--memory-swap','2g',cid],check=True,capture_output=True)
with log.open('xb')as stream:
 p=subprocess.Popen(D+['start','-a',cid],stdout=stream,stderr=subprocess.STDOUT);r.update(status='BUILD_RUNNING',pid=p.pid);save();code=p.wait()
r.update(status='PASS_CACHED_LINUX_ARM_BUILD'if code==0 else'FAIL_BUILD_RECONCILE',exit_code=code,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest());save();print(json.dumps({k:v for k,v in r.items()if k!='pins'}));print(log.read_text()[-1600:]);raise SystemExit(code)
