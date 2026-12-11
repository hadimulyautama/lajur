"""Scoped offline runtime-feature compile/tests. No CI or network."""
from pathlib import Path
import json,hashlib,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux']
base=json.loads((W.parent/'lajur-kas-bank61-runtime/penerimaan-po/RUST-LINUX68-acd984116b2a.json').read_text());assert base['status']=='PASS_LINUX_RUST_BUILD'
for n in ['backend/Cargo.toml','backend/Cargo.lock']:assert hashlib.sha256((W/n).read_bytes()).hexdigest()==base['pins'][n]
pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((W/'backend/src').rglob('*.rs'))};key=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest();name='lajur-availability-rust-'+key[:12]
out=Q/('RUST-'+key[:12]+'.json');log=out.with_suffix('.log');assert not out.exists()
r=dict(status='INTENT_SCOPED_RUST',source_sha256=key,pins=pins,container_name=name,network='none',full_ci=False,filter='availability',feature='runtime')
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();p=subprocess.run(D+['create','--name',name,'--label','lajur.fixture=synthetic','--label','lajur.owner=root','--label','lajur.task=conversion-availability','--platform=linux/arm64','--network','none','--cpus','.5','--memory','1024m','--memory-swap','1024m','--pids-limit','256',base['tag'],'sh','-c','CARGO_BUILD_JOBS=1 cargo test --offline --locked --features runtime --lib availability'],capture_output=True,text=True,timeout=12);r.update(container=p.stdout.strip(),create_exit=p.returncode);save();assert p.returncode==0,p.stderr
for folder in ['src','tests']:subprocess.run(D+['cp',str(W/'backend'/folder)+'/.',name+':/build/backend/'+folder+'/'],capture_output=True,check=True,timeout=25)
with log.open('xb')as f:
 p=subprocess.Popen(D+['start','-a',name],stdout=f,stderr=subprocess.STDOUT);r.update(status='RUNNING',pid=p.pid);save();code=p.wait()
r.update(status='PASS_SCOPED_RUST'if code==0 else'FAIL_STOP_RECONCILE',exit=code,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest());save();print(log.read_text()[-2600:]);raise SystemExit(code)
