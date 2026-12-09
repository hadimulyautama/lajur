import copy,hashlib,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import advances70_maintenance as op,advances70_bundle as bundle

def snapshots():
 tables={n:dict(count=0,sha256='context')for n in op.EMPTY_CONTEXTS}
 tables['migrasi_modul']=dict(count=66,sha256='registry69')
 tables.update({'fact_'+str(i):dict(count=i,sha256='unchanged')for i in range(194)})
 a=dict(tables=tables,sequences={n:[17,True]for n in op.shared.SEQUENCES},database_locale=['UTF8','C.UTF-8'],data_hash_algorithm='canonical');b=copy.deepcopy(a)
 b['tables']['migrasi_modul']=dict(count=67,sha256='registry70');b['tables'].update({n:dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')for n in op.NEW_TABLES});return a,b
class Transition(unittest.TestCase):
 def check(self,a,b):
  d=dict(definitions=dict(removed=[],added=[]),acl=dict(removed=[],added=[]))
  with patch.object(op,'DELTA_SHA',op.canonical_sha(d)),patch.object(op.shared,'metadata_digest',side_effect=[op.SOURCE_METADATA,op.TARGET_METADATA]),patch.object(op.shared,'metadata_delta',return_value=d):return op.transition(a,b)
 def test_197_to_200_preserves_every_old_fact_and_four_sequences(self):
  a,b=snapshots();self.assertEqual(len(a['tables']),197);self.assertEqual(len(b['tables']),200);self.check(a,b)
 def test_no_old_column_projection_or_fact_change_is_ignored(self):
  a,b=snapshots();b['tables']['fact_1']['sha256']='modified'
  with self.assertRaisesRegex(RuntimeError,'Existing facts'):self.check(a,b)
 def test_three_new_tables_start_empty(self):
  for n in op.NEW_TABLES:
   a,b=snapshots();b['tables'][n]['count']=1
   with self.assertRaisesRegex(RuntimeError,'must start empty'):self.check(a,b)
 def test_sequences_registry_and_private_contexts_preserved(self):
  a,b=snapshots();b['sequences'][next(iter(b['sequences']))][0]=18
  with self.assertRaisesRegex(RuntimeError,'sequence'):self.check(a,b)
  a,b=snapshots();b['tables']['migrasi_modul']['count']=68
  with self.assertRaisesRegex(RuntimeError,'Registry'):self.check(a,b)
  a,b=snapshots();b['tables'][next(iter(op.EMPTY_CONTEXTS))]['count']=1
  with self.assertRaisesRegex(RuntimeError,'context'):self.check(a,b)
 def test_unknown_or_source_observation_never_authorizes_sql_retry(self):
  for state in ['SOURCE69','COMMITTED70','UNKNOWN_HOLD']:
   r=op.recovery_receipt(state,TimeoutError());self.assertTrue(r['sql_must_not_be_replayed']);self.assertEqual(r['retry_policy'],'NO_SQL_RETRY')
 def test_sealed_source_and_renderer_match_native_calibration(self):
  raw,rows,before,after=bundle.sources();self.assertTrue(after.pinned());self.assertTrue(op.pinned());self.assertEqual(hashlib.sha256(bundle.migration().encode()).hexdigest(),op.SQL_RENDER_SHA);self.assertEqual(op.canonical_sha(bundle.checks(after)),op.CHECKS_AFTER_SHA)
if __name__=='__main__':unittest.main()
