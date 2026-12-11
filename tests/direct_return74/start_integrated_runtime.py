"""Owned synthetic normal nonroot web+Rust runtime, all background workers off."""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';d=['/usr/local/bin/docker','--context','desktop-linux'];m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';cid=m['container'];o=Q/'HTTP74-INTEGRATED2-RUNTIME.json';assert not o.exists();meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
build=json.loads((Q/'RUNTIME74-ARM64-e72b49922089.json').read_text());assert build['status']=='PASS_OFFLINE_PRODUCTION_RUNTIME_BUILD';assert all(hashlib.sha256((W/k).read_bytes()).hexdigest()==v for k,v in build['pins'].items());a=Path(build['binary_archive']);assert hashlib.sha256(a.read_bytes()).hexdigest()==build['binary_archive_sha256']
with tarfile.open(a)as t:
 members=[x for x in t if x.isfile()];assert len(members)==1;binary=t.extractfile(members[0]).read();assert hashlib.sha256(binary).hexdigest()==build['binary_sha256']
fbuild=json.loads((Q/'FRONTEND-RETUR74-BOOTSTRAP-2bcb86bea69b.json').read_text());assert fbuild['status']=='PASS_BOOTSTRAP_TYPESCRIPT_VITE_BUILD';assert all(hashlib.sha256((W/k).read_bytes()).hexdigest()==v for k,v in fbuild['pins'].items());assert all(hashlib.sha256((W/'frontend/dist'/k).read_bytes()).hexdigest()==v for k,v in fbuild['dist_pins'].items())
files={'bin/lajur-api':binary,'start.py':(W/'rebuild/start.py').read_bytes()}
for root,prefix in [(W/'rebuild/app','app'),(W/'frontend/dist','frontend/dist')]:
 for p in root.rglob('*'):
  if p.is_file()and'__pycache__'not in p.parts and p.suffix!='.pyc':files[prefix+'/'+p.relative_to(root).as_posix()]=p.read_bytes()
pins={k:hashlib.sha256(v).hexdigest()for k,v in files.items()};r=dict(status='INTENT_OWNED_HTTP74_RUNTIME',container=cid,operation=m['operation'],source_manifest=pins,source_sha256=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest(),binary_sha256=build['binary_sha256'],profile='production release unchanged',workers_started=False,full_ci=False,beta_touched=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
def run(args,body=None,timeout=45):
 x=subprocess.run(d+args,input=body,capture_output=True,timeout=timeout);assert x.returncode==0,x.stderr.decode()[-1600:];return x.stdout
save()
preflight='''from pathlib import Path
import os,json,hashlib
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  args=(p/'cmdline').read_bytes().decode().split(chr(0));state=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
  assert state=='Z'or not('/app/start.py'in args or'app.main:app'in args or'/app/bin/lajur-api'in args),'Existing app runtime active'
 except(FileNotFoundError,PermissionError):pass
assert not Path('/app74').exists()and not Path('/app-base74-preserved').exists()
root=Path('/tmp/lajur-native68/runtime74');assert not root.exists();root.mkdir(mode=0o700)
(root/'auth.private.json').write_bytes(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_bytes());(root/'auth.private.json').chmod(0o600)
if Path('/app').exists():Path('/app').rename('/app-base74-preserved')
Path('/app74').mkdir(mode=0o755);print(json.dumps(dict(old_app_processes=0,previous_source_preserved=True)))
''';r['preflight']=json.loads(run(['exec',cid,'/usr/local/bin/python','-B','-c',preflight]));save();stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,b in files.items():
  e=tarfile.TarInfo(name);e.size=len(b);e.mode=0o755 if name=='bin/lajur-api'else 0o644;t.addfile(e,io.BytesIO(b))
run(['exec','-i',cid,'tar','-C','/app74','-xf','-'],stream.getvalue());verify="from pathlib import Path;import hashlib,json,sys;pins=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app74')/k).read_bytes()).hexdigest()==v for k,v in pins.items());Path('/app74').rename('/app')";run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],json.dumps(pins).encode());r['phase']='SOURCE_COPIED_EXACT';save()
P=W.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_SALES_RETURN74_ENABLED='1',LAJUR_SALES_RETURN74_POSTING='1',LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b');assert all(flags['LAJUR_'+name+'_RUNNER_ENABLED']=='0'for name in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT']);assert flags['LAJUR_PUBLIC_HOST']=='kas-bank-fixture.up.railway.app'
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text();replacements={"root=Path('/tmp/lajur-native68/runtime')":"root=Path('/tmp/lajur-native68/runtime74')","out=root/'supervisor-start3.json'":"out=root/'supervisor-start74.json'","LAJUR_DB_NAME='lajur_penerimaan68_native'":"LAJUR_DB_NAME='postgres'","supervisor3.private.log":"supervisor74.private.log"," assert not any(k.startswith(('RAILWAY_','PG'))for k in env)":" assert not any(k.startswith('PG')for k in env)"}
for old,new in replacements.items():assert child.count(old)==1;child=child.replace(old,new)
x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40);data=run(['exec',cid,'cat','/tmp/lajur-native68/runtime74/supervisor-start74.json']);r.update(json.loads(data));r['fixture_config_allows_dedicated_postgres_name']=True;save();print(json.dumps({k:v for k,v in r.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
