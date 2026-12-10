"""Retire ONLY three completed owned QA containers after full cold-file archive.
Source+target logical dumps and QA receipts were already archived and retained.
The new cold archive additionally preserves every regular PG-volume file exactly.
No other container, image, volume, DB, user process, or hosted target is touched.
"""
import hashlib,json,os,subprocess,tarfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';A=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';D=['/usr/local/bin/docker','--context','desktop-linux']
out=F/'COMPLETED-CAPACITY-COLD-ARCHIVE.json';assert not out.exists()
old=json.loads((A/'CAPACITY72-ARCHIVED-BEFORE-IDLE.json').read_text());idle=json.loads((A/'CAPACITY72-PG-IDLE-AFTER-ARCHIVE.json').read_text())
assert old['status']=='PASS_THREE_OWNED_FIXTURES_ARCHIVED_NO_DATA_DELETED'and idle['status']=='PASS_THREE_OWNED_PG_FIXTURES_IDLE_DATA_RETAINED'
ids=[x['container']for x in old['results']];assert len(ids)==3 and ids==[x['container']for x in idle['results']]
assert shutil.disk_usage(A).free>3*1024**3
r=dict(status='INTENT_ARCHIVE_COMPLETED_COLD_FIXTURES',results=[],other_containers_touched=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def hashfile(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
 return h.hexdigest()
code='''from pathlib import Path
import hashlib,json
root=Path('/var/lib/postgresql');assert root.is_dir()
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  a=(p/'cmdline').read_bytes().decode().split(chr(0));st=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
  assert st=='Z'or not a or not a[0].endswith(('/postgres','/postmaster','/pg_ctl')),'PostgreSQL is not cold'
 except(FileNotFoundError,PermissionError):pass
assert not list(root.rglob('postmaster.pid'))
rows={}
for p in sorted(root.rglob('*')):
 assert not p.is_symlink(),'Cold archive does not silently follow external tablespaces'
 if p.is_file():
  h=hashlib.sha256()
  with p.open('rb')as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  rows[str(p.relative_to(root))]=dict(bytes=p.stat().st_size,sha256=h.hexdigest())
assert any(p.endswith('PG_VERSION')for p in rows)and any(p.endswith('global/pg_control')for p in rows)
print(json.dumps(rows,sort_keys=True))'''
save()
for prior in old['results']:
 cid=prior['container'];meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0]
 assert meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'
 assert meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.fixture']=='synthetic'
 assert hashfile(Path(prior['archive']))==prior['archive_sha256']
 files=json.loads(subprocess.check_output(D+['exec','-u','0',cid,'/usr/local/bin/python','-B','-c',code]))
 archive=A/('capacity72-'+cid[:12]+'-cold-pgdata.tar');assert not archive.exists()
 entry=dict(container=cid,status='INTENT_COLD_ARCHIVE',archive=str(archive),files=len(files),source_bytes=sum(x['bytes']for x in files.values()),logical_archive_verified=True);r['results'].append(entry);save()
 fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb')as stream:
  q=subprocess.run(D+['exec','-u','0',cid,'tar','-C','/var/lib/postgresql','-cf','-','.'],stdout=stream,stderr=subprocess.PIPE,timeout=55);stream.flush();os.fsync(stream.fileno())
 assert q.returncode==0,q.stderr.decode()[-500:]
 observed={}
 with tarfile.open(archive,'r:')as tf:
  for m in tf:
   if m.isdir():continue
   assert m.isfile()and not m.name.startswith('/')and '..'not in Path(m.name).parts
   key=m.name.removeprefix('./');h=hashlib.sha256();f=tf.extractfile(m)
   for b in iter(lambda:f.read(1024**2),b''):h.update(b)
   observed[key]=dict(bytes=m.size,sha256=h.hexdigest())
 assert observed==files,'Cold archive differs from source files'
 # Prove the cold source stayed identical through archival.
 assert json.loads(subprocess.check_output(D+['exec','-u','0',cid,'/usr/local/bin/python','-B','-c',code]))==files
 manifest=archive.with_suffix('.manifest.json');assert not manifest.exists();manifest.write_text(json.dumps(files,sort_keys=True)+'\n');manifest.chmod(0o600)
 entry.update(status='COLD_ARCHIVE_EXACT_ALL_FILES',archive_sha256=hashfile(archive),archive_bytes=archive.stat().st_size,manifest_sha256=hashfile(manifest));save()
 # Stopping releases tmpfs memory; its exact contents are retained above.
 entry['status']='INTENT_STOP_ONLY_ARCHIVED_COMPLETED_CONTAINER';save()
 q=subprocess.run(D+['stop','--time','5',cid],capture_output=True,text=True,timeout=15);assert q.returncode==0,q.stderr
 state=json.loads(subprocess.check_output(D+['inspect','--format','{{json .State}}',cid]));assert not state['Running']
 entry.update(status='PASS_COMPLETED_CONTAINER_STOPPED_COLD_DATA_RETAINED',container_removed=False,data_recovery='Cold archive exact + original logical source/target dumps and QA evidence retained');save()
r['status']='PASS_THREE_COMPLETED_FIXTURES_COLD_ARCHIVED_MEMORY_RELEASED';save();print(json.dumps(dict(status=r['status'],containers=len(r['results']),cold_archive_bytes=sum(x['archive_bytes']for x in r['results']),no_beta=True)))
