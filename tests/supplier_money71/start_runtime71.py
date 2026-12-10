"""Use existing nonroot functional fixture with a reversible app-directory swap.
Old source remains intact. No existing DB is changed; worker flags stay off.
"""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
from native_client import ROOT,DOCKER
R=ROOT/'docs/qa/paket-pemasok-lot71';out=R/'HTTP-RUNTIME-START.json'
if out.exists():raise RuntimeError('Inspect runtime receipt and processes before repeating')
restore=json.loads((R/'HTTP-FIXTURE-RESTORE.json').read_text());assert restore['status']=='PASS_SYNTHETIC_BACKUP_RESTORE_EXACT_JOURNALS';cid=restore['target_container']
builds=list(R.glob('RUST71-CACHED-*.json'));assert len(builds)==1;build=json.loads(builds[0].read_text());assert build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
def run(args,body=None,timeout=35):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError('Runtime fixture step failed; stderr: '+r.stderr.decode()[-1000:])
 return r.stdout
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 members=[m for m in t.getmembers()if m.isfile()];assert len(members)==1;binary=t.extractfile(members[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={'bin/lajur-api':binary,'start.py':(ROOT/'rebuild/start.py').read_bytes()}
for source,base in [(ROOT/'rebuild/app','app'),(ROOT/'frontend/dist','frontend/dist')]:
 for p in source.rglob('*'):
  if p.is_file()and'__pycache__'not in p.parts and p.suffix!='.pyc':files[base+'/'+p.relative_to(source).as_posix()]=p.read_bytes()
pins={n:hashlib.sha256(b).hexdigest()for n,b in files.items()};source_sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
state=dict(status='PREPARE_OWNED_FUNCTIONAL_RUNTIME',container=cid,database=restore['database'],module=restore['module'],source_sha256=source_sha,source_manifest=pins,workers_started=False,business_writes=0,binary_sha256=pins['bin/lajur-api'])
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save()
prep="""from pathlib import Path
import os,sys,json,hashlib
for p in Path('/proc').iterdir():
 if p.name.isdigit()and int(p.name)!=os.getpid():
  try:
   a=(p/'cmdline').read_bytes().decode().split(chr(0));st=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
   assert st=='Z'or not(a[0]=='/app/bin/lajur-api'or'app.main:app'in a or'/app/start.py'in a),'Old application still running'
  except(FileNotFoundError,PermissionError):pass
root=Path('/app');assert root.is_dir()and not Path('/app71').exists()and not Path('/app86-preserved-before71').exists()
manifest={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()for p in root.rglob('*')if p.is_file()}
r=Path('/tmp/lajur-native68/runtime71');assert not r.exists();r.mkdir(mode=0o700);(r/'preserved86-manifest.json').write_text(json.dumps(manifest,sort_keys=True));(r/'auth.private.json').write_bytes(Path('/tmp/lajur-native68/runtime/auth.private.json').read_bytes());(r/'auth.private.json').chmod(0o600)
Path('/app71').mkdir(mode=0o755);print(json.dumps({'old_application_processes':0,'preserved_files':len(manifest)}))
"""
state['preflight']=json.loads(run(['exec',cid,'/usr/local/bin/python','-B','-c',prep]));save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for n,b in files.items():
  m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o755 if n=='bin/lajur-api'else 0o644;t.addfile(m,io.BytesIO(b))
run(['exec','-i',cid,'tar','-C','/app71','-xf','-'],stream.getvalue());state['phase']='SOURCE_COPIED_TO_OWN_DIRECTORY';save()
swap="""from pathlib import Path
import json,sys,hashlib
pins=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app71')/n).read_bytes()).hexdigest()==h for n,h in pins.items())
old=json.loads(Path('/tmp/lajur-native68/runtime71/preserved86-manifest.json').read_text());assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==h for n,h in old.items())
Path('/app').rename('/app86-preserved-before71');Path('/app71').rename('/app');print(json.dumps({'old_source_preserved':True,'candidate_source_verified':True}))
"""
state['swap']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',swap],json.dumps(pins).encode()));state['phase']='REVERSIBLE_SWAP_OBSERVED';save()
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-start71.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+restore['database']+"'").replace('supervisor3.private.log','supervisor71.private.log')
x=subprocess.run(DOCKER+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=35)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime71/supervisor-start71.json']));state.update(receipt,source_sha256=source_sha,database=restore['database'],module=restore['module']);save();print(json.dumps({k:v for k,v in state.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
