"""Snapshot fixed Railway env inputs into a private worker-owned directory.

Values are data only. Trust anchors remain release-owned code. Private signing
keys are neither accepted nor needed. Missing approval remains fail-closed.
"""
import base64,os,shutil,tempfile
from pathlib import Path
from deployment_evidence import _json

_CONFIG={'LAJUR_CONFIG_JSON_B64':'config.json','LAJUR_CONFIG_SIGNATURE_B64':'config.sig','LAJUR_CONFIG_SIGNER_B64':'signer.pem','LAJUR_DATABASE_CA_B64':'ca.pem'}
_PROOFS={'LAJUR_APPROVAL_JSON_B64':'approval.json','LAJUR_APPROVAL_SIGNATURE_B64':'approval.sig','LAJUR_APPROVAL_SIGNER_B64':'signer.pem','LAJUR_MIGRATION_RECEIPT_B64':'migration-receipt.json','LAJUR_BACKUP_RECEIPT_B64':'backup-receipt.json','LAJUR_RESTORE_RECEIPT_B64':'restore-receipt.json','LAJUR_INGRESS_RECEIPT_B64':'ingress-receipt.json'}

def _decode(values,key,required):
 value=values.get(key)
 if value is None and not required:return None
 if type(value) is not str or not value or len(value)>180000:raise ValueError
 data=base64.b64decode(value.encode('ascii'),validate=True)
 if not data or len(data)>131072:raise ValueError
 return data

def _write(directory,name,data):
 fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
 with os.fdopen(fd,'wb') as f:f.write(data)
 os.chmod(directory/name,0o400)

class PrivateInputs:
 def __init__(self,root):
  self.root=root;self.config=root/'config';self.secrets=root/'secrets';self.approval=root/'approval';self.owner=os.geteuid();self.group=os.getegid()
 def cleanup(self):
  try:
   if self.root.is_symlink() or not self.root.name.startswith('lajur-runtime-') or self.root.parent!=Path('/tmp'):return
   for d in (self.root,self.config,self.secrets,self.approval):
    if d.is_dir() and not d.is_symlink():os.chmod(d,0o700)
   shutil.rmtree(self.root)
  except OSError:pass

def materialize(values):
 """No network; returns only paths to owned ephemeral inputs, never values."""
 state=None
 try:
  if os.geteuid()==0 or not hasattr(os,'O_NOFOLLOW'):raise ValueError
  root=Path(tempfile.mkdtemp(prefix='lajur-runtime-',dir='/tmp'));state=PrivateInputs(root)
  for d in (state.config,state.secrets,state.approval):d.mkdir(mode=0o700)
  raw={key:_decode(values,key,True) for key in _CONFIG}
  # This parsing chooses only a bounded number of local secret filenames. It is
  # not trusted for identity, role or target; the signed parser runs next.
  obj=_json(raw['LAJUR_CONFIG_JSON_B64']);bindings=obj.get('bindings')
  if type(bindings) is not list or not 1<=len(bindings)<=100:raise ValueError
  for key,name in _CONFIG.items():_write(state.config,name,raw[key])
  for i in range(len(bindings)):
   value=values.get('LAJUR_LEDGER_'+str(i)+'_PASSWORD')
   if type(value) is not str or not value or any(x in value for x in ('\x00','\n','\r')):raise ValueError
   raw_secret=value.encode('utf-8')
   if len(raw_secret)>4096:raise ValueError
   _write(state.secrets,'ledger-'+str(i)+'.secret',raw_secret)
  for key,name in _PROOFS.items():
   data=_decode(values,key,False)
   if data is not None:_write(state.approval,name,data)
  for d in (state.config,state.secrets,state.approval,state.root):os.chmod(d,0o500)
  return state
 except Exception:
  if state is not None:state.cleanup()
  raise ValueError('Runtime inputs unavailable') from None
