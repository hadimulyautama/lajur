"""Private byte-verified raw QA archive; repo keeps manifest/pins/summary only."""
from pathlib import Path
import datetime,hashlib,json,os,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';A=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';out=F/'EVIDENCE-ARCHIVE-MANIFEST.json';assert not out.exists()
paths=sorted(p for p in F.rglob('*')if p.is_file());assert not any(p.suffix in('.key','.pem')or p.name=='auth.private.json'for p in paths)
files={p.relative_to(F).as_posix():dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)for p in paths}
tag=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');archive=A/('payment73-evidence-'+tag+'.tar.gz');assert not archive.exists()
fd=os.open(archive,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'wb')as stream:
 with tarfile.open(fileobj=stream,mode='w:gz')as tf:
  for p in paths:tf.add(p,arcname=p.relative_to(F).as_posix(),recursive=False)
 stream.flush();os.fsync(stream.fileno())
observed={}
with tarfile.open(archive,'r:gz')as tf:
 for m in tf:
  assert m.isfile()and not m.name.startswith('/')and'..'not in Path(m.name).parts
  h=hashlib.sha256();f=tf.extractfile(m)
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
  observed[m.name]=dict(sha256=h.hexdigest(),bytes=m.size)
assert observed==files
for p in paths:assert hashlib.sha256(p.read_bytes()).hexdigest()==files[p.relative_to(F).as_posix()]['sha256']
r=dict(status='PASS_BYTE_VERIFIED_PRIVATE_QA_CHECKPOINT_ARCHIVE',created_utc=tag,archive_path=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size,uncompressed_bytes=sum(x['bytes']for x in files.values()),files=files,scope='Local synthetic QA evidence, not a Beta dump or release approval',phase='Operator rehearsal/release gates still pending')
out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='files'}))
