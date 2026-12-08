"""Pure typed-maintenance67 guards; no operator, DB, Docker or native execution."""
import copy,hashlib,os
from pathlib import Path
from types import SimpleNamespace
import sys,unittest
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import pengadaan67_maintenance as op
import pengadaan67_bundle as bundle
TARGET=['0067_pengadaan_barang_komersial','7'*64]
def snapshots():
 tables={'migrasi_modul':dict(count=63,sha256='registry66')}
 tables.update({n:dict(count=0,sha256='empty')for n in op.EMPTY_CONTEXTS})
 tables.update({'fact_'+str(n):dict(count=n,sha256='immutable-'+str(n))for n in range(183)})
 before=dict(tables=tables,sequences={n:[17,True]for n in op.shared.SEQUENCES},database_locale=['UTF8','C.UTF-8'],data_hash_algorithm='canonical')
 after=copy.deepcopy(before);after['tables']['migrasi_modul']=dict(count=64,sha256='registry67')
 return before,after
def delta():
 return dict(definitions=dict(removed=[['function','old()',[]]],added=[['function','new()',[]]]),acl=dict(removed=[],added=[['function','new()','lajur_pilot_owner','lajur_pilot_owner','EXECUTE',False]]))
class TransitionGuards(unittest.TestCase):
 def check(self,before,after,*,change=None,expected_delta=None):
  change=delta()if change is None else change
  with patch.object(op,'TARGET_METADATA','a'*64),patch.object(op,'DELTA_SHA',op.canonical_sha(change)if expected_delta is None else expected_delta),patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,'a'*64]),patch.object(op.shared,'metadata_delta',return_value=change):
   return op.transition(before,after)
 def test_exact_function_only_transition_preserves_186_tables(self):
  a,b=snapshots();self.assertEqual(self.check(a,b),delta());self.assertEqual(len(a['tables']),186);self.assertEqual(set(a['tables']),set(b['tables']))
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
 def test_column_table_trigger_definition_change_rejected_even_if_delta_hash_matches(self):
  for kind in('column','table','trigger','index','constraint','policy'):
   with self.subTest(kind=kind):
    a,b=snapshots();d=delta();d['definitions']['added'].append([kind,'forbidden',[]])
    with self.assertRaisesRegex(RuntimeError,'Only function'):self.check(a,b,change=d)
 def test_relation_acl_change_rejected_even_if_delta_hash_matches(self):
  a,b=snapshots();d=delta();d['acl']['added'].append(['relation','fact_1','PUBLIC','owner','SELECT',False])
  with self.assertRaisesRegex(RuntimeError,'Only function'):self.check(a,b,change=d)
 def test_sequence_value_and_membership_unchanged(self):
  a,b=snapshots();b['sequences'][next(iter(op.shared.SEQUENCES))][0]=18
  with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(a,b)
  a,b=snapshots();a['sequences'].pop(next(iter(op.shared.SEQUENCES)));b['sequences']=copy.deepcopy(a['sequences'])
  with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(a,b)
 def test_registry_advances_once(self):
  a,b=snapshots();b['tables']['migrasi_modul']['count']=65
  with self.assertRaisesRegex(RuntimeError,'Registry63-to64'):self.check(a,b)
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
  rows=[[str(n).zfill(4)+'_module','1'*64]for n in range(4,67)];rows[-1]=list(op.SOURCE_MODULE)
  cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation='e'*32,budget_seconds=90,rollback_min_reader=TARGET[0],modules_before=rows,modules_after=rows+[TARGET],checks_before=[['SELECT true',True,'source66']],checks_after=[['SELECT true',True,'target67']],dependencies=op.dependencies(),main_sha256='2'*64,sql_sha256=hashlib.sha256(raw).hexdigest(),source_app_sha='3'*40,source_db_sha='4'*40,system_bindings_before=[['lajur_sistem_a',123,'actor','company']])
  if kind=='fixture':
   cfg['fixture_attestation']=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='5'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
  else:cfg.update(status='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW',target=dict(op.shared.SCOPE,RAILWAY_DEPLOYMENT_ID='12345678-1234-1234-1234-123456789abc'),reader67_on66_flag0_verified=True,old_readers_drained=True,workers0_verified=True,operator_rehearsal_pass=True,source_target_restore_pass=True)
  return cfg,raw
 def validate(self,cfg,raw):
  env={'LAJUR_PENGADAAN67_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'}if cfg['kind']=='fixture'else dict(cfg['target'],RAILWAY_GIT_COMMIT_SHA=cfg['source_db_sha'])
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
  for key in('reader67_on66_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'):
   with self.subTest(gate=key):
    cfg,raw=self.config('beta');cfg[key]=False
    with self.assertRaisesRegex(RuntimeError,'gates incomplete'):self.validate(cfg,raw)
 def test_registry_may_not_skip_or_repeat(self):
  cfg,raw=self.config();cfg['modules_before'].pop()
  with self.assertRaisesRegex(RuntimeError,'predecessor registry'):self.validate(cfg,raw)
 def test_minimum_rollback_reader_is_67(self):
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
  return SimpleNamespace(VERSION=version,CORE_AFTER='corehash',catalogue_checks=lambda:[('SELECT %s',(True,),True)]*n)
 def test_catalogue_queries_read_from_spec_without_fixed_count(self):
  for n in(1,3):
   checks=bundle.checks(self.spec('0067_unit',n));self.assertEqual(len(checks),n+2)
   self.assertEqual(checks[-1][2],'ledger index32')
 def test_prepare_beta_is_unsealed_and_gates_false(self):
  before=self.spec(op.SOURCE_MODULE[0],1);after=self.spec(TARGET[0],2)
  with patch.object(bundle,'sources',return_value=([],[list(op.SOURCE_MODULE),TARGET],before,after)),patch.object(bundle,'migration',return_value='NOT-SQL'):
   cfg,raw=bundle.prepare('beta',[['role',1,'actor','company']],source_app_sha='1'*40,source_db_sha='2'*40,target={'not':'approved'})
  self.assertEqual(cfg['status'],'DRAFT_NOT_FOR_BETA');self.assertEqual(cfg['rollback_min_reader'],TARGET[0]);self.assertEqual(raw,b'NOT-SQL')
  self.assertTrue(all(cfg[k]is False for k in('reader67_on66_flag0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass')))
 def test_reuses_exact_frozen_dependencies_without_backup_copy(self):
  self.assertEqual(op.dependencies()['aset63_maintenance.py'],op.PARENT_SHA)
  self.assertEqual(set(op.dependencies()),{'aset63_maintenance.py','rekonsiliasi61_maintenance.py','pembelian60_maintenance.py','biaya69_maintenance.py','maintenance_core.py'})
if __name__=='__main__':unittest.main()
