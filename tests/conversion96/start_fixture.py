"""Adapt the existing runtime harness to this new owned fixture. No hosted I/O."""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';d=['/usr/local/bin/docker','--context','desktop-linux']
build_file=Q/'RUNTIME74-ARM64-211915300d04.json';b=json.loads(build_file.read_text());assert b['status']=='PASS_OFFLINE_PRODUCTION_RUNTIME_BUILD'
archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/conversion96-runtime.tar'
raw=subprocess.check_output(d+['cp',b['container']+':/build/backend/target/release/lajur-api','-']);
if archive.exists():assert archive.read_bytes()==raw
else:archive.write_bytes(raw);archive.chmod(0o600)
import io,tarfile
with tarfile.open(fileobj=io.BytesIO(raw))as tf:
 files=[p for p in tf if p.isfile()];assert len(files)==1;binary=tf.extractfile(files[0]).read()
b.update(binary_archive=str(archive),binary_archive_sha256=hashlib.sha256(raw).hexdigest(),binary_sha256=hashlib.sha256(binary).hexdigest());build_file.write_text(json.dumps(b,indent=2)+'\n')
f=dict(status='PASS_TYPESCRIPT_AND_VITE_BUILD',pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [W/'frontend/package-lock.json',*sorted((W/'frontend/src').rglob('*'))]if p.is_file()},dist_pins={str(p.relative_to(W/'frontend/dist')):hashlib.sha256(p.read_bytes()).hexdigest()for p in (W/'frontend/dist').rglob('*')if p.is_file()})
fbuild=Q/'FRONTEND96-BUILD.json'
if fbuild.exists():assert json.loads(fbuild.read_text())==f
else:fbuild.write_text(json.dumps(f,indent=2)+'\n')
template=W/'tests/direct_return74/start_runtime.py';source=template.read_text()
for old,new in [("FIXTURE74-SOURCE73-system1.json","FIXTURE74-SOURCE73-conversion96.json"),("HTTP74-RUNTIME-START.json","HTTP96-RUNTIME-START.json"),("next(Q.glob('RUNTIME74-ARM64-*.json'))","(Q/'RUNTIME74-ARM64-211915300d04.json')"),("next(Q.glob('FRONTEND74-BUILD-*.json'))","(Q/'FRONTEND96-BUILD.json')")]:
 assert source.count(old)==1;source=source.replace(old,new)
# Fresh synthetic System credentials only; all runners remain OFF. This does
# not create a new principal or expose System credentials to the Rust child.
needle="x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child]"
addition="child=child.replace(\"env.update(flags);\",\"env.update(flags);env['LAJUR_SYSTEM_PASSWORDS_JSON']=json.dumps({k:v for k,v in auth['db_passwords'].items()if k.startswith('lajur_sistem_')});\")\n"
assert source.count(needle)==1;source=source.replace(needle,addition+needle)
exec(compile(source,str(template),'exec'),{'__file__':str(template),'__name__':'__main__'})
