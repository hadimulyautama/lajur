# Private successor76 candidate. Exact reviewed75 owner/physical/receipt protocol
# is retained; only namespace, action and immutable artifact pins change.
# Not wired to pg-start or Docker activation. No new connection/permission path.
"""Opt-in, local-owner76 operator. Not imported by web or wired to startup yet.
The same sealed psql artifact and native maintenance lease are mandatory.
No SSH/TCP principal, readonly reset, arbitrary SQL, or unattended takeover.
"""
from __future__ import annotations
import hashlib,json,os,re,stat,subprocess,time
from pathlib import Path
from uuid import UUID
MANIFEST_SHA='4399c643312a6f77a0445732950f685173edc4bb66c6901b0381fdd46b9e6ca8'
SQL_SHA='94f3dbb969cff4702a4e89e9d47edd3dc064af461b88538de1aef5e0fb9d8b53'
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
TARGET={'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b','RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6','RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql'}
class StartupHeld(RuntimeError):pass
def need(ok,message):
 if not ok:raise StartupHeld(message)
def secure_dir(path):
 need(not path.is_symlink(),'Symlink state directory')
 if not path.exists():path.mkdir(mode=0o700)
 s=path.stat();need(stat.S_ISDIR(s.st_mode)and s.st_uid==os.geteuid()and stat.S_IMODE(s.st_mode)==0o700,'Foreign or insecure state directory')
def load_artifact(path):
 raw=(path/'manifest.json').read_bytes();need(hashlib.sha256(raw).hexdigest()==MANIFEST_SHA,'Unsealed manifest')
 manifest=json.loads(raw);sql=(path/'approved76.psql').read_bytes()
 need(manifest['sql_sha256']==SQL_SHA and manifest['core_sha256']==CORE_SHA and hashlib.sha256(sql).hexdigest()==SQL_SHA,'Unsealed SQL or owner protocol')
 return manifest,sql
def state(c,m):
 rows=[list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
 for label in ('target','source'):
  if rows==sorted(m[label+'_rows']):
   for condition in m[label+'_conditions']:
    if c.execute('SELECT('+condition+')').fetchone()!=(False,):return 'UNKNOWN'
   return label.upper()
 return 'UNKNOWN'
def guard(core,c):
 core.physical(c);core.require_mutex(c)
 need(c.execute("SELECT current_setting('listen_addresses'),pg_is_in_recovery()").fetchone()==('',False),'Operator requires socket-only startup before listeners')
 need(core.database_overrides(c)==[]and c.execute('SHOW transaction_read_only').fetchone()==('off',),'Unresolved readonly state')
 need(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction exists')
 need(c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,),'Another database client is active')
def facts(core,c,deadline):
 snapshot=core.read_snapshot(c,deadline)
 snapshot['system_security']=core.system_security41(c)
 return snapshot
def same_facts(before,after):
 # Exactly the closed migration registry changes; canonical facts and sequences do not.
 a={k:v for k,v in before['tables'].items()if k!='migrasi_modul'}
 need(all(after['tables'].get(k)==v for k,v in a.items()),'Historical data changed')
 need(before['sequences']==after['sequences'],'Historical sequences changed')
 need(before['system_security']==after['system_security'],'System identity/authority changed')
def execute76(core,artifact,state_root,operation,candidate):
 need(str(UUID(operation))==operation and re.fullmatch('[0-9a-f]{40}',candidate),'Invalid deployment operation identity')
 need(hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest()==CORE_SHA,'Maintenance source changed')
 m,sql=load_artifact(artifact);deadline=time.monotonic()+90
 secure_dir(core.GLOBAL_OWNER.parent);secure_dir(state_root)
 out=state_root/operation;c=None
 try:
  c=core.connect();core.acquire_mutex(c,min(deadline,time.monotonic()+5));guard(core,c)
  observed=state(c,m)
  need(observed!='UNKNOWN','Unknown/partial schema; no migration attempted')
  # Reconciliation must precede any SQL invocation, and never acquires foreign ownership.
  if core.GLOBAL_OWNER.exists():
   own=json.loads(core.GLOBAL_OWNER.read_text())
   need(own.get('kind')=='approved76_no_freeze'and own.get('operation')==operation and own.get('out')==str(out.resolve())and own.get('candidate')==candidate and own.get('sql_sha256')==SQL_SHA,'Foreign/unresolved durable maintenance')
   need(observed=='TARGET'and(out/'before.json').is_file()and(out/'intent.json').is_file(),'Uncertain source operation; manual reconciliation required')
   intent=json.loads((out/'intent.json').read_text());need(intent==dict(operation=operation,candidate=candidate,sql_sha256=SQL_SHA),'Intent identity mismatch')
   same_facts(json.loads((out/'before.json').read_text()),facts(core,c,deadline))
   if not(out/'committed.json').exists():core.record(out/'committed.json',dict(operation=operation,candidate=candidate,status='COMMITTED_RECONCILED_NO_REPLAY',sql_sha256=SQL_SHA))
   core._release_claim(out,own)
   return dict(status='COMMITTED_RECONCILED_NO_REPLAY',sql_invoked=False)
  if observed=='TARGET':
   if out.exists():
    secure_dir(out)
    receipt=out/'committed.json'if(out/'committed.json').is_file()else out/'verified-noop.json'
    need(receipt.is_file(),'Existing unverified target receipt')
    saved=json.loads(receipt.read_text())
    need(all(saved.get(k)==v for k,v in dict(operation=operation,candidate=candidate,sql_sha256=SQL_SHA).items()),'Foreign target receipt identity')
   else:
    secure_dir(out);core.record(out/'verified-noop.json',dict(operation=operation,candidate=candidate,sql_sha256=SQL_SHA))
   return dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False)
  need(not out.exists(),'Existing source-state receipt; no automatic retry')
  secure_dir(out)
  own=dict(kind='approved76_no_freeze',operation=operation,candidate=candidate,sql_sha256=SQL_SHA,prior='NO_READONLY_CHANGE',physical=list(core.PHYSICAL),out=str(out.resolve()))
  core.record(core.GLOBAL_OWNER,own)
  before=facts(core,c,deadline);core.record(out/'before.json',before)
  core.record(out/'intent.json',dict(operation=operation,candidate=candidate,sql_sha256=SQL_SHA))
  core.check_time(deadline)
  r=subprocess.run(['/usr/lib/postgresql/18/bin/psql','-X','-w','-qAt','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],input=sql,capture_output=True,env={},timeout=max(.1,deadline-time.monotonic()))
  # The child session is gone; all subsequent state is freshly read under the lease.
  guard(core,c);observed=state(c,m)
  if observed=='TARGET':
   same_facts(before,facts(core,c,deadline))
   status='COMMITTED_VERIFIED'if r.returncode==0 else'COMMITTED_RECONCILED_NO_REPLAY'
   core.record(out/'committed.json',dict(operation=operation,candidate=candidate,status=status,sql_sha256=SQL_SHA))
   core._release_claim(out,own)
   return dict(status=status,sql_invoked=True)
  if observed=='SOURCE':
   same_facts(before,facts(core,c,deadline))
   core.record(out/'rolled-back.json',dict(operation=operation,status='SOURCE_ROLLBACK_VERIFIED',sql_sha256=SQL_SHA))
   core._release_claim(out,own)
   raise StartupHeld('Migration failed; source rollback verified; no automatic retry')
  raise StartupHeld('Uncertain migration outcome; retain durable claim and stop')
 finally:
  if c is not None:c.close()
def main():
 need(all(os.environ.get(k)==v for k,v in TARGET.items()),'Wrong Railway target')
 need(os.path.ismount('/var/lib/postgresql'),'Missing existing volume')
 candidate=os.environ.get('RAILWAY_GIT_COMMIT_SHA','')
 need(candidate==os.environ.get('LAJUR_MIGRATION76_EXPECTED_SHA')and re.fullmatch('[0-9a-f]{40}',candidate),'Unapproved image SHA')
 need(os.environ.get('LAJUR_PILOT_ACTION')=='apply-reviewed76'and os.environ.get('RAILWAY_DEPLOYMENT_ID'),'Migration not explicitly activated')
 from app import migration_ownership_core as core
 need(core.GLOBAL_OWNER==Path('/var/lib/postgresql/lajur-maintenance/owner.json'),'Wrong durable owner namespace')
 root=core.GLOBAL_OWNER.parent/'approved76';secure_dir(core.GLOBAL_OWNER.parent)
 result=execute76(core,Path('/app/approved76'),root,os.environ.get('LAJUR_MIGRATION76_OPERATION',''),candidate)
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
