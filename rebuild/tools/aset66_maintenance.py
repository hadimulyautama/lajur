"""Purchase VAT65->66 maintenance, reusing the frozen four-sequence backup engine."""
from pathlib import Path
import hashlib,json,os,re,sys,time,signal
import aset63_maintenance as shared
CODE=Path('/var/lib/postgresql/lajur-release-ppn-aset66/code')
PARENT_SHA='118f79e97e0ba9b9c05aae4f31ba950483832976549188214e65c3b49849d430'
MODULE=['0066_ppn_pembelian_aset','80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba']
SOURCE_MODULE=['0065_pembelian_aset_berunit','aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01']
SOURCE_METADATA='0b4439c6bffa309e827f7f9343c3a7f7bade5bdd839ccb3aeaf103d58a8875c9'
TARGET_METADATA='a931bb0104eba27895b1d23992f10afbff23327b7f607bcc9b037f8accd87cc2'
DELTA_SHA='e474856690d55e89ffdcb45c0ae4a638a7d4ed197f478fa76a1ccb5a6e644ead'
# Sealed from native65/66 metadata plus the deterministic source renderer.
# No database may be opened by run() while any pin remains unassigned.
CHECKS_BEFORE_SHA='5858fad152f5056619768012f848171a6a402f441bd70591913603c3cd180094'
CHECKS_AFTER_SHA='496e0f48d94ed5d0701dc1e0995b600460e961e6e530fb37d0a64ad217382031'
SQL_RENDER_SHA='530d782dcea8d8d4a9a72b028c64b51eda542cf27ec0c15590a9b5bacf2bb732'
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
 if rows==cfg['modules_before']:mode='SOURCE65';checks=cfg['checks_before']
 elif rows==cfg['modules_after']:mode='COMMITTED66';checks=cfg['checks_after']
 else:return'FOREIGN_OR_PARTIAL_HOLD'
 inherited().inherited()._checks(c,checks,mode)
 return mode
NEW_TABLES=frozenset(('konteks_pajak_anak66',))
def transition(before,after):
 require(shared.digest(TARGET_METADATA)and shared.digest(DELTA_SHA),'Unpinned successor transition')
 require(shared.metadata_digest(before)==SOURCE_METADATA and shared.metadata_digest(after)==TARGET_METADATA,'Exact source/target metadata differs')
 require(len(before['tables'])==185 and len(after['tables'])==186 and set(after['tables'])==set(before['tables'])|NEW_TABLES,'Exact185-to186 table membership differs')
 require(before['tables']['migrasi_modul']['count']==62 and after['tables']['migrasi_modul']['count']==63,'Registry62-to63 differs')
 for name,value in before['tables'].items():
  if name!='migrasi_modul':require(after['tables'][name]==value,'Existing facts changed: '+name)
 for name in NEW_TABLES:require(after['tables'][name]['count']==0,'Private VAT context was not cleaned: '+name)
 require(before['sequences']==after['sequences']and set(after['sequences'])==shared.SEQUENCES,'Four raw sequence states changed')
 require(all(before[k]==after[k]for k in('database_locale','data_hash_algorithm')),'Locale/hash contract changed')
 d=shared.metadata_delta(before,after)
 require(canonical_sha(d)==DELTA_SHA,'Unreviewed schema or ACL delta')
 return d
def validate(cfg,sql_bytes):
 require(pinned(),'Unpinned successor operator')
 extras={'fixture_attestation'}if cfg.get('kind')=='fixture'else{'target','reader66_on65_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'}
 fields={'kind','status','operation','budget_seconds','rollback_min_reader','modules_before','modules_after','checks_before','checks_after','dependencies','main_sha256','sql_sha256','source_app_sha','source_db_sha','system_bindings_before'}
 require(set(cfg)==fields|extras,'Missing or extra operator configuration')
 require(cfg['kind']in('fixture','beta')and cfg['budget_seconds']==90 and cfg['rollback_min_reader']==MODULE[0],'Scope/budget/minimum reader differs')
 require(type(cfg['operation'])is str and re.fullmatch('[0-9a-f]{32}',cfg['operation'])and cfg['operation']!='0'*32,'Fresh operation identity required')
 before,after=cfg['modules_before'],cfg['modules_after']
 require(type(before)is list and len(before)==62 and [int(x[0][:4])for x in before]==list(range(4,66))and all(type(x)is list and len(x)==2 and shared.digest(x[1])for x in before),'Exact4..65 predecessor registry required')
 require(before[-1]==SOURCE_MODULE and after==before+[MODULE],'Registry successor differs')
 require(canonical_sha(cfg['checks_before'])==CHECKS_BEFORE_SHA and canonical_sha(cfg['checks_after'])==CHECKS_AFTER_SHA,'Pinned reader SQL differs')
 require(cfg['dependencies']==dependencies()and shared.digest(cfg['main_sha256'])and cfg['sql_sha256']==SQL_RENDER_SHA==hashlib.sha256(sql_bytes).hexdigest(),'Sealed source/payload differs')
 require(shared.commit(cfg['source_app_sha'])and shared.commit(cfg['source_db_sha']),'Exact source commits required')
 bindings=cfg['system_bindings_before'];require(type(bindings)is list and bindings and all(type(r)is list and len(r)==4 for r in bindings),'Actual System bindings required')
 if cfg['kind']=='fixture':
  att=cfg['fixture_attestation']
  require(os.environ.get('LAJUR_ASET66_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Owned fixture only')
  require(att.get('status')=='ATTESTED_OWNED_SYNTHETIC_CONTAINER'and att.get('owner')=='root'and att.get('network_mode')=='none'
   and shared.digest(att.get('container_id'))and att.get('image_id')=='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8','Fixture attestation differs')
 else:
  require(cfg['kind']=='beta'and cfg['status']=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta not sealed')
  target=cfg['target']
  require(type(target)is dict and set(target)==set(shared.SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in shared.SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
  require(re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID'])and os.getenv('RAILWAY_GIT_COMMIT_SHA')==cfg['source_db_sha'],'Exact DB reader deployment differs')
  require(all(cfg[k]is True for k in extras-{'target'}),'Reader/drain/restore/QA gates incomplete')
def callback(core,backup4,cfg,sql_bytes):
 def install(c,before,out,deadline):
  require(shared.metadata_digest(before)==SOURCE_METADATA,'Source65 backup metadata differs')
  bindings=core.system_bindings41(c);security=core.system_security41(c)
  core.record(out/'install-intent66.json',dict(operation=cfg['operation'],sql_sha256=SQL_RENDER_SHA,minimum_reader=MODULE[0],source_restore_verified=True))
  try:
   env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off -c synchronous_commit=on'}
   with(out/'migration66-stdout.private').open('xb')as stream:
    os.chmod(stream.name,0o600)
    core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'successor66',deadline,data=sql_bytes,stdout=stream,env=env)
   observed=state(c,cfg)
  except BaseException as error:
   try:observed=state(c,cfg)
   except BaseException:observed='UNKNOWN_HOLD'
   core.record(out/'commit-reconciliation66.json',dict(status=observed,error_type=type(error).__name__,sql_must_not_be_replayed=True,minimum_reader=MODULE[0],required_flag='0'))
   if observed!='COMMITTED66':raise
  require(observed=='COMMITTED66','Unexpected66 state; hold without SQL retry')
  try:
   after=core.read_snapshot(c,deadline);delta=transition(before,after)
   require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'Human/System identities or membership changed')
   core.record(out/'snapshot-after.json',after);core.record(out/'metadata-delta66.json',delta)
   target=out/'target66-restore';target.mkdir(mode=0o700,exist_ok=False);core.fsync_dir(out)
   shared.capacity(core,c,target,'target66');core.check_time(deadline)
   restored,proof=backup4(c,target,'lajur_restore_indeks32_'+cfg['operation'][:16]+'_target66',cfg['modules_after'],cfg['operation'],deadline,expected_tables=186)
   require(restored==after and proof.get('status')=='PASS_INTERNAL_BACKUP_RESTORE'and proof.get('tables')==186 and proof.get('sequences')==4 and proof.get('restore_quarantined')is True,'Target66 restore differs')
   core.record(out/'target66-restore-verified.json',proof);core.check_time(deadline)
   return dict(status='PASS_SUCCESSOR66_AND_TARGET_RESTORE',module=MODULE,minimum_reader=MODULE[0],target_restore=proof)
  except BaseException as error:
   core.record(out/'committed66-hold.json',dict(status='HOLD_COMMITTED66_VERIFICATION_OR_RESTORE',error_type=type(error).__name__,minimum_reader=MODULE[0],required_flag='0',sql_must_not_be_replayed=True))
   raise
 return install
def run(cfg,sql_bytes):
 validate(cfg,sql_bytes)
 require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted postgres identity required')
 core,operation,backup4=inherited().load_engine()
 inherited().inherited()._shared_namespace(core,cfg)
 def preflight(c):
  core.physical(c);require(state(c,cfg)=='SOURCE65','Not exact source65; reconcile receipts without retry')
  require(core.system_bindings41(c)==cfg['system_bindings_before'],'Actual System bindings differ')
  core.system_security41(c);require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
  meta={k:c.execute(q).fetchall()for k,q in core.QUERIES.items()}
  require(shared.metadata_digest(meta)==SOURCE_METADATA,'Unreviewed source metadata')
  shared.capacity(core,c,CODE.parent/'runs'/cfg['operation'],'source65')
 return operation(CODE.parent/'runs'/cfg['operation'],cfg['operation'],cfg['modules_before'],callback(core,backup4,cfg,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+cfg['operation'][:16]+'_source65',preflight=preflight,expected_tables=185)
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
 private_file('aset66_maintenance.py',cfg['main_sha256'])
 data=private_file('migration0066.sql',cfg['sql_sha256'])
 def interrupted(signum,frame):raise RuntimeError('Asset66 operator interrupted; reconcile receipts before retry')
 for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
 result=run(cfg,data)
 require(result['status']=='PASS'and result['phase']=='COMPLETED'and result['cleanup']['status']=='UNFROZEN'
  and result['backup']['tables']==185 and result['backup']['sequences']==4
  and result['callback']['status']=='PASS_SUCCESSOR66_AND_TARGET_RESTORE','Source185/target186 restores and owned cleanup required')
 print(json.dumps(dict(status=result['status'],operation=cfg['operation'],source_restore=result['backup']['status'],target_restore=result['callback']['target_restore']['status'],cleanup=result['cleanup']['status'],minimum_reader=MODULE[0]),sort_keys=True))
if __name__=='__main__':main()
