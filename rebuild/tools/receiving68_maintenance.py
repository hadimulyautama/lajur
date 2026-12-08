"""Goods receiving67->68 maintenance, reusing the frozen four-sequence backup engine."""
from pathlib import Path
import hashlib,json,os,re,sys,time,signal
import aset63_maintenance as shared
CODE=Path('/var/lib/postgresql/lajur-release-receiving68/code')
PARENT_SHA='118f79e97e0ba9b9c05aae4f31ba950483832976549188214e65c3b49849d430'
MODULE=['0068_penerimaan_barang','e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84']
SOURCE_MODULE=['0067_pengadaan_barang_komersial','7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103']
SOURCE_METADATA='b8d3f5d430703b202758477425557d43c0192476490eeace9e4deaec6e6d9147'
TARGET_METADATA='518fb29253fe786a608b5ab4e9e2d9fcd2043f7071d571063ca40db509ec811f'
DELTA_SHA='99297a7a23793125426c5c2cc0ffffe7c18f3217faa43e25176d469a47f7e9ae'
# New pins stay unassigned until root calibrates native67/68 metadata and SQL.
# No database may be opened by run() while any pin remains unassigned.
CHECKS_BEFORE_SHA='4ce1fcbf19f406b62aa4b22f62e3c905f84d20be99f71b474c6824fcc188592c'
CHECKS_AFTER_SHA='d3c8743b0a84dafc8a3405bcda4b75d4bb1cdb066d3fdb509e9852c30516f9b3'
SQL_RENDER_SHA='33e4e0e76d87223c71d4330280c75eb7409dc5ba4ec658a293a360a613dd29ac'
require=shared.require
canonical_sha=shared.canonical_sha
def dependencies():
 return dict(shared.dependencies(),**{'aset63_maintenance.py':PARENT_SHA})
def inherited():
 p=Path(shared.__file__);require(hashlib.sha256(p.read_bytes()).hexdigest()==PARENT_SHA,'Frozen parent operator differs')
 shared.inherited();return shared
def pinned():
 inherited()
 return all(shared.digest(x)for x in(MODULE[1],SOURCE_MODULE[1],CHECKS_BEFORE_SHA,CHECKS_AFTER_SHA,SQL_RENDER_SHA,SOURCE_METADATA,TARGET_METADATA,DELTA_SHA))
def state(c,cfg):
 rows=[list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
 if rows==cfg['modules_before']:mode='SOURCE67';checks=cfg['checks_before']
 elif rows==cfg['modules_after']:mode='COMMITTED68';checks=cfg['checks_after']
 else:return'FOREIGN_OR_PARTIAL_HOLD'
 inherited().inherited()._checks(c,checks,mode)
 return mode
EMPTY_CONTEXTS=frozenset(('konteks_pembelian_anak65','konteks_pajak_anak66'))
NEW_TABLES=frozenset(('nomor_penerimaan_barang68','penerimaan_barang68','versi_penerimaan_barang68','item_penerimaan_barang68','leg_penerimaan_barang68','item_leg_penerimaan68'))
def transition(before,after):
 require(shared.digest(TARGET_METADATA)and shared.digest(DELTA_SHA),'Unpinned successor transition')
 require(shared.metadata_digest(before)==SOURCE_METADATA and shared.metadata_digest(after)==TARGET_METADATA,'Exact source/target metadata differs')
 require(len(before['tables'])==186 and len(after['tables'])==192 and set(after['tables'])==set(before['tables'])|NEW_TABLES and not set(before['tables'])&NEW_TABLES,'Exact186-to192 table membership differs')
 require(before['tables']['migrasi_modul']['count']==64 and after['tables']['migrasi_modul']['count']==65,'Registry64-to65 differs')
 require(EMPTY_CONTEXTS<=set(before['tables']),'Private predecessor contexts missing')
 for name in EMPTY_CONTEXTS:
  require(before['tables'][name]['count']==after['tables'][name]['count']==0,'Private predecessor context was not empty: '+name)
 for name,value in before['tables'].items():
  if name!='migrasi_modul':require(after['tables'][name]==value,'Existing facts changed: '+name)
 empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
 require(all(after['tables'][name]==empty for name in NEW_TABLES),'Six new receiving tables must start empty')
 require(before['sequences']==after['sequences']and set(after['sequences'])==shared.SEQUENCES,'Four raw sequence states changed')
 require(all(before[k]==after[k]for k in('database_locale','data_hash_algorithm')),'Locale/hash contract changed')
 d=shared.metadata_delta(before,after)
 require(set(d)=={'definitions','acl'}and all(set(d[k])=={'removed','added'}for k in d),'Malformed metadata delta')
 require(canonical_sha(d)==DELTA_SHA,'Unreviewed schema or ACL delta')
 return d
def validate(cfg,sql_bytes):
 require(pinned(),'Unpinned successor operator')
 extras={'fixture_attestation'}if cfg.get('kind')=='fixture'else{'target','reader68_on67_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'}
 fields={'kind','status','operation','budget_seconds','rollback_min_reader','modules_before','modules_after','checks_before','checks_after','dependencies','main_sha256','sql_sha256','source_app_sha','source_db_sha','system_bindings_before'}
 require(set(cfg)==fields|extras,'Missing or extra operator configuration')
 require(cfg['kind']in('fixture','beta')and cfg['budget_seconds']==90 and cfg['rollback_min_reader']==MODULE[0],'Scope/budget/minimum reader differs')
 require(type(cfg['operation'])is str and re.fullmatch('[0-9a-f]{32}',cfg['operation'])and cfg['operation']!='0'*32,'Fresh operation identity required')
 before,after=cfg['modules_before'],cfg['modules_after']
 require(type(before)is list and len(before)==64 and [int(x[0][:4])for x in before]==list(range(4,68))and all(type(x)is list and len(x)==2 and shared.digest(x[1])for x in before),'Exact4..67 predecessor registry required')
 require(before[-1]==SOURCE_MODULE and after==before+[MODULE],'Registry successor differs')
 require(canonical_sha(cfg['checks_before'])==CHECKS_BEFORE_SHA and canonical_sha(cfg['checks_after'])==CHECKS_AFTER_SHA,'Pinned reader SQL differs')
 require(cfg['dependencies']==dependencies()and shared.digest(cfg['main_sha256'])and cfg['sql_sha256']==SQL_RENDER_SHA==hashlib.sha256(sql_bytes).hexdigest(),'Sealed source/payload differs')
 require(shared.commit(cfg['source_app_sha'])and shared.commit(cfg['source_db_sha']),'Exact source commits required')
 bindings=cfg['system_bindings_before'];require(type(bindings)is list and bindings and all(type(r)is list and len(r)==4 for r in bindings),'Actual System bindings required')
 if cfg['kind']=='fixture':
  att=cfg['fixture_attestation']
  require(os.environ.get('LAJUR_RECEIVING68_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Owned fixture only')
  require(att.get('status')=='ATTESTED_OWNED_SYNTHETIC_CONTAINER'and att.get('owner')=='root'and att.get('network_mode')=='none'
   and shared.digest(att.get('container_id'))and att.get('image_id')=='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8','Fixture attestation differs')
 else:
  require(cfg['kind']=='beta'and cfg['status']=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta not sealed')
  target=cfg['target']
  require(type(target)is dict and set(target)==set(shared.SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in shared.SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
  require(re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID'])and os.getenv('RAILWAY_GIT_COMMIT_SHA')==cfg['source_db_sha'],'Exact DB reader deployment differs')
  require(all(cfg[k]is True for k in extras-{'target'}),'Reader/drain/restore/QA gates incomplete')
def recovery_receipt(observed,error):
 return dict(status='SOURCE67_OBSERVED_HOLD'if observed=='SOURCE67'else observed,
  observed_registry_state=observed,error_type=type(error).__name__,sql_must_not_be_replayed=True,
  minimum_reader=MODULE[0],required_flag='0',retry_policy='NO_SQL_RETRY',
  source67_recovery_requires='separate_installer_drain_and_stable_full_source_snapshot'if observed=='SOURCE67'else None)
def callback(core,backup4,cfg,sql_bytes):
 def install(c,before,out,deadline):
  require(shared.metadata_digest(before)==SOURCE_METADATA,'Source67 backup metadata differs')
  require(EMPTY_CONTEXTS<=set(before['tables'])and all(before['tables'][name]['count']==0 for name in EMPTY_CONTEXTS),'Private predecessor contexts must be empty before migration')
  bindings=core.system_bindings41(c);security=core.system_security41(c)
  core.record(out/'install-intent68.json',dict(operation=cfg['operation'],sql_sha256=SQL_RENDER_SHA,minimum_reader=MODULE[0],source_restore_verified=True))
  try:
   env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off -c synchronous_commit=on'}
   with(out/'migration68-stdout.private').open('xb')as stream:
    os.chmod(stream.name,0o600)
    core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'successor68',deadline,data=sql_bytes,stdout=stream,env=env)
   observed=state(c,cfg)
  except BaseException as error:
   try:observed=state(c,cfg)
   except BaseException:observed='UNKNOWN_HOLD'
   core.record(out/'commit-reconciliation68.json',recovery_receipt(observed,error))
   if observed!='COMMITTED68':raise
  require(observed=='COMMITTED68','Unexpected68 state; hold without SQL retry')
  try:
   after=core.read_snapshot(c,deadline);delta=transition(before,after)
   require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'Human/System identities or membership changed')
   core.record(out/'snapshot-after.json',after);core.record(out/'metadata-delta68.json',delta)
   target=out/'target68-restore';target.mkdir(mode=0o700,exist_ok=False);core.fsync_dir(out)
   shared.capacity(core,c,target,'target68');core.check_time(deadline)
   restored,proof=backup4(c,target,'lajur_restore_indeks32_'+cfg['operation'][:16]+'_target68',cfg['modules_after'],cfg['operation'],deadline,expected_tables=192)
   require(restored==after and proof.get('status')=='PASS_INTERNAL_BACKUP_RESTORE'and proof.get('tables')==192 and proof.get('sequences')==4 and proof.get('restore_quarantined')is True,'Target68 restore differs')
   core.record(out/'target68-restore-verified.json',proof);core.check_time(deadline)
   return dict(status='PASS_SUCCESSOR68_AND_TARGET_RESTORE',module=MODULE,minimum_reader=MODULE[0],target_restore=proof)
  except BaseException as error:
   core.record(out/'committed68-hold.json',dict(status='HOLD_COMMITTED68_VERIFICATION_OR_RESTORE',error_type=type(error).__name__,minimum_reader=MODULE[0],required_flag='0',sql_must_not_be_replayed=True))
   raise
 return install
def run(cfg,sql_bytes):
 validate(cfg,sql_bytes)
 require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted postgres identity required')
 core,operation,backup4=inherited().load_engine()
 inherited().inherited()._shared_namespace(core,cfg)
 def preflight(c):
  core.physical(c);require(state(c,cfg)=='SOURCE67','Not exact source67; reconcile receipts without retry')
  require(core.system_bindings41(c)==cfg['system_bindings_before'],'Actual System bindings differ')
  core.system_security41(c);require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
  for name in sorted(EMPTY_CONTEXTS):require(c.execute('SELECT count(*)FROM lajur.'+name).fetchone()==(0,),'Private predecessor context is not empty: '+name)
  meta={k:c.execute(q).fetchall()for k,q in core.QUERIES.items()}
  require(shared.metadata_digest(meta)==SOURCE_METADATA,'Unreviewed source metadata')
  shared.capacity(core,c,CODE.parent/'runs'/cfg['operation'],'source67')
 return operation(CODE.parent/'runs'/cfg['operation'],cfg['operation'],cfg['modules_before'],callback(core,backup4,cfg,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+cfg['operation'][:16]+'_source67',preflight=preflight,expected_tables=186)
def private_file(name,pin):
 p=CODE/name
 require(p.is_file()and not p.is_symlink()and p.stat().st_uid==999 and p.stat().st_nlink==1 and p.stat().st_mode&0o077==0,'Unsafe private operator file')
 raw=p.read_bytes();require(hashlib.sha256(raw).hexdigest()==pin,'Sealed file digest differs');return raw
def main():
 require(len(sys.argv)==3,'Exact config path/digest required')
 require(Path(sys.argv[1])==CODE/'config.json'and shared.digest(sys.argv[2]),'Unexpected config')
 for p in(CODE.parent,CODE):require(p.is_dir()and not p.is_symlink()and p.stat().st_uid==999 and p.stat().st_mode&0o077==0,'Private successor namespace differs')
 cfg=json.loads(private_file('config.json',sys.argv[2]))
 for name,pin in dependencies().items():private_file(name,pin)
 private_file('receiving68_maintenance.py',cfg['main_sha256'])
 data=private_file('migration0068.sql',cfg['sql_sha256'])
 def interrupted(signum,frame):raise RuntimeError('Receiving68 operator interrupted; reconcile receipts before retry')
 for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
 result=run(cfg,data)
 require(result['status']=='PASS'and result['phase']=='COMPLETED'and result['cleanup']['status']=='UNFROZEN'
  and result['backup']['tables']==186 and result['backup']['sequences']==4
  and result['callback']['status']=='PASS_SUCCESSOR68_AND_TARGET_RESTORE','Source186/target192 restores and owned cleanup required')
 print(json.dumps(dict(status=result['status'],operation=cfg['operation'],source_restore=result['backup']['status'],target_restore=result['callback']['target_restore']['status'],cleanup=result['cleanup']['status'],minimum_reader=MODULE[0]),sort_keys=True))
if __name__=='__main__':main()
