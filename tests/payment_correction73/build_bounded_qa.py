"""Memory-bounded unoptimised app build for native HTTP/browser QA only.
Dependencies retain their pinned cached release build. Repository Cargo files,
Dockerfile and production release profile stay unchanged. Production release
build remains a mandatory separate gate; this binary is never a deploy artifact.
"""
from pathlib import Path
import json,subprocess,hashlib,os
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';base=json.loads((F/'RUST73-CACHED-9676adc22428.json').read_text());D=['/usr/local/bin/docker','--context','desktop-linux'];out=F/'RUST73-BOUNDED-QA.json';log=out.with_suffix('.log');assert not out.exists()
assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in base['pins'].items())
mem=subprocess.check_output(D+['exec','541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5','cat','/proc/meminfo']).decode();available=int(next(x for x in mem.splitlines()if x.startswith('MemAvailable:')).split()[1])*1024
assert available>896*1024**2,'Need 768MiB compiler cap +128MiB VM reserve'
name='lajur-qa73-bounded-'+base['source_sha'][:12]
r=dict(status='INTENT_BOUNDED_QA_BUILD',source_sha=base['source_sha'],pins=base['pins'],container_name=name,network='none',available_before=available,memory=768*1024**2,profile='QA ONLY: app opt-level0/codegen256; cached deps release',deploy_artifact=False,production_release_build='PENDING',full_ci=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();q=subprocess.run(D+['create','--name',name,'--label','lajur.owner=root','--label','lajur.fixture=synthetic','--label','lajur.task=correction73','--network','none','--platform','linux/arm64','--cpus','1','--memory','768m','--memory-swap','768m','--pids-limit','256',base['base_image'],'sh','-c',"printf '\\n[profile.release.package.lajur-api]\\nopt-level = 0\\ncodegen-units = 256\\n' >> Cargo.toml; CARGO_BUILD_JOBS=1 cargo build --offline --release --locked --features runtime --bin lajur-api"],capture_output=True,text=True,timeout=10)
r.update(create_exit=q.returncode,container=q.stdout.strip());save();assert q.returncode==0,q.stderr
subprocess.run(D+['cp',str(ROOT/'backend/src')+'/.',name+':/build/backend/src/'],check=True,capture_output=True)
with log.open('xb')as stream:
 p=subprocess.Popen(D+['start','-a',name],stdout=stream,stderr=subprocess.STDOUT);r.update(status='QA_BUILD_RUNNING',pid=p.pid);save();code=p.wait()
r.update(status='PASS_BOUNDED_QA_RUNTIME_BUILD'if code==0 else'FAIL_BOUNDED_QA_BUILD',exit_code=code,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest());save();print(json.dumps({k:v for k,v in r.items()if k!='pins'}));print(log.read_text()[-1600:]);raise SystemExit(code)
