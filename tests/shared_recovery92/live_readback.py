"""Read-only official Railway web scope; no DB sessions, secrets or writes."""
from pathlib import Path
import json,base64,subprocess,shlex,os,hashlib
R=Path(__file__).resolve().parents[2];Q=R/'docs/qa/shared_recovery92';OUT=Q/'LIVE-RUNTIME-v2.json';assert not OUT.exists(),'Reconcile stored result before retry'
sha='28b1ab63b6a9a49bb23f8f06c3b7baa6eb0650be';dep='c6c469d2-6770-4be8-90e8-789ae4b7f343';files={str(p.relative_to(R/'frontend/dist')):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((R/'frontend/dist').rglob('*'))if p.is_file()};expected=dict(commit=sha,deployment=dep,bundles=files)
code='''import os,json,hashlib
from pathlib import Path
x=json.loads(__import__('base64').b64decode('PAYLOAD'))
flags=['LAJUR_RECEIVING_ENABLED','LAJUR_PURCHASING69_ENABLED','LAJUR_PURCHASING69_POSTING','LAJUR_PURCHASING70_ENABLED','LAJUR_PURCHASING70_POSTING','LAJUR_SUPPLIER_MONEY71_ENABLED','LAJUR_SUPPLIER_MONEY71_POSTING','LAJUR_PHYSICAL_LOTS72_ENABLED','LAJUR_PHYSICAL_LOTS72_POSTING','LAJUR_BIAYA_DIMUKA_RUNNER_ENABLED','LAJUR_BIAYA_BERULANG_RUNNER_ENABLED','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED','LAJUR_ASET_SUSUT_RUNNER_ENABLED']
root=Path('/app/frontend/dist');actual={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(root.rglob('*'))if p.is_file()}
r=dict(commit=os.getenv('RAILWAY_GIT_COMMIT_SHA'),deployment=os.getenv('RAILWAY_DEPLOYMENT_ID'),uid=os.geteuid(),bundle_count=len(actual),bundle_match=actual==x['bundles'],public_flags={k:os.getenv(k)=='1'for k in flags})
processes={'supervisor':[],'web':[],'rust':[]}
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:a=(p/'cmdline').read_bytes().split(bytes([0]))
 except OSError:continue
 if not any(v in a for v in [b'/app/start.py',b'app.main:app',b'/app/bin/lajur-api']):continue
 uid=next(v for v in(p/'status').read_text().splitlines()if v.startswith('Uid:')).split()[1:]
 if b'/app/start.py'in a:processes['supervisor'].append(uid)
 if b'app.main:app'in a:processes['web'].append(uid)
 if b'/app/bin/lajur-api'in a:processes['rust'].append(uid)
r['processes']=processes
print(json.dumps(r))
assert r['commit']==x['commit']and r['deployment']==x['deployment']and r['bundle_match']and all(r['public_flags'].values())and all(len(v)==1 and v[0]==['65532']*4 for v in processes.values())
'''.replace('PAYLOAD',base64.b64encode(json.dumps(expected).encode()).decode())
remote='exec(__import__("base64").b64decode("'+base64.b64encode(code.encode()).decode()+'"))'
env=dict(os.environ,RAILWAY_CALLER='skill:use-railway@1.3.5',RAILWAY_AGENT_SESSION='lajur-shared-recovery92-20261210')
args=['/Users/wahidnurhani/.nvm/versions/node/v20.20.2/bin/railway','ssh','--project','5518c07b-e1c9-4876-ae5c-89ac304ca476','--environment','d88245f4-e0cc-4040-83ea-4ea6406ff50b','--service','f5691230-a590-4b31-aa3a-374a4d10633c','--','python','-B','-c',remote]
OUT.write_text(json.dumps(dict(status='INTENT_READONLY_RUNTIME_READBACK',expected=expected,full_ci=False),indent=2)+'\n')
p=subprocess.run(args,env=env,capture_output=True,text=True,timeout=45);(Q/'SSH-v2.stdout.log').write_text(p.stdout);(Q/'SSH-v2.stderr.log').write_text(p.stderr)
result=dict(status='PASS_READONLY_RUNTIME'if p.returncode==0 else'FAIL_READBACK_RECONCILE',exit=p.returncode,stdout_sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest(),full_ci=False)
try:result['observed']=json.loads(p.stdout.strip().splitlines()[-1])
except (ValueError,IndexError):result['observed']=None

if result['observed'] is None:result['status']='FAIL_NO_REMOTE_JSON';result['exit']=1
OUT.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));raise SystemExit(result['exit'])
