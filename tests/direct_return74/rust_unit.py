"""Scoped Rust use-case tests, offline cached compiler, no full CI."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/qa/direct_return74'
parser=argparse.ArgumentParser();parser.add_argument('--filter',choices=['business::','purchasing','sales_return'],default='business::');args=parser.parse_args();scope=args.filter;feature='runtime'if scope=='sales_return'else'channel'
base=json.loads(Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/penerimaan-po/RUST-LINUX68-acd984116b2a.json').read_text());assert base['status']=='PASS_LINUX_RUST_BUILD'
for n in ['backend/Cargo.toml','backend/Cargo.lock']:assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==base['pins'][n]
pins={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((ROOT/'backend/src').rglob('*.rs'))};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest();out=OUT/('RUST-UNIT-'+sha[:12]+(''if scope=='business::'else'-'+scope)+('-runtime'if feature=='runtime'else'')+'.json');log=out.with_suffix('.log');assert not out.exists()and not log.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];subprocess.run(d+['image','inspect',base['tag']],capture_output=True,check=True)
name='lajur-direct-return74-unit-'+sha[:12];r=dict(status='INTENT_SCOPED_RUST_TEST',source_sha256=sha,pins=pins,container_name=name,network='none',full_ci=False,test_filter=scope,feature=feature)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();q=subprocess.run(d+['create','--name',name,'--label','lajur.owner=root','--label','lajur.task=direct_return74','--platform=linux/arm64','--network','none','--cpus','1','--memory','1024m','--pids-limit','256',base['tag'],'sh','-c','CARGO_BUILD_JOBS=1 cargo test --offline --locked --features '+feature+' --lib '+scope],capture_output=True,text=True,timeout=10);r.update(create_exit=q.returncode,container=q.stdout.strip());save();assert q.returncode==0,q.stderr
q=subprocess.run(d+['cp',str(ROOT/'backend/src')+'/.',name+':/build/backend/src/'],capture_output=True,text=True,timeout=20);assert q.returncode==0,q.stderr
q=subprocess.run(d+['cp',str(ROOT/'backend/tests'),name+':/build/backend/'],capture_output=True,text=True,timeout=20);assert q.returncode==0,q.stderr
with log.open('xb')as stream:
 p=subprocess.Popen(d+['start','-a',name],stdout=stream,stderr=subprocess.STDOUT);r.update(status='RUNNING',pid=p.pid);save();code=p.wait()
r.update(status='PASS_SCOPED_RUST_BUSINESS_DELTA'if code==0 else'FAIL_RECONCILE',exit=code,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest());save();print(log.read_text()[-2200:]);raise SystemExit(code)
