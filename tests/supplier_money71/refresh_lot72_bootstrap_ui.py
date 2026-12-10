"""Replace only built frontend on owned QA runtime; preserve old bytes.
Reboots recorded web/API processes to clear asset caches, no DB or worker write.
"""
import hashlib,io,json,subprocess,tarfile
from pathlib import Path
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-RUNTIME-LOT72-BOOTSTRAP-REFRESH.json';assert not out.exists()
oldpath=F/'HTTP-RUNTIME-LOT72-START.json';oldbytes=oldpath.read_bytes();old=json.loads(oldbytes);cid=old['container'];assert cid=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'and old['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
def run(args,body=None,timeout=40):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError(r.stderr.decode()[-1800:])
 return r.stdout
files={p.relative_to(ROOT).as_posix():p.read_bytes()for p in(ROOT/'frontend/dist').rglob('*')if p.is_file()}
pins={k:v for k,v in old['source_manifest'].items()if not k.startswith('frontend/dist/')}|{k:hashlib.sha256(v).hexdigest()for k,v in files.items()};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
assert sha!=old['source_sha256']
s=dict(status='INTENT_REFRESH_BUILT_LOT72_BOOTSTRAP_UI',container=cid,database=old['database'],module=old['module'],source_sha256=sha,previous_source_sha256=old['source_sha256'],source_manifest=pins,binary_sha256=old['binary_sha256'],workers_started=False,business_writes=0,lot72_enabled=True)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save()
stop="""import hashlib,json,os,signal,sys,time
from pathlib import Path
p=json.load(sys.stdin);pid=p['pid'];proc=Path('/proc/'+str(pid));assert '/app/start.py'in(proc/'cmdline').read_bytes().decode().split(chr(0))
assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==h for n,h in p['source_manifest'].items())
assert not Path('/app/frontend/dist-before-bootstrap72').exists()and not Path('/app/frontend/dist-bootstrap72-staging').exists()
os.kill(pid,signal.SIGTERM);deadline=time.monotonic()+15
while time.monotonic()<deadline:
 states=[]
 for x in[pid]+[v['pid']for v in p['children']]:
  f=Path('/proc/'+str(x)+'/status');states.append('gone'if not f.exists()else next(y for y in f.read_text().splitlines()if y.startswith('State:')).split()[1])
 if all(x in('gone','Z')for x in states):print(json.dumps(dict(status='STOPPED_EXACT_OWNED_RUNTIME',states=states)));break
 time.sleep(.1)
else:raise RuntimeError('Still draining: inspect without repeat')
Path('/app/frontend/dist-bootstrap72-staging').mkdir()
"""
s['stop']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',stop],json.dumps(old).encode()));save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,data in files.items():
  name=name.removeprefix('frontend/dist/');m=tarfile.TarInfo(name);m.size=len(data);m.mode=0o644;t.addfile(m,io.BytesIO(data))
run(['exec','-i',cid,'tar','-C','/app/frontend/dist-bootstrap72-staging','-xf','-'],stream.getvalue())
swap="""import hashlib,json,sys
from pathlib import Path
pins=json.load(sys.stdin)
for n,h in pins.items():
 if n.startswith('frontend/dist/'):assert hashlib.sha256((Path('/app/frontend/dist-bootstrap72-staging')/n.removeprefix('frontend/dist/')).read_bytes()).hexdigest()==h
Path('/app/frontend/dist').rename('/app/frontend/dist-before-bootstrap72');Path('/app/frontend/dist-bootstrap72-staging').rename('/app/frontend/dist')
"""
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',swap],json.dumps(pins).encode());s['phase']='ONLY_FRONTEND_DELTA_COPIED_VERIFIED';save()
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags']
flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-lot72-bootstrapfix.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+old['database']+"'").replace('supervisor3.private.log','supervisor-lot72-bootstrapfix.private.log')
x=subprocess.run(DOCKER+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime71/supervisor-lot72-bootstrapfix.json']));s.update(receipt,source_sha256=sha,database=old['database'],module=old['module']);save()
if x.returncode==0:
 history=F/('HTTP-RUNTIME-LOT72-HISTORY-'+hashlib.sha256(oldbytes).hexdigest()[:16]+'.json');assert not history.exists();history.write_bytes(oldbytes);oldpath.write_text(json.dumps(s,indent=2)+'\n')
print(json.dumps({k:v for k,v in s.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
