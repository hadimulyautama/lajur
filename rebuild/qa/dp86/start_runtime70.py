from pathlib import Path
import json,subprocess,hashlib,tarfile,io
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'RUNTIME70-START.json';assert not out.exists()
D=['/usr/local/bin/docker','--context','desktop-linux'];lab=json.loads((R/'FRESH70-LAB.json').read_text());cid=lab['container'];proof=json.loads((R/'OPERATOR70-FRESH-RUN.json').read_text());assert proof['status']=='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'
builds=list(R.glob('RUST70-CACHED-*.json'));assert len(builds)==1;build=json.loads(builds[0].read_text());assert build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
def run(args,body=None,timeout=30):
 x=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if x.returncode:raise RuntimeError('Fixture runtime operation failed; stderr bytes='+str(len(x.stderr)))
 return x.stdout
blob=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(blob),mode='r:')as archive:
 members=[m for m in archive.getmembers()if m.isfile()];assert len(members)==1;binary=archive.extractfile(members[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={}
for source,base in[(W/'rebuild/app','app'),(W/'frontend/dist','frontend/dist')]:
 for p in source.rglob('*'):
  if p.is_file()and'__pycache__'not in p.parts and p.suffix!='.pyc':files[base+'/'+p.relative_to(source).as_posix()]=p.read_bytes()
files['start.py']=(W/'rebuild/start.py').read_bytes();files['bin/lajur-api']=binary
pins={n:hashlib.sha256(v).hexdigest()for n,v in files.items()};fingerprint=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
r=dict(status='BEFORE_OWNED_NONROOT_RUNTIME',container=cid,source_fingerprint=fingerprint,binary_sha256=pins['bin/lajur-api'],workers_started=False)
out.write_text(json.dumps(r,indent=2)+'\n')
# Functional QA combines DB+two app processes in one local container. The
# separately recorded DB-only capacity rehearsal remains500MB/.5CPU.
run(['update','--memory','1280m','--memory-swap','1280m','--cpus','1',cid])
prep="from pathlib import Path;import os;assert not Path('/app').exists();Path('/app').mkdir(mode=0o755);r=Path('/tmp/lajur-native68/runtime');assert not r.exists();r.mkdir(mode=0o700);a=r/'auth.private.json';a.write_bytes(Path('/var/lib/postgresql/dp86-bootstrap/auth.private.json').read_bytes());a.chmod(0o600)"
run(['exec',cid,'/usr/local/bin/python','-B','-c',prep])
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as archive:
 for n,b in files.items():
  m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o755 if n=='bin/lajur-api'else 0o644;archive.addfile(m,io.BytesIO(b))
run(['exec','-i',cid,'tar','-C','/app','-xf','-'],stream.getvalue())
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime')
flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("out=root/'supervisor-start3.json'","out=root/'supervisor-start70.json'").replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='postgres'").replace('supervisor3.private.log','supervisor70.private.log')
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=35)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime/supervisor-start70.json']));r.update(receipt,binary_sha256=pins['bin/lajur-api'],container=cid,source_fingerprint=fingerprint,combined_functional_fixture_memory=1280*1024**2,db_capacity_proof='OPERATOR70-FRESH-RUN.json');out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
