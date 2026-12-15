"""Owned adapter/source provenance delta. These are not native/financial proofs."""
import hashlib,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'rebuild/tools'))
import next108_bridge_source as bridge
class AssetContract(unittest.TestCase):
 def test_imported_asset_source_binds_handoff_and_explicit_integrator_delta(self):
  pin=json.loads((ROOT/'rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
  self.assertEqual(pin['source_commit'],'8cd3664dd20e387bf71b02b117eef4ac574f2e63');self.assertEqual(len(pin['pins']),11)
  for name,h in pin['pins'].items():self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),h,name)
  self.assertEqual(set(pin['integration_deltas']),{'rebuild/qa/aset_tetap/adjustment108/native/01_helpers.sql'})
  for name,h in pin['handoff_pins'].items():
   if name not in pin['integration_deltas']:self.assertEqual(h,pin['pins'][name])
  self.assertIn("IS DISTINCT FROM(CASE",(ROOT/'rebuild/qa/aset_tetap/adjustment108/native/01_helpers.sql').read_text())
 def test_existing_numbering_engine_matches_source_owned_evidence(self):
  self.assertEqual(bridge.ENGINE_CODES,('AT','SUSUT'))
  adapter=(ROOT/'backend/migrations/pending_asset_event_adapter.sql').read_text()
  self.assertIn("THEN'SUSUT'ELSE'AT'END",adapter);self.assertIn("'catat'::text,NULL::uuid",adapter)
  self.assertIn('IS DISTINCT FROM',adapter);self.assertIn('REVOKE ALL',adapter)
  for mutation in('GRANT ','INSERT INTO','UPDATE lajur.','DELETE FROM'):self.assertNotIn(mutation,adapter)
  helper=(ROOT/'rebuild/qa/aset_tetap/adjustment108/native/01_helpers.sql').read_text();self.assertIn("(machine,e,'catat')",helper)
 def test_queue_uses_same_occurrences_and_never_reposts_reversed_completion(self):
  sql=(ROOT/'backend/migrations/pending_asset_due_adapter.sql').read_text()
  self.assertEqual(sql.count('_kewajiban_susut_penyesuaian('),1)
  self.assertIn('WHERE NOT x.journal_valid',sql);self.assertIn('WHERE x.last_kind IS NULL',sql)
  self.assertIn('x.version_id,x.ordinal',sql);self.assertIn('LIMIT p_limit',sql)
  self.assertNotIn('INSERT INTO',sql);self.assertNotIn('GRANT ',sql)
 def test_generated_bridges_match_actual_native108_metadata(self):
  meta=json.loads((ROOT/'rebuild/qa/next108/BRIDGE-SOURCE108-METADATA.json').read_text())
  pin=hashlib.sha256(json.dumps(meta,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  self.assertEqual(pin,'04d45628cfbff23526712b1cfee31a9855c9288975029daf7e3322d30265c376')
  out=bridge.prepare(meta,expected_metadata_sha256=pin)
  for key,name in [('worker_sql','pending_asset_worker_bridge.sql'),('source37_sql','pending_journal_source_bridge.sql')]:
   self.assertEqual((ROOT/'backend/migrations'/name).read_text(),out[key]+'\n')
 def test_privileged_hook_contract_is_exact_not_arbitrary_security_definer(self):
  guard=bridge.PRIVATE_ACL
  self.assertIn('p.prosecdef=item.security_definer',guard);self.assertIn("p.proconfig=ARRAY['search_path=pg_catalog']",guard)
  self.assertIn("r.rolname='lajur_pilot_owner'",guard);self.assertIn('a.grantee<>p.proowner',guard)
if __name__=='__main__':unittest.main()
