"""Security boundaries of the64 maintenance adapter, no database or Railway."""
import copy,hashlib,json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT)]
import aset64_maintenance as op,aset64_bundle as bundle
class Guards(unittest.TestCase):
 def setUp(self):
  self.cfg,self.sql=bundle.prepare('fixture',[['lajur_sistem_fixturea',100,'userA','companyA'],['lajur_sistem_fixtureb',101,'userB','companyB']],source_app_sha='a'*40,source_db_sha='b'*40,fixture_attestation=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id='c'*64,image_id='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8'))
  self.flags=patch.dict(os.environ,{'LAJUR_ASET64_OPERATOR_FIXTURE':'SYNTHETIC_CORE_ONLY'},clear=True);self.flags.start();self.addCleanup(self.flags.stop)
 def test_exact_rendered_fixture_contract_is_accepted_without_running_it(self):
  self.assertTrue(op.pinned());self.assertIsNone(op.validate(self.cfg,self.sql))
  self.assertEqual(hashlib.sha256(self.sql).hexdigest(),op.SQL_RENDER_SHA)
 def test_extra_config_field_and_old_rollback_reader_are_rejected(self):
  for data in(self.cfg|{'grant_private_writer':True},self.cfg|{'rollback_min_reader':'0063_otomasi_aset'}):
   with self.assertRaises(RuntimeError):op.validate(data,self.sql)
 def test_changed_sql_and_arbitrary_readiness_query_are_rejected(self):
  with self.assertRaises(RuntimeError):op.validate(self.cfg,self.sql+b'\n')
  cfg=copy.deepcopy(self.cfg);cfg['checks_after'][0][0]='SELECT true'
  with self.assertRaises(RuntimeError):op.validate(cfg,self.sql)
 def test_fixture_cannot_use_railway_environment_or_unattested_host(self):
  with patch.dict(os.environ,{'RAILWAY_PROJECT_ID':'unexpected'}):
   with self.assertRaises(RuntimeError):op.validate(self.cfg,self.sql)
  cfg=copy.deepcopy(self.cfg);cfg['fixture_attestation']['network_mode']='bridge'
  with self.assertRaises(RuntimeError):op.validate(cfg,self.sql)
 def test_missing_beta_reader_drain_restore_gates_do_not_validate(self):
  cfg,_=bundle.prepare('beta',self.cfg['system_bindings_before'],source_app_sha='a'*40,source_db_sha='b'*40,target={})
  with self.assertRaises(RuntimeError):op.validate(cfg,self.sql)
 def test_native_delta_is_exact_no_existing_privilege_added_or_removed(self):
  d=json.loads((ROOT/'qa/aset_tetap/formal64/metadata_delta64.json').read_text())
  self.assertEqual(op.canonical_sha(d),op.DELTA_SHA)
  self.assertEqual(d['acl']['removed'],[])
  self.assertTrue(all(x[0:2]==['function','registri_dependensi_aset64()']and x[4]=='EXECUTE'and not x[5]for x in d['acl']['added']))
  self.assertEqual({x[1]for x in d['definitions']['removed']},{'_kontrak_aset62()','snapshot_nonstok_kandidat(p_id uuid, p_event uuid, p_aksi text, p_data jsonb, p_asal uuid)'})
 def test_unknown_or_partial_registry_never_runs_catalogue_checks(self):
  class C:
   def execute(self,q):
    self.assertion=q;return [('0064_foreign','0'*64)]
  c=C();self.assertEqual(op.state(c,self.cfg),'FOREIGN_OR_PARTIAL_HOLD')
  self.assertEqual(c.assertion,'SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')
if __name__=='__main__':unittest.main()
