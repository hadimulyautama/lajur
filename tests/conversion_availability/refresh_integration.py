"""Refresh the owned existing fixture to the integrated production candidate.
No seeding, new credentials, business replay, or hosted operations.
"""
from pathlib import Path
import ast,hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';D=['/usr/local/bin/docker','--context','desktop-linux']
r=json.loads((Q/'HTTP-AVAILABILITY-FINAL.json').read_text());m=json.loads((Q/'FIXTURE74-SOURCE73-availability-des11.json').read_text());cid=m['container'];assert r['container']==cid
o=Q/'HTTP-INTEGRATION97.json';assert not o.exists()
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
build=json.loads((Q/'RUNTIME74-ARM64-b759f35855e8.json').read_text());assert build['status']=='PASS_OFFLINE_PRODUCTION_RUNTIME_BUILD'
assert all(hashlib.sha256((W/k).read_bytes()).hexdigest()==v for k,v in build['pins'].items())
raw=subprocess.check_output(D+['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw))as tf:
 members=[x for x in tf if x.isfile()];assert len(members)==1;binary=tf.extractfile(members[0]).read()
files={'app/'+n:(W/'rebuild/app'/n).read_bytes()for n in ['persediaan_web.py','pajak_web.py','pajak_tampilan.py']};files['bin/lajur-api']=binary
files.update({'frontend/dist/'+p.relative_to(W/'frontend/dist').as_posix():p.read_bytes()for p in(W/'frontend/dist').rglob('*')if p.is_file()})
pins={k:v for k,v in r['source_manifest'].items()if not k.startswith('frontend/dist/')};pins.update({k:hashlib.sha256(v).hexdigest()for k,v in files.items()})
result=dict(r,status='INTENT_INTEGRATED97_REFRESH',previous_runtime='HTTP-AVAILABILITY-FINAL.json',profile='production Cargo release, native PostgreSQL18.7, synthetic only',binary_sha256=hashlib.sha256(binary).hexdigest(),business_commands_replayed=False)
def save():o.write_text(json.dumps(result,indent=2)+'\n')
def run(args,body=None,timeout=45):
 p=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout);assert p.returncode==0,p.stderr.decode()[-1600:];return p.stdout
save()
parsed=ast.parse((W/'tests/direct_return74/refresh_presentation_runtime.py').read_text());stop=next(n.value.value for n in parsed.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='stop'for t in n.targets))
stop=stop.replace('presentation-before-v3','presentation-before-integration97').replace("['aset_gate62.py','aset_otomasi63.py']","['persediaan_web.py','pajak_web.py']").replace('dist-before-presentation3','dist-before-integration97')
result['drain']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',stop],json.dumps(r).encode(),timeout=60));save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as tf:
 for name,data in files.items():
  e=tarfile.TarInfo(name);e.size=len(data);e.mode=0o755 if name=='bin/lajur-api'else 0o644;tf.addfile(e,io.BytesIO(data))
run(['exec','-i',cid,'tar','-C','/app','-xf','-'],stream.getvalue())
verify="from pathlib import Path;import sys,json,hashlib;p=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app')/k).read_bytes()).hexdigest()==v for k,v in p.items())"
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],json.dumps(pins).encode());result.update(source_manifest=pins,source_sha256=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest());save()
P=W.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b');assert all(flags['LAJUR_'+n+'_RUNNER_ENABLED']=='0'for n in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text()
replacements={"root=Path('/tmp/lajur-native68/runtime')":"root=Path('/tmp/lajur-native68/runtime74')","out=root/'supervisor-start3.json'":"out=root/'supervisor-start-integration97.json'","LAJUR_DB_NAME='lajur_penerimaan68_native'":"LAJUR_DB_NAME='postgres'","supervisor3.private.log":"supervisor-integration97.private.log"," assert not any(k.startswith(('RAILWAY_','PG'))for k in env)":" assert not any(k.startswith('PG')for k in env)","env.update(flags);":"env.update(flags);env['LAJUR_SYSTEM_PASSWORDS_JSON']=json.dumps({k:v for k,v in auth['db_passwords'].items()if k.startswith('lajur_sistem_')});"}
for old,new in replacements.items():assert child.count(old)==1;child=child.replace(old,new)
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=45)
result.update(json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime74/supervisor-start-integration97.json'])));save();print(json.dumps({k:v for k,v in result.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
