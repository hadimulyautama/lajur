"""Read a fixed operator-signed registry; never accepts request input."""
import os,re,stat,time
from pathlib import Path
from uuid import UUID
from deployment_evidence import _read,_open_dir,_hash,_json,_keys,_verify_signature
from standalone_target_registry import DedicatedTarget,_validate as _target_check,_NAME
from verified_standalone import Binding,ServerRegistry,_validate

_HOST=re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+\Z')
_UUID=lambda s:type(s) is str and str(UUID(s))==s

def _secret(root,name,owner,service_group):
 fd=_open_dir(root,owner)
 try:
  c=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
  try:
   st=os.fstat(c)
   if (not stat.S_ISREG(st.st_mode) or st.st_uid!=owner or (st.st_mode&0o040 and st.st_gid!=service_group)
       or st.st_mode&0o037 or st.st_size<1 or st.st_size>4096):raise ValueError
   with os.fdopen(c,'rb') as f:c=-1;raw=f.read(4097)
  finally:
   if c!=-1:os.close(c)
 finally:os.close(fd)
 if b'\x00' in raw or b'\n' in raw or b'\r' in raw:raise ValueError
 return raw.decode('utf-8')

def load_signed_registry(*,config_root,secrets_root,owner_uid,service_group,config_key_sha256,openssl_sha256,now=None):
 """Validate signed fixed schema and provide bounded fixed-name secret suppliers."""
 try:
  raw=_read(config_root,'config.json',owner_uid,32768);signature=_read(config_root,'config.sig',owner_uid,8192);key=_read(config_root,'signer.pem',owner_uid,16384)
  _verify_signature('/usr/bin/openssl',openssl_sha256,key,config_key_sha256,raw,signature)
  o=_json(raw);_keys(o,('version','purpose','target_id','generation','host','port','database','ca_sha256','identity_role','public_host','ingress_profile','bindings','issued_at','expires_at'))
  clock=int(time.time()) if now is None else now
  if (type(o['version']) is not int or o['version'] not in (1,2) or o['purpose']!='lajur-manual-pilot-registry'
      or not _UUID(o['target_id']) or type(o['generation']) is not int or o['generation']<1
      or type(clock) is not int or type(o['issued_at']) is not int or type(o['expires_at']) is not int
      or not(o['issued_at']<=clock<o['expires_at'] and 0<o['expires_at']-o['issued_at']<=30*86400)
      or type(o['public_host']) is not str or not _HOST.fullmatch(o['public_host'])
      or o['public_host']=='healthcheck.railway.app' or len(o['public_host'])>253
      or o['ingress_profile']!='canonical-browser-v1'
      or type(o['bindings']) is not list or not 1<=len(o['bindings'])<=100):raise ValueError
  ca_bytes=_read(config_root,'ca.pem',owner_uid,1024*1024)
  if _hash(ca_bytes)!=o['ca_sha256']:raise ValueError
  target=DedicatedTarget(o['host'],o['port'],o['database'],Path(config_root)/'ca.pem',o['ca_sha256']);_target_check(target)
  bindings=[];readers=[]
  for i,b in enumerate(o['bindings']):
   if o['version']==1:
    _keys(b,('actor','company','role'));capability='draft_write'
   else:
    _keys(b,('actor','company','role','capability'));capability=b['capability']
    if capability not in ('draft_write','report_read'):raise ValueError
   if not _UUID(b['actor']) or not _UUID(b['company']) or type(b['role']) is not str or not _NAME.fullmatch(b['role']):raise ValueError
   name='ledger-'+str(i)+'.secret'
   _secret(secrets_root,name,owner_uid,service_group)
   (bindings if capability=='draft_write' else readers).append(Binding(b['actor'],b['company'],b['role'],lambda name=name:_secret(secrets_root,name,owner_uid,service_group)))
  result=ServerRegistry(target,o['target_id'],o['generation'],o['identity_role'],tuple(bindings),Path('/var/lib/lajur'),o['public_host'],o['expires_at'],_hash(raw),tuple(readers))
  _validate(result);return result
 except Exception:
  raise ValueError('Standalone registry unavailable') from None
