"""Copy exact public cached dependencies to owned fixture; no package downloads.
No changes to protected source runtime, requirements or database privileges.
"""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());old=json.loads((Q/'HTTP74-RUNTIME-START.json').read_text());assert old['status']=='FAIL_STOP_RECONCILE'and old['container']==m['container'];o=Q/'HTTP74-DEPENDENCY-REPAIR.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];src='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5';cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
check='''from pathlib import Path
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  args=(p/'cmdline').read_bytes().decode().split(chr(0));state=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
  assert state=='Z'or not('/app/start.py'in args or'app.main:app'in args or'/app/bin/lajur-api'in args),'App still active; do not replace dependencies'
 except(FileNotFoundError,PermissionError):pass
''';subprocess.run(d+['exec',cid,'/usr/local/bin/python','-B','-c',check],capture_output=True,check=True,timeout=15)
raw=subprocess.check_output(d+['exec',src,'tar','--exclude=__pycache__','-C','/tmp/qa-deps','-cf','-','.'],timeout=30);assert len(raw)<80*1024**2;pins={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 for member in t:
  p=Path(member.name);assert not p.is_absolute()and'..'not in p.parts and(member.isfile()or member.isdir())and(not member.name.endswith(('.private','.key','.pem'))or member.name=='./certifi/cacert.pem')
  if member.isfile():
   value=t.extractfile(member).read()
   if member.name=='./certifi/cacert.pem':assert b'-----BEGIN CERTIFICATE-----'in value and b'PRIVATE KEY'not in value and len(value)<1024*1024
   pins[member.name]=hashlib.sha256(value).hexdigest()
assert './uvicorn/__init__.py'in pins and './fastapi/__init__.py'in pins
r=dict(status='INTENT_PUBLIC_CACHED_DEPENDENCY_REPAIR',container=cid,source_container_read_only=src,archive_sha256=hashlib.sha256(raw).hexdigest(),files=len(pins),bytes=len(raw),full_ci=False,beta_touched=False,package_download=False);o.write_text(json.dumps(r,indent=2)+'\n')
subprocess.run(d+['exec',cid,'mkdir','-m','755','/tmp/qa-deps'],capture_output=True,check=True,timeout=15)
subprocess.run(d+['exec','-i',cid,'tar','-C','/tmp/qa-deps','-xf','-'],input=raw,capture_output=True,check=True,timeout=30)
verify='''from pathlib import Path
import sys,json,hashlib,importlib.metadata
p=json.loads(sys.stdin.read());root=Path('/tmp/qa-deps');assert all(hashlib.sha256((root/k).read_bytes()).hexdigest()==v for k,v in p.items());sys.path.insert(0,str(root));import uvicorn,fastapi
assert importlib.metadata.version('uvicorn')=='0.34.0'and importlib.metadata.version('fastapi')=='0.115.6';print(json.dumps(dict(uvicorn='0.34.0',fastapi='0.115.6',exact_files=len(p))))
''';x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],input=json.dumps(pins).encode(),capture_output=True,check=True,timeout=20);r.update(status='PASS_PUBLIC_CACHED_DEPENDENCIES_EXACT',verified=json.loads(x.stdout));o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
