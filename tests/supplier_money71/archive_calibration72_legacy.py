"""Archive+verify one completed superseded calibration; never PGDATA/DB files."""
import hashlib,io,json,os,subprocess,tarfile
from pathlib import Path
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'CALIBRATION9980-PRIVATE-ARCHIVE-CLEANUP.json';assert not out.exists()
cid='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5';name='lajur-package72-calibration9980';base='/var/lib/postgresql/'+name
private=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';archive=private/(name+'-superseded.tar');assert private.is_dir()and not archive.exists()
def run(args,data=None):
 p=subprocess.run(DOCKER+args,input=data,capture_output=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stderr.decode()[-1000:])
 return p.stdout
code="""import json,hashlib,os
from pathlib import Path
base=Path('/var/lib/postgresql/lajur-package72-calibration9980');assert base.is_dir()and not base.is_symlink()and base.stat().st_uid==999
for p in Path('/proc').iterdir():
 if p.name.isdigit():
  try:c=(p/'cmdline').read_bytes()
  except(OSError,PermissionError):continue
  assert str(base).encode()+b'/'not in c,'Calibration still running'
files={}
for p in base.rglob('*'):
 assert not p.is_symlink()
 if p.is_file():assert p.stat().st_nlink==1;files[p.relative_to(base).as_posix()]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
r=json.loads((base/'code/phase-003.json').read_text());assert r['status']=='STOP_PACKAGE72_CALIBRATION'and r['global_role_freeze']is False
f=os.statvfs('/var/lib/postgresql');print(json.dumps(dict(files=files,total_bytes=sum(x['bytes']for x in files.values()),free_before=f.f_bavail*f.f_frsize,old_result_status=r['status'])))
"""
# The inventory process contains this path in its own -c argument, so exclude
# itself explicitly; every other process must not execute the old namespace.
code=code.replace("if p.name.isdigit():","if p.name.isdigit()and int(p.name)!=os.getpid():")
s=json.loads(run(['exec','-u','postgres',cid,'/usr/local/bin/python','-B','-c',code]));s.update(status='INTENT_ARCHIVE_VERIFY_BEFORE_EXACT_REMOVAL',container=cid,folder=base,archive=str(archive));out.write_text(json.dumps(s,indent=2)+'\n')
raw=run(['exec','-u','postgres',cid,'tar','-C','/var/lib/postgresql','-cf','-',name]);fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
observed={}
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 for m in t:
  assert m.name==name or m.name.startswith(name+'/');assert m.isdir()or m.isfile()
  if m.isfile():observed[m.name[len(name)+1:]]=dict(bytes=m.size,sha256=hashlib.sha256(t.extractfile(m).read()).hexdigest())
assert observed==s['files']and hashlib.sha256(archive.read_bytes()).hexdigest()==hashlib.sha256(raw).hexdigest();s.update(status='PRIVATE_ARCHIVE_BYTE_VERIFIED',archive_sha256=hashlib.sha256(raw).hexdigest());out.write_text(json.dumps(s,indent=2)+'\n')
remove="""import json,sys,hashlib,os
from pathlib import Path
p=json.load(sys.stdin);base=Path(p['folder']);assert str(base)=='/var/lib/postgresql/lajur-package72-calibration9980'and base.stat().st_uid==999 and not base.is_symlink()
for n,v in p['files'].items():
 f=base/n;assert f.is_file()and not f.is_symlink()and f.stat().st_nlink==1 and f.stat().st_size==v['bytes']and hashlib.sha256(f.read_bytes()).hexdigest()==v['sha256']
for n in p['files']:(base/n).unlink()
for d in sorted((q for q in base.rglob('*')if q.is_dir()),key=lambda x:len(x.parts),reverse=True):d.rmdir()
base.rmdir();f=os.statvfs('/var/lib/postgresql');print(json.dumps(dict(free_after=f.f_bavail*f.f_frsize,folder_absent=not base.exists())))
"""
s.update(json.loads(run(['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',remove],json.dumps(s).encode())));s['status']='PASS_ARCHIVED_VERIFIED_EXACT_CALIBRATION_FILES_REMOVED';out.write_text(json.dumps(s,indent=2)+'\n');print(json.dumps({k:v for k,v in s.items()if k!='files'}))
