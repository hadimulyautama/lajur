"""Purchase settlement68->69 maintenance, reusing the frozen four-sequence backup engine."""
from pathlib import Path
import hashlib,json,os,re,sys,time,signal
import aset63_maintenance as shared
CODE=Path('/var/lib/postgresql/lajur-release-purchasing69/code')
PARENT_SHA='118f79e97e0ba9b9c05aae4f31ba950483832976549188214e65c3b49849d430'
MODULE=['0069_penyelesaian_pembelian', 'de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa']
SOURCE_MODULE=['0068_penerimaan_barang','e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84']
SOURCE_METADATA='518fb29253fe786a608b5ab4e9e2d9fcd2043f7071d571063ca40db509ec811f'
TARGET_METADATA='5dee90002c60ca13f53f009056869dbea8e8e7225f3b3a8d21065c3f2ed31267'
DELTA_SHA='847422413cf8244fc3d24eacf480bf9bb471643a7cb03bef299da04ab3249c9f'
# New pins stay unassigned until root calibrates native68/69 metadata and SQL.
# No database may be opened by run() while any pin remains unassigned.
CHECKS_BEFORE_SHA='d3c8743b0a84dafc8a3405bcda4b75d4bb1cdb066d3fdb509e9852c30516f9b3'
CHECKS_AFTER_SHA='4caa2cbb643c3f70d982f52ecc39e115d3ea48649eae2ba5b6af93d12c76b73d'
SQL_RENDER_SHA='f16599367ee276ff70b6140aaff0e6cc1948d2e2c239778100819f1778c1cca3'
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
 if rows==cfg['modules_before']:mode='SOURCE68';checks=cfg['checks_before']
 elif rows==cfg['modules_after']:mode='COMMITTED69';checks=cfg['checks_after']
 else:return'FOREIGN_OR_PARTIAL_HOLD'
 inherited().inherited()._checks(c,checks,mode)
 return mode
EMPTY_CONTEXTS=frozenset(('konteks_pembelian_anak65','konteks_pajak_anak66'))
NEW_TABLES=frozenset(('nomor_penyelesaian69','dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69'))
def legacy_invoice_projection(core,c,deadline):
 # Only the explicitly reviewed nullable source-reference column is excluded.
 # Hash every original value in the same PK order/length-prefix algorithm.
 with c.transaction():
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  c.execute("SET LOCAL TimeZone='UTC'")
  require(c.execute('SELECT count(*) FROM lajur.tagihan_pembelian65 WHERE penerimaan_tagihan_id IS NOT NULL').fetchone()==(0,),'Existing invoice reference must remain NULL at migration')
  digest=hashlib.sha256();count=0
  with c.cursor(name='operator69_original_invoice_columns')as cur:
   cur.itersize=4096
   cur.execute("SELECT (to_jsonb(t)-'penerimaan_tagihan_id')::text FROM lajur.tagihan_pembelian65 t ORDER BY perusahaan_id,id")
   for(raw,)in cur:
    data=raw.encode();digest.update(len(data).to_bytes(8,'big'));digest.update(data);count+=1
    if count%4096==0:core.check_time(deadline)
  return dict(count=count,sha256=digest.hexdigest(),order='PK')
def transition(before,after,legacy_invoice=None):
 require(shared.digest(TARGET_METADATA)and shared.digest(DELTA_SHA),'Unpinned successor transition')
 require(shared.metadata_digest(before)==SOURCE_METADATA and shared.metadata_digest(after)==TARGET_METADATA,'Exact source/target metadata differs')
 require(len(before['tables'])==192 and len(after['tables'])==197 and set(after['tables'])==set(before['tables'])|NEW_TABLES and not set(before['tables'])&NEW_TABLES,'Exact192-to197 table membership differs')
 require(before['tables']['migrasi_modul']['count']==65 and after['tables']['migrasi_modul']['count']==66,'Registry65-to66 differs')
 require(EMPTY_CONTEXTS<=set(before['tables']),'Private predecessor contexts missing')
 for name in EMPTY_CONTEXTS:
  require(before['tables'][name]['count']==after['tables'][name]['count']==0,'Private predecessor context was not empty: '+name)
 for name,value in before['tables'].items():
  if name=='tagihan_pembelian65':
   require(legacy_invoice==value and after['tables'][name]['count']==value['count'],'Original invoice columns or new NULL reference changed')
  elif name!='migrasi_modul':require(after['tables'][name]==value,'Existing facts changed: '+name)
 empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
 require(all(after['tables'][name]==empty for name in NEW_TABLES),'Five new settlement tables must start empty')
 require(before['sequences']==after['sequences']and set(after['sequences'])==shared.SEQUENCES,'Four raw sequence states changed')
 require(all(before[k]==after[k]for k in('database_locale','data_hash_algorithm')),'Locale/hash contract changed')
 d=shared.metadata_delta(before,after)
 require(set(d)=={'definitions','acl'}and all(set(d[k])=={'removed','added'}for k in d),'Malformed metadata delta')
 require(canonical_sha(d)==DELTA_SHA,'Unreviewed schema or ACL delta')
 return d
def validate(cfg,sql_bytes):
 require(pinned(),'Unpinned successor operator')
 extras={'fixture_attestation'}if cfg.get('kind')=='fixture'else{'target','reader69_on68_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'}
 fields={'kind','status','operation','budget_seconds','rollback_min_reader','modules_before','modules_after','checks_before','checks_after','dependencies','main_sha256','sql_sha256','source_app_sha','source_db_sha','system_bindings_before'}
 require(set(cfg)==fields|extras,'Missing or extra operator configuration')
 require(cfg['kind']in('fixture','beta')and cfg['budget_seconds']==90 and cfg['rollback_min_reader']==MODULE[0],'Scope/budget/minimum reader differs')
 require(type(cfg['operation'])is str and re.fullmatch('[0-9a-f]{32}',cfg['operation'])and cfg['operation']!='0'*32,'Fresh operation identity required')
 before,after=cfg['modules_before'],cfg['modules_after']
 require(type(before)is list and len(before)==65 and [int(x[0][:4])for x in before]==list(range(4,69))and all(type(x)is list and len(x)==2 and shared.digest(x[1])for x in before),'Exact4..68 predecessor registry required')
 require(before[-1]==SOURCE_MODULE and after==before+[MODULE],'Registry successor differs')
 require(canonical_sha(cfg['checks_before'])==CHECKS_BEFORE_SHA and canonical_sha(cfg['checks_after'])==CHECKS_AFTER_SHA,'Pinned reader SQL differs')
 require(cfg['dependencies']==dependencies()and shared.digest(cfg['main_sha256'])and cfg['sql_sha256']==SQL_RENDER_SHA==hashlib.sha256(sql_bytes).hexdigest(),'Sealed source/payload differs')
 require(shared.commit(cfg['source_app_sha'])and shared.commit(cfg['source_db_sha']),'Exact source commits required')
 bindings=cfg['system_bindings_before'];require(type(bindings)is list and bindings and all(type(r)is list and len(r)==4 for r in bindings),'Actual System bindings required')
 if cfg['kind']=='fixture':
  att=cfg['fixture_attestation']
  require(os.environ.get('LAJUR_PURCHASING69_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Owned fixture only')
  require(att.get('status')=='ATTESTED_OWNED_SYNTHETIC_CONTAINER'and att.get('owner')=='root'and att.get('network_mode')=='none'
   and shared.digest(att.get('container_id'))and att.get('image_id')=='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8','Fixture attestation differs')
 else:
  require(cfg['kind']=='beta'and cfg['status']=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta not sealed')
  target=cfg['target']
  require(type(target)is dict and set(target)==set(shared.SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in shared.SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
  require(re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID'])and os.getenv('RAILWAY_GIT_COMMIT_SHA')==cfg['source_db_sha'],'Exact DB reader deployment differs')
  require(all(cfg[k]is True for k in extras-{'target'}),'Reader/drain/restore/QA gates incomplete')
def recovery_receipt(observed,error):
 return dict(status='SOURCE68_OBSERVED_HOLD'if observed=='SOURCE68'else observed,
  observed_registry_state=observed,error_type=type(error).__name__,sql_must_not_be_replayed=True,
  minimum_reader=MODULE[0],required_flag='0',retry_policy='NO_SQL_RETRY',
  source68_recovery_requires='separate_installer_drain_and_stable_full_source_snapshot'if observed=='SOURCE68'else None)
def callback(core,backup4,cfg,sql_bytes):
 def install(c,before,out,deadline):
  require(shared.metadata_digest(before)==SOURCE_METADATA,'Source68 backup metadata differs')
  require(EMPTY_CONTEXTS<=set(before['tables'])and all(before['tables'][name]['count']==0 for name in EMPTY_CONTEXTS),'Private predecessor contexts must be empty before migration')
  bindings=core.system_bindings41(c);security=core.system_security41(c)
  core.record(out/'install-intent69.json',dict(operation=cfg['operation'],sql_sha256=SQL_RENDER_SHA,minimum_reader=MODULE[0],source_restore_verified=True))
  try:
   env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off -c synchronous_commit=on'}
   with(out/'migration69-stdout.private').open('xb')as stream:
    os.chmod(stream.name,0o600)
    core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'successor69',deadline,data=sql_bytes,stdout=stream,env=env)
   observed=state(c,cfg)
  except BaseException as error:
   try:observed=state(c,cfg)
   except BaseException:observed='UNKNOWN_HOLD'
   core.record(out/'commit-reconciliation69.json',recovery_receipt(observed,error))
   if observed!='COMMITTED69':raise
  require(observed=='COMMITTED69','Unexpected69 state; hold without SQL retry')
  try:
   after=core.read_snapshot(c,deadline);legacy_invoice=legacy_invoice_projection(core,c,deadline);delta=transition(before,after,legacy_invoice)
   core.record(out/'original-invoice-columns69.json',dict(status='PASS_ALL_ORIGINAL_COLUMNS_IDENTICAL_NEW_REFERENCE_NULL',projection=legacy_invoice))
   require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'Human/System identities or membership changed')
   core.record(out/'snapshot-after.json',after);core.record(out/'metadata-delta69.json',delta)
   target=out/'target69-restore';target.mkdir(mode=0o700,exist_ok=False);core.fsync_dir(out)
   shared.capacity(core,c,target,'target69');core.check_time(deadline)
   restored,proof=backup4(c,target,'lajur_restore_indeks32_'+cfg['operation'][:16]+'_target69',cfg['modules_after'],cfg['operation'],deadline,expected_tables=197)
   require(restored==after and proof.get('status')=='PASS_INTERNAL_BACKUP_RESTORE'and proof.get('tables')==197 and proof.get('sequences')==4 and proof.get('restore_quarantined')is True,'Target69 restore differs')
   core.record(out/'target69-restore-verified.json',proof);core.check_time(deadline)
   return dict(status='PASS_SUCCESSOR69_AND_TARGET_RESTORE',module=MODULE,minimum_reader=MODULE[0],target_restore=proof)
  except BaseException as error:
   core.record(out/'committed69-hold.json',dict(status='HOLD_COMMITTED69_VERIFICATION_OR_RESTORE',error_type=type(error).__name__,minimum_reader=MODULE[0],required_flag='0',sql_must_not_be_replayed=True))
   raise
 return install
def run(cfg,sql_bytes):
 validate(cfg,sql_bytes)
 require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted postgres identity required')
 core,operation,backup4=inherited().load_engine()
 inherited().inherited()._shared_namespace(core,cfg)
 def preflight(c):
  core.physical(c);require(state(c,cfg)=='SOURCE68','Not exact source68; reconcile receipts without retry')
  require(core.system_bindings41(c)==cfg['system_bindings_before'],'Actual System bindings differ')
  core.system_security41(c);require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
  for name in sorted(EMPTY_CONTEXTS):require(c.execute('SELECT count(*)FROM lajur.'+name).fetchone()==(0,),'Private predecessor context is not empty: '+name)
  meta={k:c.execute(q).fetchall()for k,q in core.QUERIES.items()}
  require(shared.metadata_digest(meta)==SOURCE_METADATA,'Unreviewed source metadata')
  shared.capacity(core,c,CODE.parent/'runs'/cfg['operation'],'source68')
 return operation(CODE.parent/'runs'/cfg['operation'],cfg['operation'],cfg['modules_before'],callback(core,backup4,cfg,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+cfg['operation'][:16]+'_source68',preflight=preflight,expected_tables=192)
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
 private_file('purchasing69_maintenance.py',cfg['main_sha256'])
 data=private_file('migration0069.sql',cfg['sql_sha256'])
 def interrupted(signum,frame):raise RuntimeError('Purchasing69 operator interrupted; reconcile receipts before retry')
 for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
 result=run(cfg,data)
 require(result['status']=='PASS'and result['phase']=='COMPLETED'and result['cleanup']['status']=='UNFROZEN'
  and result['backup']['tables']==192 and result['backup']['sequences']==4
  and result['callback']['status']=='PASS_SUCCESSOR69_AND_TARGET_RESTORE','Source192/target197 restores and owned cleanup required')
 print(json.dumps(dict(status=result['status'],operation=cfg['operation'],source_restore=result['backup']['status'],target_restore=result['callback']['target_restore']['status'],cleanup=result['cleanup']['status'],minimum_reader=MODULE[0]),sort_keys=True))
if __name__=='__main__':main()
