"""Static-only delta in the owned fixture; backend and DB untouched."""
from pathlib import Path
import json,hashlib,subprocess,io,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';D=['/usr/local/bin/docker','--context','desktop-linux'];r=json.loads((Q/'HTTP-AVAILABILITY-RESUME.json').read_text());m=json.loads((Q/'FIXTURE74-SOURCE73-availability-des11.json').read_text());cid=m['container'];assert r['container']==cid and r['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
files={p.relative_to(W/'frontend/dist').as_posix():p.read_bytes()for p in(W/'frontend/dist').rglob('*')if p.is_file()};assert '.vite/manifest.json'in files
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w')as tf:
 for n,b in files.items():e=tarfile.TarInfo(n);e.size=len(b);e.mode=0o644;tf.addfile(e,io.BytesIO(b))
child="from pathlib import Path;import shutil;root=Path('/app/frontend/dist');assert root.is_dir()and str(root)=='/app/frontend/dist';shutil.rmtree(root);root.mkdir(mode=0o755)"
subprocess.run(D+['exec',cid,'/usr/local/bin/python','-B','-c',child],check=True,capture_output=True)
subprocess.run(D+['exec','-i',cid,'tar','-C','/app/frontend/dist','-xf','-'],input=buf.getvalue(),check=True,capture_output=True)
pins={n:hashlib.sha256(b).hexdigest()for n,b in files.items()}
child="from pathlib import Path;import hashlib,json,sys;p=json.load(sys.stdin);assert all(hashlib.sha256((Path('/app/frontend/dist')/k).read_bytes()).hexdigest()==v for k,v in p.items());print('PASS_STATIC_PINS')"
subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(pins).encode(),check=True,capture_output=True)
r['source_manifest']={k:v for k,v in r['source_manifest'].items()if not k.startswith('frontend/dist/')};r['source_manifest'].update({'frontend/dist/'+k:v for k,v in pins.items()});r['source_sha256']=hashlib.sha256(json.dumps(r['source_manifest'],sort_keys=True).encode()).hexdigest();r['static_delta']='final typed response guard, dated picker fingerprint scope, snapshot label and responsive stock summary';(Q/'HTTP-AVAILABILITY-FINAL.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status='PASS_STATIC_ONLY_REFRESH',runtime_source_sha256=r['source_sha256'],backend_restarted=False,db_touched=False)))
