"""Callback path for the ONE integrator-owned fixture; never provisions data or roles."""
import hashlib,importlib.util,json,os
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID
SIGNATURES=(
 'lajur.jalankan_susut_aset62(uuid,integer,integer,uuid)',
 'lajur.aset_susut_jatuh_tempo62(integer,uuid[])',
 'lajur._sumber_nomor_jurnal37(uuid,uuid)',
)
STAGES=('verify_schema75_readonly','verify_projection_component')
META="""SELECT pg_get_functiondef(p.oid),r.rolname,
 (SELECT coalesce(jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,
  pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)ORDER BY CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,
  pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable),'[]')FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a)
 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner WHERE p.oid=to_regprocedure(%s)"""

def capture_bridge_metadata(connection):
 if os.getenv('LAJUR_NATIVE_SCOPE')!='OWNED_ACTIONS_SOCKET_ONLY'or not os.getenv('GITHUB_RUN_ID','').isdigit()or any(k.startswith('RAILWAY_')for k in os.environ):raise PermissionError('Owned native fixture only')
 if connection.execute("SELECT current_setting('server_version_num'),inet_server_addr()IS NULL").fetchone()!=('180007',True):raise PermissionError('Exact native socket fixture required')
 entries={}
 for signature in SIGNATURES:
  row=connection.execute(META,(signature,)).fetchone()
  if row is None or row[1]!='lajur_pilot_owner':raise ValueError('Canonical function metadata missing')
  definition,owner,acl=row;entries[signature]=dict(definition=definition,sha256=hashlib.sha256(definition.encode()).hexdigest(),owner=owner,acl=acl)
 value=dict(base_sha='1308f6f714f8dc7afa482610ac80d4ef99113ece',functions=entries)
 return value,hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Callbacks:
 def __init__(self,root,*,expected_sha256,connection_factory,companies):
  self.root=Path(root).resolve();self.path=self.root/'rebuild/qa/reports108/shared_fixture_caller.py';self.pin=expected_sha256
  self.connect=connection_factory;self.companies=companies;self.module=None
  if set(companies)!={'lajur_pilot_a','lajur_pilot_b'}or any(type(v)is not UUID for v in companies.values()):raise ValueError('Known synthetic companies required')
 @contextmanager
 def staff_rr(self,role):
  if role not in self.companies:raise PermissionError('Callback staff roles only')
  c=self.connect(role)
  try:
   if int(c.info.transaction_status)!=0:raise PermissionError('Fresh owned staff connection required')
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   row=c.execute("""SELECT session_user::text,current_user::text,NOT r.rolsuper AND NOT r.rolbypassrls,
    current_setting('transaction_isolation'),current_setting('transaction_read_only'),k.perusahaan_id
    FROM lajur.konteks()k JOIN pg_roles r ON r.rolname=session_user""").fetchall()
   if row!=[(role,role,True,'repeatable read','on',self.companies[role])]:raise PermissionError('Genuine tenant RR/RO context required')
   yield c
  finally:
   try:c.execute('ROLLBACK')
   finally:c.close()
 def run(self,stage,receipt,*,required):
  if stage not in STAGES:raise ValueError('Unknown fixture callback stage')
  if type(receipt)is not dict or UUID(receipt.get('company_id',''))not in self.companies.values():raise PermissionError('Receipt belongs to another fixture company')
  if not self.path.exists():
   if required:raise ValueError('Required caller callback missing')
   return dict(stage=stage,status='NOT_PROVIDED_NOT_VERIFIED')
  if self.path.is_symlink()or self.path.resolve().parent!=(self.root/'rebuild/qa/reports108'):raise PermissionError('Callback source path changed')
  raw=self.path.read_bytes()
  if not self.pin or hashlib.sha256(raw).hexdigest()!=self.pin:raise ValueError('Reviewed callback pin missing or stale')
  if self.module is None:
   spec=importlib.util.spec_from_file_location('lajur_next108_reviewed_callbacks',self.path);self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
  method=getattr(self.module,stage,None)
  if not callable(method):raise ValueError('Required callback method missing')
  result=method(self.staff_rr,receipt)
  if type(result)is not dict or result.get('status')!='DRAFT'or result.get('coverage')!='PARTIAL'or result.get('release_ready')is not False or result.get('combined_successor_http_ready')is not False or type(result.get('checks'))is not list or not result['checks']or any(type(x)is not dict or x.get('status')!='PASS'for x in result['checks']):raise ValueError('Caller result is not a verified nonempty delta')
  return dict(stage=stage,status='VERIFIED_CALLER_DELTA',source_sha256=self.pin,receipt_sha256=hashlib.sha256(json.dumps(receipt,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest(),result=result)
