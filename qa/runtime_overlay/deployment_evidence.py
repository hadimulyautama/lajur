"""Verify server-owned, detached signed deployment/recovery evidence.

A signature authenticates the issuer's statement; it cannot itself prove a
backup is usable or establish a TLS edge. No HTTP value selects inputs. The
caller supplies only fixed values from reviewed server installation code.
"""
import hashlib,json,os,re,stat,subprocess,tempfile,time
from pathlib import Path,PurePosixPath
from uuid import UUID

_HEX=re.compile(r'[0-9a-f]{64}\Z')
class EvidenceUnavailable(Exception):pass

def _hash(data):return hashlib.sha256(data).hexdigest()
def _uuid(x):
 try:return type(x) is str and str(UUID(x))==x
 except (ValueError,TypeError,AttributeError):return False

def _open_dir(path,owner):
 if not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY'):raise ValueError
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:
  s=os.fstat(fd)
  if not stat.S_ISDIR(s.st_mode) or s.st_uid!=owner or s.st_mode & 0o022:raise ValueError
  return fd
 except BaseException:os.close(fd);raise

def _read(root,name,owner,limit=8*1024*1024):
 part=PurePosixPath(name)
 if part.is_absolute() or not part.parts or any(x in ('.','..') for x in part.parts):raise ValueError
 fd=_open_dir(root,owner)
 try:
  for component in part.parts[:-1]:
   child=os.open(component,os.O_RDONLY|os.O_DIRECTORY|getattr(os,'O_NOFOLLOW',0),dir_fd=fd)
   s=os.fstat(child)
   if s.st_uid!=owner or s.st_mode&0o022:os.close(child);raise ValueError
   os.close(fd);fd=child
  child=os.open(part.parts[-1],os.O_RDONLY|getattr(os,'O_NOFOLLOW',0),dir_fd=fd)
  try:
   s=os.fstat(child)
   if not stat.S_ISREG(s.st_mode) or s.st_uid!=owner or s.st_mode&0o022 or s.st_size>limit:raise ValueError
   with os.fdopen(child,'rb') as f:
    child=-1;data=f.read(limit+1)
   if len(data)>limit:raise ValueError
   return data
  finally:
   if child!=-1:os.close(child)
 finally:os.close(fd)

def _json(data):
 def unique(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError
   out[k]=v
  return out
 result=json.loads(data.decode('utf-8'),object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
 if type(result) is not dict:raise ValueError
 return result

def _keys(value,names):
 if type(value) is not dict or set(value)!=set(names):raise ValueError

def _verify_signature(binary,binary_sha,key,key_sha,payload,signature):
 if not all(type(x) is str and _HEX.fullmatch(x) for x in (binary_sha,key_sha)):raise ValueError
 path=Path(binary)
 if not path.is_absolute() or path.is_symlink():raise ValueError
 s=path.stat()
 if not stat.S_ISREG(s.st_mode) or s.st_uid!=0 or s.st_mode&0o022 or _hash(path.read_bytes())!=binary_sha or _hash(key)!=key_sha:raise ValueError
 with tempfile.TemporaryDirectory(prefix='lajur-proof-') as d:
  root=Path(d)
  for name,data in (('key',key),('signature',signature),('payload',payload)):
   fd=os.open(root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'wb') as f:f.write(data)
  result=subprocess.run([str(path),'dgst','-sha256','-verify',str(root/'key'),'-signature',str(root/'signature'),str(root/'payload')],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={'PATH':'/usr/bin:/bin','HOME':d,'LC_ALL':'C'},timeout=5,check=False)
  if result.returncode!=0:raise ValueError

def verify_bundle(*,registry,proof_root,app_root,owner_uid,public_key_sha256,openssl_sha256,migration_sha256,now=None,require_ingress=False,app_owner_uid=None):
 """Return True only for exact signed proofs and runtime bytes; never a route grant."""
 try:
  if type(owner_uid) is not int or owner_uid<0 or not _HEX.fullmatch(migration_sha256 or ''):raise ValueError
  raw=_read(proof_root,'approval.json',owner_uid,32768);signature=_read(proof_root,'approval.sig',owner_uid,8192);key=_read(proof_root,'signer.pem',owner_uid,16384)
  _verify_signature('/usr/bin/openssl',openssl_sha256,key,public_key_sha256,raw,signature)
  p=_json(raw)
  _keys(p,('version','purpose','target_id','generation','migration_sha256','source_sha256','runtime_sha256','launcher_sha256','issued_at','expires_at','migration_receipt_sha256','backup_receipt_sha256','restore_receipt_sha256','ingress_receipt_sha256'))
  if type(p['version']) is not int or p['version']!=1 or p['purpose']!='lajur-manual-pilot' or p['target_id']!=registry.target_id or type(p['generation']) is not int or p['generation']!=registry.generation or p['migration_sha256']!=migration_sha256:raise ValueError
  for name in ('source_sha256','runtime_sha256','launcher_sha256','migration_receipt_sha256','backup_receipt_sha256','restore_receipt_sha256','ingress_receipt_sha256'):
   if type(p[name]) is not str or not _HEX.fullmatch(p[name]):raise ValueError
  clock=int(time.time()) if now is None else now
  if type(clock) is not int or type(p['issued_at']) is not int or type(p['expires_at']) is not int or not (p['issued_at']<=clock<p['expires_at'] and 0<p['expires_at']-p['issued_at']<=7*86400):raise ValueError
  app_owner=owner_uid if app_owner_uid is None else app_owner_uid
  if type(app_owner) is not int or app_owner<0:raise ValueError
  source_raw=_read(app_root,'SOURCE-CANDIDATE.json',app_owner);runtime_raw=_read(app_root,'runtime-allowlist.json',app_owner)
  if _hash(source_raw)!=p['source_sha256'] or _hash(runtime_raw)!=p['runtime_sha256']:raise ValueError
  source=_json(source_raw);runtime=_json(runtime_raw)
  if runtime.get('source_manifest_sha256')!=p['source_sha256']:raise ValueError
  source_files=source.get('files');runtime_files=runtime.get('files')
  if type(source_files) is not list or type(runtime_files) is not list or not source_files or not runtime_files:raise ValueError
  def entries(rows):
   out={}
   for x in rows:
    _keys(x,('path','sha256'));name=x['path'];digest=x['sha256']
    if type(name) is not str or name in out or type(digest) is not str or not _HEX.fullmatch(digest):raise ValueError
    out[name]=digest
   return out
  upstream=entries(source_files);chosen=entries(runtime_files)
  if _hash(_read(app_root,'start.sh',app_owner))!=p['launcher_sha256']:raise ValueError
  actual=set()
  for path in Path(app_root).rglob('*'):
   if path.is_symlink() or not (path.is_dir() or path.is_file()):raise ValueError
   if path.is_file():actual.add(path.relative_to(app_root).as_posix())
  if actual!=set(chosen)|{'SOURCE-CANDIDATE.json','runtime-allowlist.json','start.sh'}:raise ValueError
  for name,digest in chosen.items():
   if upstream.get(name)!=digest or _hash(_read(app_root,name,app_owner))!=digest:raise ValueError
  migration_raw=_read(proof_root,'migration-receipt.json',owner_uid,32768);backup_raw=_read(proof_root,'backup-receipt.json',owner_uid,32768);restore_raw=_read(proof_root,'restore-receipt.json',owner_uid,32768)
  if _hash(migration_raw)!=p['migration_receipt_sha256'] or _hash(backup_raw)!=p['backup_receipt_sha256'] or _hash(restore_raw)!=p['restore_receipt_sha256']:raise ValueError
  m=_json(migration_raw);b=_json(backup_raw);r=_json(restore_raw)
  _keys(m,('version','status','target_id','generation','migration_sha256','completed_at'))
  _keys(b,('version','status','scope','target_id','generation','archive_sha256','completed_at'))
  _keys(r,('version','status','scope','source_target_id','source_generation','restore_target_id','archive_sha256','completed_at','checks'))
  if any(type(x) is not int or x!=1 for x in (m['version'],b['version'],r['version'])) or m['status']!='complete' or b['status']!='complete' or r['status']!='passed' or b['scope']!='lajur-three-schemas' or r['scope']!=b['scope']:raise ValueError
  if m['target_id']!=registry.target_id or type(m['generation']) is not int or m['generation']!=registry.generation or m['migration_sha256']!=migration_sha256:raise ValueError
  if b['target_id']!=registry.target_id or type(b['generation']) is not int or b['generation']!=registry.generation or r['source_target_id']!=registry.target_id or type(r['source_generation']) is not int or r['source_generation']!=registry.generation or not _uuid(r['restore_target_id']) or r['restore_target_id']==registry.target_id:raise ValueError
  if type(b['archive_sha256']) is not str or not _HEX.fullmatch(b['archive_sha256']) or r['archive_sha256']!=b['archive_sha256']:raise ValueError
  if type(m['completed_at']) is not int or type(b['completed_at']) is not int or type(r['completed_at']) is not int or not (m['completed_at']<=b['completed_at'] and clock-30*86400<=b['completed_at']<=r['completed_at']<=p['issued_at']<=clock):raise ValueError
  _keys(r['checks'],('empty_target','catalog','balanced_journals','identity','neighbor_unchanged','no_authority_keys'))
  if any(x is not True for x in r['checks'].values()):raise ValueError
  if type(require_ingress) is not bool:raise ValueError
  if require_ingress:
   raw_ingress=_read(proof_root,'ingress-receipt.json',owner_uid,32768)
   if _hash(raw_ingress)!=p['ingress_receipt_sha256']:raise ValueError
   i=_json(raw_ingress)
   _keys(i,('version','status','profile','target_id','generation','source_sha256','config_sha256','host','checked_at','checks'))
   if (type(i['version']) is not int or i['version']!=1 or i['status']!='passed' or i['profile']!='canonical-browser-v1'
       or i['target_id']!=registry.target_id or type(i['generation']) is not int or i['generation']!=registry.generation
       or i['source_sha256']!=p['source_sha256'] or i['config_sha256']!=registry.config_sha256 or i['host']!=registry.public_host
       or type(i['checked_at']) is not int or not(r['completed_at']<=i['checked_at']<=p['issued_at'])):raise ValueError
   _keys(i['checks'],('https_host','edge_redirect','private_direct_denied','health_host_restricted','forwarding_boundary_verified','csrf_origin_cookie','hsts_exact_host','no_redirect_loop','canonical_redirects'))
   if any(x is not True for x in i['checks'].values()):raise ValueError
  return True
 except Exception:
  raise EvidenceUnavailable('Deployment evidence unavailable') from None
