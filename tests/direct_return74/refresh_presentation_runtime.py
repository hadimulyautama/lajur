"""Refresh only reviewed UI/copy/read-status delta; preserve financial fixture."""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';r=json.loads((Q/'HTTP74-RUNTIME-RESUME2.json').read_text());assert r['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING';qa=json.loads((Q/'browser/ASSET74-INDEPENDENT.json').read_text());follow=json.loads((Q/'browser/ASSET74-READONLY-FOLLOWUP.json').read_text());assert qa['status'].startswith('PASS_')and follow['status'].startswith('PASS_');o=Q/'HTTP74-RUNTIME-PRESENTATION3.json';assert not o.exists();m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());cid=m['container'];assert cid==r['container'];d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
stop='''from pathlib import Path
import hashlib,json,sys,os,signal,time
r=json.loads(sys.stdin.read());pins=r['source_manifest'];assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in pins.items())
pid=r['pid'];p=Path('/proc')/str(pid);args=(p/'cmdline').read_bytes().decode().split(chr(0));assert '/app/start.py'in args and os.getpgid(pid)==pid
assert next(x for x in(p/'status').read_text().splitlines()if x.startswith('Uid:')).split()[1:]==['65532']*4
os.killpg(pid,signal.SIGTERM);deadline=time.monotonic()+55
while time.monotonic()<deadline:
 alive=[]
 for e in [pid]+[x['pid']for x in r['children']]:
  path=Path('/proc')/str(e)
  if(path/'status').exists()and not next(x for x in(path/'status').read_text().splitlines()if x.startswith('State:')).split()[1]=='Z':alive.append(e)
 if not alive:break
 time.sleep(.1)
assert not alive,'Owned runtime not fully drained'
backup=Path('/tmp/lajur-native68/runtime74/presentation-before-v3');assert not backup.exists();backup.mkdir(mode=0o700)
for name in ['aset_gate62.py','aset_otomasi63.py']:(backup/name).write_bytes((Path('/app/app')/name).read_bytes())
old=Path('/app/frontend/dist');old.rename('/app/frontend/dist-before-presentation3');old.mkdir(mode=0o755)
print(json.dumps(dict(drained=True,pid=pid,previous_presentation_preserved=True)))
''';result=dict(r,status='INTENT_PRESENTATION_ONLY_REFRESH',previous_runtime='HTTP74-RUNTIME-RESUME2.json',business_commands_replayed=False)
def save():o.write_text(json.dumps(result,indent=2)+'\n')
save();x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',stop],input=json.dumps(r).encode(),capture_output=True,timeout=60);assert x.returncode==0,x.stderr;result['drain']=json.loads(x.stdout);save()
files={'app/'+name:(W/'rebuild/app'/name).read_bytes()for name in ['aset_gate62.py','aset_otomasi63.py']}
files.update({'frontend/dist/'+p.relative_to(W/'frontend/dist').as_posix():p.read_bytes()for p in(W/'frontend/dist').rglob('*')if p.is_file()})
pins={name:pin for name,pin in r['source_manifest'].items()if not name.startswith('frontend/dist/')};pins.update({name:hashlib.sha256(value).hexdigest()for name,value in files.items()});stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,value in files.items():
  e=tarfile.TarInfo(name);e.size=len(value);e.mode=0o644;t.addfile(e,io.BytesIO(value))
subprocess.run(d+['exec','-i',cid,'tar','-C','/app','-xf','-'],input=stream.getvalue(),capture_output=True,check=True,timeout=20)
verify="from pathlib import Path;import sys,json,hashlib;pins=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in pins.items())";subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],input=json.dumps(pins).encode(),capture_output=True,check=True,timeout=20);result.update(source_manifest=pins,source_sha256=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest());save()
P=W.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b');assert all(flags['LAJUR_'+name+'_RUNNER_ENABLED']=='0'for name in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text();replacements={"root=Path('/tmp/lajur-native68/runtime')":"root=Path('/tmp/lajur-native68/runtime74')","out=root/'supervisor-start3.json'":"out=root/'supervisor-start74-v3.json'","LAJUR_DB_NAME='lajur_penerimaan68_native'":"LAJUR_DB_NAME='postgres'","supervisor3.private.log":"supervisor74-v3.private.log"," assert not any(k.startswith(('RAILWAY_','PG'))for k in env)":" assert not any(k.startswith('PG')for k in env)"}
for old,new in replacements.items():assert child.count(old)==1;child=child.replace(old,new)
x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40);v=subprocess.check_output(d+['exec',cid,'cat','/tmp/lajur-native68/runtime74/supervisor-start74-v3.json'],timeout=10);result.update(json.loads(v));save();print(json.dumps({k:v for k,v in result.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
