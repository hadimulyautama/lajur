"""Replace only built presentation assets after successful lifecycle QA.
Drain owned processes; never replay commands or alter database facts.
"""
from pathlib import Path
import json,hashlib,subprocess,io,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';r=json.loads((Q/'HTTP74-INTEGRATED2-RUNTIME.json').read_text());m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());qa=json.loads((Q/'browser/RETUR74-INTEGRATED2-v3.json').read_text());assert qa['status']=='PASS_ACTUAL_BROWSER_SALES74_CROSS_DEVICE_LIFECYCLE'and qa['current']is None and r['container']==m['container']
f=json.loads((Q/'FRONTEND-RETUR74-PRESENTATION-bccdbca2e244.json').read_text());assert f['status']=='PASS_BOOTSTRAP_TYPESCRIPT_VITE_BUILD'and f['unit_scope']=='presentation delta';assert all(hashlib.sha256((W/k).read_bytes()).hexdigest()==v for k,v in f['pins'].items());assert all(hashlib.sha256((W/'frontend/dist'/k).read_bytes()).hexdigest()==v for k,v in f['dist_pins'].items())
o=Q/'HTTP74-INTEGRATED2-PRESENTATION.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
result=dict(r,status='INTENT_PRESENTATION_ONLY_REFRESH',previous_runtime='HTTP74-INTEGRATED2-RUNTIME.json',business_commands_replayed=False)
def save():o.write_text(json.dumps(result,indent=2)+'\n')
save()
stop=r'''from pathlib import Path
import hashlib,json,sys,os,signal,time,shutil
r=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in r['source_manifest'].items())
pid=r['pid'];p=Path('/proc')/str(pid);assert '/app/start.py'in(p/'cmdline').read_bytes().decode().split(chr(0))and os.getpgid(pid)==pid
assert next(x for x in(p/'status').read_text().splitlines()if x.startswith('Uid:')).split()[1:]==['65532']*4
os.killpg(pid,signal.SIGTERM);deadline=time.monotonic()+55
while time.monotonic()<deadline:
 alive=[]
 for n in [pid]+[x['pid']for x in r['children']]:
  q=Path('/proc')/str(n)
  if(q/'status').exists()and next(x for x in(q/'status').read_text().splitlines()if x.startswith('State:')).split()[1]!='Z':alive.append(n)
 if not alive:break
 time.sleep(.1)
assert not alive
root=Path('/app/frontend/dist');assert root.is_dir()and not root.is_symlink();shutil.rmtree(root);root.mkdir(mode=0o755)
print(json.dumps(dict(stopped_pids=[pid]+[x['pid']for x in r['children']],old_owned_assets_removed=True)))
'''
x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',stop],input=json.dumps(r).encode(),capture_output=True,timeout=60);assert x.returncode==0,x.stderr;result['drain']=json.loads(x.stdout);save()
files={'frontend/dist/'+p.relative_to(W/'frontend/dist').as_posix():p.read_bytes()for p in(W/'frontend/dist').rglob('*')if p.is_file()};pins={k:v for k,v in r['source_manifest'].items()if not k.startswith('frontend/dist/')};pins.update({k:hashlib.sha256(v).hexdigest()for k,v in files.items()});stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,value in files.items():e=tarfile.TarInfo(name);e.size=len(value);e.mode=0o644;t.addfile(e,io.BytesIO(value))
subprocess.run(d+['exec','-i',cid,'tar','-C','/app','-xf','-'],input=stream.getvalue(),capture_output=True,check=True,timeout=20)
verify="from pathlib import Path;import hashlib,json,sys;pins=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in pins.items())";subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],input=json.dumps(pins).encode(),capture_output=True,check=True,timeout=20);result.update(source_manifest=pins,source_sha256=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest());save()
P=W.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_SALES_RETURN74_ENABLED='1',LAJUR_SALES_RETURN74_POSTING='1',LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b');assert all(flags['LAJUR_'+name+'_RUNNER_ENABLED']=='0'for name in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text();changes={"root=Path('/tmp/lajur-native68/runtime')":"root=Path('/tmp/lajur-native68/runtime74')","out=root/'supervisor-start3.json'":"out=root/'supervisor-start74-presentation.json'","LAJUR_DB_NAME='lajur_penerimaan68_native'":"LAJUR_DB_NAME='postgres'","supervisor3.private.log":"supervisor74-presentation.private.log"," assert not any(k.startswith(('RAILWAY_','PG'))for k in env)":" assert not any(k.startswith('PG')for k in env)"}
for a,b in changes.items():assert child.count(a)==1;child=child.replace(a,b)
x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=40);v=subprocess.check_output(d+['exec',cid,'cat','/tmp/lajur-native68/runtime74/supervisor-start74-presentation.json'],timeout=10);result.update(json.loads(v));save();print(json.dumps({k:v for k,v in result.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
