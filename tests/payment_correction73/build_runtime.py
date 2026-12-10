from pathlib import Path
import json,hashlib,subprocess,datetime
w=Path(__file__).resolve().parents[2];q=w/'docs/qa/payment_correction73'
base=json.loads(Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/penerimaan-po/RUST-LINUX68-acd984116b2a.json').read_text())
assert base['status']=='PASS_LINUX_RUST_BUILD'
for name in ('backend/Cargo.toml','backend/Cargo.lock'):
 assert hashlib.sha256((w/name).read_bytes()).hexdigest()==base['pins'][name],name
paths=[w/'backend/Cargo.toml',w/'backend/Cargo.lock']+sorted((w/'backend/src').rglob('*.rs'))
pins={str(p.relative_to(w)):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths}
assert {n for n in base['pins']if n.startswith('backend/src/')}<=set(pins),'Removed files require clean source staging'
sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest();out=q/('RUST73-CACHED-'+sha[:12]+'.json');log=out.with_suffix('.log');assert not out.exists()and not log.exists()
docker=['/usr/local/bin/docker','--context','desktop-linux'];name='lajur-qa73-build-'+sha[:12]
rep=dict(status='INTENT_CREATE_BUILD_CONTAINER',source_sha=sha,pins=pins,container_name=name,network='none',cpus=1,memory='1024m',full_ci=False,base_image=base['tag'])
out.write_text(json.dumps(rep,indent=2));out.chmod(0o600)
r=subprocess.run(docker+['create','--name',name,'--platform=linux/arm64','--network','none','--cpus','1','--memory','1024m','--pids-limit','256',base['tag'],'sh','-c','CARGO_BUILD_JOBS=1 cargo build --offline --release --locked --features runtime --bin lajur-api'],capture_output=True,text=True,timeout=10)
assert r.returncode==0,r.stderr[-1000:];rep['container']=r.stdout.strip();rep['status']='BUILD_CONTAINER_CREATED';out.write_text(json.dumps(rep,indent=2))
r=subprocess.run(docker+['cp',str(w/'backend/src')+'/.',name+':/build/backend/src/'],capture_output=True,text=True,timeout=15);assert r.returncode==0,r.stderr[-1000:]
with log.open('xb')as stream:
 log.chmod(0o600);p=subprocess.Popen(docker+['start','-a',name],stdout=stream,stderr=subprocess.STDOUT)
 rep['status']='BUILD_RUNNING';rep['pid']=p.pid;out.write_text(json.dumps(rep,indent=2));result=p.wait()
rep.update(status='PASS_CACHED_LINUX_ARM_BUILD'if result==0 else'FAIL_BUILD_RECONCILE',exit_code=result)
out.write_text(json.dumps(rep,indent=2));print(json.dumps({k:v for k,v in rep.items()if k!='pins'}));print(log.read_text()[-1800:])
raise SystemExit(result)
