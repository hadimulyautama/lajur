"""Exact candidate files + QA-only binary in normal nonroot supervised runtime.
Old /app is preserved; no existing runtime process/DB or background worker changed.
"""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';D=['/usr/local/bin/docker','--context','desktop-linux'];out=F/'HTTP-RUNTIME73-START.json';assert not out.exists()
fixture=json.loads((F/'FIXTURE-CURRENT.json').read_text());assert fixture['generation']==4 and fixture['sealed'];cid=fixture['container']
build=json.loads((F/'RUST73-BOUNDED-QA.json').read_text());assert build['status']=='PASS_BOUNDED_QA_RUNTIME_BUILD'and build['deploy_artifact']is False
for n,pin in build['pins'].items():assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==pin

def run(args,body=None,timeout=45):
 q=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-1200:])
 return q.stdout
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as tf:
 members=[m for m in tf if m.isfile()];assert len(members)==1;binary=tf.extractfile(members[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={'bin/lajur-api':binary,'start.py':(ROOT/'rebuild/start.py').read_bytes()}
for directory,prefix in[(ROOT/'rebuild/app','app'),(ROOT/'frontend/dist','frontend/dist')]:
 for p in directory.rglob('*'):
  if p.is_file()and'__pycache__'not in p.parts and p.suffix!='.pyc':files[prefix+'/'+p.relative_to(directory).as_posix()]=p.read_bytes()
pins={n:hashlib.sha256(v).hexdigest()for n,v in files.items()};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
r=dict(status='INTENT_NATIVE73_NORMAL_RUNTIME',container=cid,database=fixture['database'],module=fixture['module'],source_manifest=pins,source_sha256=sha,binary_sha256=pins['bin/lajur-api'],binary_profile=build['profile'],production_release_build='PENDING',workers_started=False,business_writes=0)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save()
code='''from pathlib import Path
import os,json,hashlib
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  a=(p/'cmdline').read_bytes().decode().split(chr(0));st=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
  assert st=='Z'or not('/app/start.py'in a or 'app.main:app'in a or '/app/bin/lajur-api'in a),'Existing runtime is active'
 except(FileNotFoundError,PermissionError):pass
assert not Path('/app73').exists()and not Path('/app72-preserved-before73').exists()
root=Path('/tmp/lajur-native68/runtime73');assert not root.exists();root.mkdir(mode=0o700)
(root/'auth.private.json').write_bytes(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_bytes());(root/'auth.private.json').chmod(0o600)
pins={str(p.relative_to('/app')):hashlib.sha256(p.read_bytes()).hexdigest()for p in Path('/app').rglob('*')if p.is_file()}
(root/'preserved72-manifest.json').write_text(json.dumps(pins,sort_keys=True));Path('/app73').mkdir(mode=0o755)
print(json.dumps(dict(old_application_processes=0,preserved_files=len(pins))))'''
r['preflight']=json.loads(run(['exec',cid,'/usr/local/bin/python','-B','-c',code]));save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as tf:
 for name,body in files.items():
  m=tarfile.TarInfo(name);m.size=len(body);m.mode=0o755 if name=='bin/lajur-api'else 0o644;tf.addfile(m,io.BytesIO(body))
run(['exec','-i',cid,'tar','-C','/app73','-xf','-'],stream.getvalue());r['phase']='CANDIDATE_COPIED';save()
code='''from pathlib import Path
import hashlib,json,sys
pins=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app73')/n).read_bytes()).hexdigest()==v for n,v in pins.items())
old=json.loads(Path('/tmp/lajur-native68/runtime73/preserved72-manifest.json').read_text());assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==v for n,v in old.items())
Path('/app').rename('/app72-preserved-before73');Path('/app73').rename('/app');print(json.dumps(dict(old_source_preserved=True,new_source_exact=True)))'''
r['swap']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',code],json.dumps(pins).encode()));r['phase']='SWAP_ACK';save()
P=ROOT.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime73')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-start73.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+fixture['database']+"'").replace('supervisor3.private.log','supervisor73.private.log')
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40)
observed=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime73/supervisor-start73.json']));r.update(observed);save();print(json.dumps({k:v for k,v in r.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
