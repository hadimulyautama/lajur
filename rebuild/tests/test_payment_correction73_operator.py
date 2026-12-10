"""Meaningful migration safety invariants; pure controls, never DB/freeze/CI."""
import copy,hashlib,json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'rebuild/tools'))
import payment_correction73_maintenance as op
import payment_correction73_bundle as bundle

def snapshots():
 tables={name:dict(count=0,sha256='context',order='PK')for name in op.EMPTY_CONTEXTS}
 tables['migrasi_modul']=dict(count=69,sha256='registry72',order='PK')
 tables.update({'fact_'+str(i):dict(count=i,sha256='all-original-columns',order='PK')for i in range(212-len(tables))})
 before=dict(tables=tables,sequences={name:[17,True]for name in op.shared.SEQUENCES},database_locale=['UTF8','en_US.utf8'],data_hash_algorithm='canonical')
 after=copy.deepcopy(before);after['tables']['migrasi_modul']=dict(count=70,sha256='registry73',order='PK');after['tables']['koreksi_pembayaran73']=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK');return before,after
class Transition(unittest.TestCase):
 def check(self,before,after):
  delta=dict(definitions=dict(removed=[],added=[]),acl=dict(removed=[],added=[]))
  with patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,op.TARGET_METADATA]),patch.object(op.shared,'metadata_delta',return_value=delta),patch.object(op,'DELTA_SHA',op.canonical_sha(delta)):
   return op.transition(before,after)
 def test_one_new_empty_audit_preserves_all212_old_tables_and_four_sequences(self):
  a,b=snapshots();self.assertEqual((len(a['tables']),len(b['tables'])),(212,213));self.check(a,b)
 def test_changed_old_fact_even_an_unprojected_field_is_rejected(self):
  a,b=snapshots();b['tables']['fact_7']['unprojected']='changed'
  with self.assertRaisesRegex(RuntimeError,'Existing facts changed'):self.check(a,b)
 def test_new_audit_cannot_be_prepopulated_or_fake_empty(self):
  for delta in(dict(count=1),dict(sha256='not-empty')):
   a,b=snapshots();b['tables']['koreksi_pembayaran73'].update(delta)
   with self.assertRaisesRegex(RuntimeError,'must start empty'):self.check(a,b)
 def test_missing_old_table_extra_new_table_wrong_marker_or_sequences_hold(self):
  for change in('missing','extra','marker','sequence','locale','context'):
   a,b=snapshots()
   if change=='missing':del b['tables']['fact_0']
   elif change=='extra':b['tables']['other']=dict(count=0)
   elif change=='marker':b['tables']['migrasi_modul']['count']=69
   elif change=='sequence':b['sequences'][next(iter(b['sequences']))][0]+=1
   elif change=='locale':b['database_locale']=['UTF8','other']
   else:b['tables'][next(iter(op.EMPTY_CONTEXTS))]['count']=1
   with self.subTest(change=change),self.assertRaises(RuntimeError):self.check(a,b)
class Configuration(unittest.TestCase):
 def fixture(self):
  att=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='c'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8')
  return bundle.prepare('fixture',[['lajur_sistem_a',16,'actor','company']],source_app_sha='a'*40,source_db_sha='b'*40,fixture_attestation=att)
 def test_frozen_dependencies_exact_and_no_backup_engine_fork(self):
  self.assertTrue(op.pinned());op.inherited()
  for n,h in op.dependencies().items():self.assertEqual(hashlib.sha256((ROOT/'rebuild/tools'/n).read_bytes()).hexdigest(),h,n)
  self.assertEqual(op.SOURCE_METADATA,op.predecessor.TARGET_METADATA)
 def test_renderer_has_one_commit_exact_source_and_guarded_successor(self):
  sql=bundle.migration();self.assertEqual(hashlib.sha256(sql.encode()).hexdigest(),op.SQL_RENDER_SHA);self.assertEqual(sql.count('COMMIT;'),1);self.assertIn('LAJUR_CORRECTION_0073_COMMITTED',sql);self.assertNotIn('LAJUR_PACKAGE_0071_0072_COMMITTED',sql)
 def test_valid_fixture_config_is_pure_and_wrong_scope_is_rejected(self):
  cfg,sql=self.fixture()
  with patch.dict(os.environ,{'LAJUR_PAYMENT73_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True):
   op.validate(cfg,sql)
   for field,value in [('rollback_min_reader','0072_lot_fisik'),('modules_after',cfg['modules_before']),('dependencies',{}),('budget_seconds',91),('system_bindings_before',[])]:
    changed=copy.deepcopy(cfg);changed[field]=value
    with self.subTest(field=field),self.assertRaises(RuntimeError):op.validate(changed,sql)
   with self.assertRaises(RuntimeError):op.validate(cfg,sql+b'--altered')
   for field,value in [('owner','another'),('network_mode','bridge')]:
    changed=copy.deepcopy(cfg);changed['fixture_attestation'][field]=value
    with self.assertRaises(RuntimeError):op.validate(changed,sql)
 def test_beta_draft_cannot_run_as_fixture_or_authorize_missing_gates(self):
  cfg,sql=bundle.prepare('beta',[['lajur_sistem_a',16,'actor','company']],source_app_sha='a'*40,source_db_sha='b'*40,target={})
  with self.assertRaises(RuntimeError):op.validate(cfg,sql)
 def test_unknown_commit_state_never_authorizes_sql_retry_or_old_reader(self):
  for state in('SOURCE72','COMMITTED73','UNKNOWN_HOLD','FOREIGN_OR_PARTIAL_HOLD'):
   r=op.recovery_receipt(state,TimeoutError());self.assertTrue(r['sql_must_not_be_replayed']);self.assertEqual(r['retry_policy'],'NO_SQL_RETRY');self.assertEqual(r['minimum_reader'],'0073_koreksi_pembayaran_tunggal');self.assertEqual(r['required_flag'],'0')
 def test_unpinned_operator_stops_before_loading_or_connecting(self):
  with patch.object(op,'TARGET_METADATA',None),patch.object(op,'inherited',return_value=None):
   self.assertFalse(op.pinned())
   with self.assertRaisesRegex(RuntimeError,'Unpinned'):op.run({},b'')
if __name__=='__main__':unittest.main()
