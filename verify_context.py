"""Verify self-contained build inputs; no network or executable wheel content."""
import hashlib,json
from pathlib import Path,PurePosixPath

HERE=Path(__file__).resolve().parent
SOURCE_PIN='2dc89b4e73b3475a3b71fb84d1ecb9c916b7e4ccac98e1e2385d7e27e151ea05'
ALLOWLIST_PIN='48c8327eebeae7b89c003dcbe77790d49544014242f3a475f27d95c10fa1fac1'
INPUTS_PIN='b7b540cee11426199acf18141784cb97d22af092c93f48eaddf809d180100c45'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def checked_files(root,rows):
 if root.is_symlink() or not root.is_dir():raise ValueError('directory_missing')
 expected={}
 for row in rows:
  name=row['path']; part=PurePosixPath(name)
  if part.is_absolute() or '..' in part.parts or not part.parts or name in expected:raise ValueError('unsafe_or_duplicate')
  if any(x.startswith(('synthetic_','fixture_','test_','.env')) or x in ('__pycache__','.git','review_migrations') for x in part.parts):raise ValueError('forbidden_path')
  expected[name]=row['sha256']
 actual=set()
 for p in root.rglob('*'):
  if p.is_symlink():raise ValueError('symlink')
  if p.is_file():actual.add(p.relative_to(root).as_posix())
 if actual!=set(expected):raise ValueError('file_set')
 for name,digest in expected.items():
  if sha(root/name)!=digest:raise ValueError('file_hash')
def verify(root=HERE):
 if sha(root/'SOURCE-CANDIDATE.json')!=SOURCE_PIN:raise ValueError('source_manifest_hash')
 if sha(root/'runtime-allowlist.json')!=ALLOWLIST_PIN or sha(root/'inputs.json')!=INPUTS_PIN:raise ValueError('manifest_hash')
 manifest=json.loads((root/'runtime-allowlist.json').read_bytes());inputs=json.loads((root/'inputs.json').read_bytes())
 if manifest['source_manifest_sha256']!=SOURCE_PIN or inputs['source_manifest_sha256']!=SOURCE_PIN or inputs['hosted_ready'] is not False or inputs['platform']!='linux/amd64':raise ValueError('scope')
 if sha(root/'requirements-linux.lock')!=inputs['application_lock_sha256'] or sha(root/'server-requirements.review.lock')!=inputs['server_lock_sha256']:raise ValueError('lock_hash')
 checked_files(root/'runtime',manifest['files'])
 checked_files(root/'wheelhouse',[{'path':x['filename'],'sha256':x['sha256']} for x in inputs['wheels']])
if __name__=='__main__':verify();print('review context inputs verified; no runtime or image claim')
