"""Keep full unique QA privately; commit a reviewable hash manifest/summary."""
import hashlib,json,os,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'EVIDENCE-ARCHIVE-MANIFEST.json';assert not out.exists()
files=sorted(p for p in F.rglob('*')if p.is_file());assert all(not p.is_symlink()for p in files)
private=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';path=private/'paket-pemasok-lot71-72-qa-final5a.tar.gz';assert private.is_dir()and not path.exists()
rows=[]
for p in files:
 raw=p.read_bytes();row=dict(path=p.relative_to(ROOT).as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
 if p.suffix=='.json':
  try:
   value=json.loads(raw)
   if isinstance(value,dict):row['status']=value.get('status','NO_STATUS_FIELD')
  except(json.JSONDecodeError,UnicodeDecodeError):row['status']='NOT_JSON_DOCUMENT'
 rows.append(row)
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'wb')as stream:
 with tarfile.open(fileobj=stream,mode='w:gz')as t:
  for p in files:t.add(p,arcname=p.relative_to(ROOT).as_posix(),recursive=False)
 stream.flush();os.fsync(stream.fileno())
expected={r['path']:r for r in rows};seen=set()
with tarfile.open(path,'r:gz')as t:
 for m in t:
  assert m.isfile()and m.name in expected and m.name not in seen
  assert hashlib.sha256(t.extractfile(m).read()).hexdigest()==expected[m.name]['sha256'];seen.add(m.name)
assert seen==set(expected)
out.write_text(json.dumps(dict(status='PASS_ALL_UNIQUE_QA_ARCHIVED_BYTE_VERIFIED',archive_path=str(path),archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),archive_bytes=path.stat().st_size,files=rows,originals_retained=True,beta_changes=False,notes=['Full original evidence stays in this workspace and private archive; no failed receipt rewritten','Only condensed summaries/source seals/screenshots selected for commit; not a hosted or full-CI pass']),indent=2)+'\n')
print('PASS private archive:',len(rows),'files',sum(x['bytes']for x in rows),'original bytes;',path.stat().st_size,'archived bytes')
