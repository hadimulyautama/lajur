"""Refresh the owned stopped QA app; DB and workers are not changed here.
Keeps old exact app directory and manifests for recovery. Physical72 uses the already installed synthetic database; no business write occurs.
"""
import hashlib,io,json,subprocess,tarfile
from pathlib import Path
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-RUNTIME-LOT72-NUMERIC5A-REFRESH.json';assert not out.exists()
oldbytes=(F/'HTTP-RUNTIME-LOT72-START.json').read_bytes();old=json.loads(oldbytes);stop=json.loads((F/'HTTP-LOT72-STOP-NUMERIC_FIX.json').read_text());current=json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text());cid=current['container']
assert stop['status']=='PASS_EXACT_OWNED_LOT72_STOP'and stop['source_sha256']==old['source_sha256']and cid==old['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
assert current['module'][1]=='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
build=json.loads((F/'RUST71-CACHED-ca6642f8b44b.json').read_text());assert build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
def run(args,body=None,timeout=40):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError(r.stderr.decode()[-1800:])
 return r.stdout
assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',cid]).strip()==b'none'
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 members=[m for m in t.getmembers()if m.isfile()];assert len(members)==1;binary=t.extractfile(members[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={'bin/lajur-api':binary,'start.py':(ROOT/'rebuild/start.py').read_bytes()}
for source,base in((ROOT/'rebuild/app','app'),(ROOT/'frontend/dist','frontend/dist')):
 for p in source.rglob('*'):
  if p.is_file()and'__pycache__'not in p.parts and p.suffix!='.pyc':files[base+'/'+p.relative_to(source).as_posix()]=p.read_bytes()
pins={k:hashlib.sha256(v).hexdigest()for k,v in files.items()};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
s=dict(status='INTENT_REFRESH_OWNED_LOT72_ATOMIC_RUNTIME',container=cid,database=current['database'],module=current['module'],source_sha256=sha,previous_source_sha256=old['source_sha256'],source_manifest=pins,binary_sha256=pins['bin/lajur-api'],workers_started=False,business_writes=0,lot72_enabled=True)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save()
verify="""import json,sys,hashlib
from pathlib import Path
p=json.load(sys.stdin)
for pid in p['pids']:
 f=Path('/proc/'+str(pid)+'/status');assert not f.exists()or next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==h for n,h in p['manifest'].items())
assert not Path('/app72-numeric5a-staging').exists()and not Path('/app72-before-numeric5a').exists()
Path('/app72-numeric5a-staging').mkdir()
"""
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],json.dumps(dict(pids=stop['pids'],manifest=old['source_manifest'])).encode())
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,data in files.items():
  m=tarfile.TarInfo(name);m.size=len(data);m.mode=0o755 if name=='bin/lajur-api'else 0o644;t.addfile(m,io.BytesIO(data))
run(['exec','-i',cid,'tar','-C','/app72-numeric5a-staging','-xf','-'],stream.getvalue());s['phase']='EXACT_SOURCE_STAGED';save()
swap="""import json,sys,hashlib
from pathlib import Path
p=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app72-numeric5a-staging')/n).read_bytes()).hexdigest()==h for n,h in p.items())
Path('/app').rename('/app72-before-numeric5a');Path('/app72-numeric5a-staging').rename('/app')
"""
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',swap],json.dumps(pins).encode());s['phase']='REVERSIBLE_SOURCE_SWAP_OBSERVED';save()
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags']
flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-lot72-numeric5a.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+current['database']+"'").replace('supervisor3.private.log','supervisor-lot72-numeric5a.private.log')
x=subprocess.run(DOCKER+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime71/supervisor-lot72-numeric5a.json']));s.update(receipt,source_sha256=sha,database=current['database'],module=current['module']);save()
if x.returncode==0:
 archive=F/('HTTP-RUNTIME-LOT72-HISTORY-'+hashlib.sha256(oldbytes).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(oldbytes);(F/'HTTP-RUNTIME-LOT72-START.json').write_text(json.dumps(s,indent=2)+'\n')
print(json.dumps({k:v for k,v in s.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
