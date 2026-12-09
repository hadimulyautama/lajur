"""Pure typed-maintenance69 guards; no operator, DB, Docker or native execution."""
import copy,hashlib,os
from pathlib import Path
from types import SimpleNamespace
import sys,unittest
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import purchasing69_maintenance as op
import purchasing69_bundle as bundle
TARGET=['0069_penyelesaian_pembelian','8'*64]
def snapshots():
 tables={'migrasi_modul':dict(count=65,sha256='registry68')}
 tables.update({n:dict(count=0,sha256='empty')for n in op.EMPTY_CONTEXTS})
 tables.update({'fact_'+str(n):dict(count=n,sha256='immutable-'+str(n))for n in range(188)})
 tables['tagihan_pembelian65']=dict(count=19,sha256='oldcolumns',order='PK')
 before=dict(tables=tables,sequences={n:[17,True]for n in op.shared.SEQUENCES},database_locale=['UTF8','C.UTF-8'],data_hash_algorithm='canonical')
 after=copy.deepcopy(before);after['tables']['migrasi_modul']=dict(count=66,sha256='registry69')
 after['tables'].update({n:dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')for n in op.NEW_TABLES})
 return before,after
def delta():
 return dict(definitions=dict(removed=[['function','old()',[]]],added=[['function','new()',[]]]),acl=dict(removed=[],added=[['function','new()','lajur_pilot_owner','lajur_pilot_owner','EXECUTE',False]]))
class TransitionGuards(unittest.TestCase):
 def check(self,before,after,*,change=None,expected_delta=None):
  change=delta()if change is None else change
  with patch.object(op,'TARGET_METADATA','a'*64),patch.object(op,'DELTA_SHA',op.canonical_sha(change)if expected_delta is None else expected_delta),patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,'a'*64]),patch.object(op.shared,'metadata_delta',return_value=change):
   return op.transition(before,after,before['tables'].get('tagihan_pembelian65'))
 def test_exact_successor_preserves_192_and_adds_five_empty_tables(self):
  a,b=snapshots();self.assertEqual(self.check(a,b),delta());self.assertEqual(len(a['tables']),192);self.assertEqual(set(b['tables']),set(a['tables'])|op.NEW_TABLES);self.assertEqual(len(b['tables']),197)
 def test_nullable_reference_changes_raw_hash_but_all_original_columns_required(self):
  a,b=snapshots();b['tables']['tagihan_pembelian65']['sha256']='includes-null-new-field'
  self.assertEqual(self.check(a,b),delta())
  for projection in(None,dict(count=19,sha256='changed-original',order='PK')):
   with patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,op.TARGET_METADATA]):
    with self.assertRaisesRegex(RuntimeError,'Original invoice columns'):op.transition(a,b,projection)
 def test_original_invoice_count_may_not_change(self):
  a,b=snapshots();b['tables']['tagihan_pembelian65']['count']=20
  with self.assertRaisesRegex(RuntimeError,'Original invoice columns'):self.check(a,b)
 def test_business_fact_changed_rejected(self):
  a,b=snapshots();b['tables']['fact_18']['sha256']='changed'
  with self.assertRaisesRegex(RuntimeError,'Existing facts changed'):self.check(a,b)
 def test_private_contexts_empty_before_and_after(self):
  for name in op.EMPTY_CONTEXTS:
   for side in('before','after'):
    with self.subTest(name=name,side=side):
     a,b=snapshots();(a if side=='before'else b)['tables'][name]['count']=1
     with self.assertRaisesRegex(RuntimeError,'Private predecessor context'):self.check(a,b)
 def test_private_context_cannot_be_omitted(self):
  a,b=snapshots();name=next(iter(op.EMPTY_CONTEXTS))
  for s in(a,b):s['tables']['replacement']=s['tables'].pop(name)
  with self.assertRaisesRegex(RuntimeError,'contexts missing'):self.check(a,b)
 def test_new_missing_or_renamed_table_rejected(self):
  a,b=snapshots();b['tables']['new']=b['tables'].pop('fact_1')
  with self.assertRaisesRegex(RuntimeError,'membership'):self.check(a,b)
 def test_new_receiving_tables_must_be_empty(self):
  for name in op.NEW_TABLES:
   a,b=snapshots();b['tables'][name]['count']=1
   with self.assertRaisesRegex(RuntimeError,'must start empty'):self.check(a,b)
 def test_unreviewed_relation_or_trigger_delta_rejected(self):
  for kind in('trigger','relation'):
   a,b=snapshots();change=delta();change['definitions']['added'].append([kind,'unexpected',[]])
   with self.assertRaisesRegex(RuntimeError,'Unreviewed'):self.check(a,b,change=change,expected_delta=op.canonical_sha(delta()))
 def test_source_observed_after_transport_failure_is_hold_not_rollback(self):
  value=op.recovery_receipt('SOURCE68',TimeoutError())
  self.assertEqual(value['status'],'SOURCE68_OBSERVED_HOLD')
  self.assertTrue(value['sql_must_not_be_replayed'])
  self.assertEqual(value['retry_policy'],'NO_SQL_RETRY')
  self.assertEqual(value['source68_recovery_requires'],'separate_installer_drain_and_stable_full_source_snapshot')
  self.assertEqual(value['minimum_reader'],op.MODULE[0])
 def test_sequence_value_and_membership_unchanged(self):
  a,b=snapshots();b['sequences'][next(iter(op.shared.SEQUENCES))][0]=18
  with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(a,b)
  a,b=snapshots();a['sequences'].pop(next(iter(op.shared.SEQUENCES)));b['sequences']=copy.deepcopy(a['sequences'])
  with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(a,b)
 def test_registry_advances_once(self):
  a,b=snapshots();b['tables']['migrasi_modul']['count']=67
  with self.assertRaisesRegex(RuntimeError,'Registry65-to66'):self.check(a,b)
 def test_locale_and_hash_contract_unchanged(self):
  for key in('database_locale','data_hash_algorithm'):
   a,b=snapshots();b[key]='changed'
   with self.assertRaisesRegex(RuntimeError,'Locale/hash'):self.check(a,b)
 def test_unreviewed_delta_rejected(self):
  a,b=snapshots()
  with self.assertRaisesRegex(RuntimeError,'Unreviewed'):self.check(a,b,expected_delta='b'*64)
 def test_unassigned_transition_pin_fails_before_inspection(self):
  with patch.object(op,'TARGET_METADATA',None),patch.object(op.shared,'metadata_digest')as read:
   with self.assertRaisesRegex(RuntimeError,'Unpinned'):op.transition({}, {})
   read.assert_not_called()
class ManifestGuards(unittest.TestCase):
 def config(self,kind='fixture'):
  raw=b'UNIT-SOURCE-DATA-NOT-SQL'
  rows=[[str(n).zfill(4)+'_module','1'*64]for n in range(4,69)];rows[-1]=list(op.SOURCE_MODULE)
  cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation='e'*32,budget_seconds=90,rollback_min_reader=TARGET[0],modules_before=rows,modules_after=rows+[TARGET],checks_before=[['SELECT true',True,'source68']],checks_after=[['SELECT true',True,'target68']],dependencies=op.dependencies(),main_sha256='2'*64,sql_sha256=hashlib.sha256(raw).hexdigest(),source_app_sha='3'*40,source_db_sha='4'*40,system_bindings_before=[['lajur_sistem_a',123,'actor','company']])
  if kind=='fixture':
   cfg['fixture_attestation']=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='5'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
  else:cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',target=dict(op.shared.SCOPE,RAILWAY_DEPLOYMENT_ID='12345678-1234-1234-1234-123456789abc'),reader69_on68_flag0_verified=True,old_readers_drained=True,workers0_verified=True,operator_rehearsal_pass=True,source_target_restore_pass=True)
  return cfg,raw
 def validate(self,cfg,raw):
  env={'LAJUR_PURCHASING69_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'}if cfg['kind']=='fixture'else dict(cfg['target'],RAILWAY_GIT_COMMIT_SHA=cfg['source_db_sha'])
  with patch.dict(os.environ,env,clear=True),patch.object(op,'MODULE',TARGET),patch.object(op,'pinned',return_value=True),patch.object(op,'CHECKS_BEFORE_SHA',op.canonical_sha(cfg['checks_before'])),patch.object(op,'CHECKS_AFTER_SHA',op.canonical_sha(cfg['checks_after'])),patch.object(op,'SQL_RENDER_SHA',hashlib.sha256(raw).hexdigest()):
   op.validate(cfg,raw)
 def test_each_new_unassigned_pin_stops_before_engine(self):
  good=dict(TARGET_METADATA='a'*64,DELTA_SHA='b'*64,CHECKS_BEFORE_SHA='c'*64,CHECKS_AFTER_SHA='d'*64,SQL_RENDER_SHA='e'*64,MODULE=TARGET)
  for name in good:
   with self.subTest(pin=name):
    values=good|{name:[TARGET[0],None]if name=='MODULE'else None}
    with patch.multiple(op,**values),patch.object(op.shared,'load_engine')as engine:
     with self.assertRaisesRegex(RuntimeError,'Unpinned'):op.run({},b'')
     engine.assert_not_called()
 def test_exact_fixture_only(self):
  cfg,raw=self.config();self.validate(cfg,raw);cfg['fixture_attestation']['network_mode']='bridge'
  with self.assertRaisesRegex(RuntimeError,'attestation'):self.validate(cfg,raw)
 def test_each_beta_gate_required(self):
  for key in('reader69_on68_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'):
   with self.subTest(gate=key):
    cfg,raw=self.config('beta');cfg[key]=False
    with self.assertRaisesRegex(RuntimeError,'gates incomplete'):self.validate(cfg,raw)
 def test_registry_may_not_skip_or_repeat(self):
  cfg,raw=self.config();cfg['modules_before'].pop()
  with self.assertRaisesRegex(RuntimeError,'predecessor registry'):self.validate(cfg,raw)
 def test_minimum_rollback_reader_is_69(self):
  cfg,raw=self.config();cfg['rollback_min_reader']=op.SOURCE_MODULE[0]
  with self.assertRaisesRegex(RuntimeError,'minimum reader'):self.validate(cfg,raw)
 def test_other_beta_service_rejected(self):
  cfg,raw=self.config('beta');cfg['target']['RAILWAY_SERVICE_ID']='elsewhere'
  with self.assertRaisesRegex(RuntimeError,'Beta target'):self.validate(cfg,raw)
 def test_dependency_change_invalidates_seal(self):
  cfg,raw=self.config();cfg['dependencies']['maintenance_core.py']='f'*64
  with self.assertRaisesRegex(RuntimeError,'Sealed source'):self.validate(cfg,raw)
 def test_draft_beta_never_implicit(self):
  cfg,raw=self.config('beta');cfg['status']='DRAFT_NOT_FOR_BETA'
  with self.assertRaisesRegex(RuntimeError,'Beta not sealed'):self.validate(cfg,raw)
 def test_empty_system_bindings_rejected(self):
  cfg,raw=self.config();cfg['system_bindings_before']=[]
  with self.assertRaisesRegex(RuntimeError,'System bindings'):self.validate(cfg,raw)
class BundleGuards(unittest.TestCase):
 def spec(self,version,n):
  return SimpleNamespace(VERSION=version,MIGRATION_SHA='8'*64,CORE_AFTER='corehash',catalogue_checks=lambda:[('SELECT %s',(True,),True)]*n)
 def test_catalogue_queries_read_from_spec_without_fixed_count(self):
  for n in(1,3):
   checks=bundle.checks(self.spec('0067_unit',n));self.assertEqual(len(checks),n+2)
   self.assertEqual(checks[-1][2],'ledger index32')
 def test_guard_blocks_keep_every_shared_condition_and_registry(self):
  from biaya69_bundle import check_condition,registry_mismatch
  rows=[['0067_unit','a'*64]]
  checks=[('SELECT NULL',None,False),('SELECT %s',('fingerprint',),'fingerprint')]
  spec=SimpleNamespace(catalogue_checks=lambda:checks)
  for phase in('before','after'):
   sql=bundle.guard_checks(spec,rows,phase)
   self.assertEqual(sql.count('DO $purchasing69_'+phase+'_'),3)
   self.assertIn(registry_mismatch(rows),sql)
   for q,p,e in checks:self.assertIn(check_condition(q,p,e),sql)
   self.assertNotIn(' OR\n'.join(check_condition(q,p,e)for q,p,e in checks),sql)
  with self.assertRaisesRegex(ValueError,'guard phase'):bundle.guard_checks(spec,rows,'other')
 def test_migration_keeps_one_transaction_and_all_guard_phases(self):
  before=self.spec(op.SOURCE_MODULE[0],1);after=self.spec(TARGET[0],2)
  path=SimpleNamespace(read_text=lambda:'-- MODULE_START\nSELECT 1;\n-- MODULE_END')
  rows=[list(op.SOURCE_MODULE),TARGET]
  with patch.object(bundle,'sources',return_value=(path.read_text(),rows,before,after)),patch.object(bundle,'core_guard',return_value='BEGIN;\nSELECT pg_advisory_xact_lock(714602983772::bigint);\n'):
   sql=bundle.migration()
  self.assertEqual(sql.count('BEGIN;'),1);self.assertEqual(sql.count('COMMIT;'),1);self.assertNotIn(r'\n',sql)
  self.assertLess(sql.index('714602983772'),sql.index('714602983771'))
  self.assertLess(sql.index('DO $purchasing69_before_1$'),sql.index('-- MODULE_START'))
  self.assertLess(sql.index('-- MODULE_END'),sql.index('INSERT INTO lajur.migrasi_modul'))
  self.assertLess(sql.index('INSERT INTO lajur.migrasi_modul'),sql.index('DO $purchasing69_after_0$'))
  self.assertLess(sql.index('DO $purchasing69_after_2$'),sql.index('COMMIT;'))
 def test_prepare_beta_is_unsealed_and_gates_false(self):
  before=self.spec(op.SOURCE_MODULE[0],1);after=self.spec(TARGET[0],2)
  with patch.object(bundle,'sources',return_value=([],[list(op.SOURCE_MODULE),TARGET],before,after)),patch.object(bundle,'migration',return_value='NOT-SQL'):
   cfg,raw=bundle.prepare('beta',[['role',1,'actor','company']],source_app_sha='1'*40,source_db_sha='2'*40,target={'not':'approved'})
  self.assertEqual(cfg['status'],'DRAFT_NOT_FOR_BETA');self.assertEqual(cfg['rollback_min_reader'],TARGET[0]);self.assertEqual(raw,b'NOT-SQL')
  self.assertTrue(all(cfg[k]is False for k in('reader69_on68_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass')))
 def test_reuses_exact_frozen_dependencies_without_backup_copy(self):
  self.assertEqual(op.dependencies()['aset63_maintenance.py'],op.PARENT_SHA)
  self.assertEqual(set(op.dependencies()),{'aset63_maintenance.py','rekonsiliasi61_maintenance.py','pembelian60_maintenance.py','biaya69_maintenance.py','maintenance_core.py'})
if __name__=='__main__':unittest.main()
