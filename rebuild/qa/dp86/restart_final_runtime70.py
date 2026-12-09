from pathlib import Path
import hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'RUNTIME70-START5.json';assert not out.exists()
prior=json.loads((R/'RUNTIME70-START4.json').read_text());proof=json.loads((R/'READER70-FIXTURE-PATCH.json').read_text());assert proof['status']=='PASS_READER_PATCHED_RUNTIME_STOPPED'
builds=list(R.glob('RUST70-FINAL-*.json'));assert len(builds)==1;build=json.loads(builds[0].read_text());assert build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
D=['/usr/local/bin/docker','--context','desktop-linux'];cid=prior['container']
def run(args,body=None,timeout=35):
 p=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Fixture runtime step failed; private stderr bytes='+str(len(p.stderr)))
 return p.stdout
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 m=[m for m in t.getmembers()if m.isfile()];assert len(m)==1;binary=t.extractfile(m[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={'bin/lajur-api':binary,'app/advances_startup70.py':(W/'rebuild/app/advances_startup70.py').read_bytes()}
pins=prior['source_manifest']|{n:hashlib.sha256(v).hexdigest()for n,v in files.items()};fingerprint=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
r=dict(status='BEFORE_READER_BINARY_REFRESH',container=cid,previous_fingerprint=prior['source_fingerprint'],source_fingerprint=fingerprint,financial_mutations=False);out.write_text(json.dumps(r,indent=2)+'\n')
verify="from pathlib import Path;import sys,json,hashlib;p=json.load(sys.stdin);assert all(not Path('/proc/'+str(n)+'/status').exists()or next(x for x in Path('/proc/'+str(n)+'/status').read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'for n in[380,381,382]);assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==h for n,h in p.items())"
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],json.dumps(prior['source_manifest']).encode())
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for n,b in files.items():
  m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o755 if n=='bin/lajur-api'else 0o644;t.addfile(m,io.BytesIO(b))
run(['exec','-i',cid,'tar','-C','/app','-xf','-'],stream.getvalue())
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1')
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("out=root/'supervisor-start3.json'","out=root/'supervisor-start70-5.json'").replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='lajur_dp70_runtime_final'").replace('supervisor3.private.log','supervisor70-5.private.log')
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=35)
r.update(json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime/supervisor-start70-5.json'])),container=cid,source_fingerprint=fingerprint,database='lajur_dp70_runtime_final',binary_sha256=pins['bin/lajur-api']);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
