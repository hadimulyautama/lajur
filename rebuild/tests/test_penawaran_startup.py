"""Exact DB startup bridge boundaries; native socket/restart proof is separate."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penawaran_startup43 as bridge,penawaran_gate as gate,otomasi_perusahaan_startup41 as old
class Row:
 def __init__(self,value):self.value=value
 def fetchone(self):return self.value
class Read:
 def __init__(self,footprint=None,registry=None,catalogue=None):
  self.footprint=(True,)*9 if footprint is None else footprint
  self.registry=bridge.MIGRATION_SHA if registry is None else registry
  self.catalogue=bridge.EXPECTED if catalogue is None else catalogue
  self.seen=[]
 def execute(self,q,p=None):
  self.seen.append((q,p))
  if q.startswith('SELECT to_regclass'):return Row(self.footprint)
  if q.startswith('SELECT sha256'):return Row((self.registry,))
  if q==bridge.CATALOG:return Row((self.catalogue,))
  raise AssertionError('Unexpected startup query')
class Contract(unittest.TestCase):
 def test_frozen_contract_matches_actual43_runtime_without_importing_it_at_startup(self):
  self.assertEqual((bridge.VERSION,bridge.MIGRATION_SHA,bridge.CATALOG,bridge.EXPECTED,bridge.SYSTEM_AFTER),(gate.VERSION,gate.MIGRATION_SHA,gate.CATALOG,gate.EXPECTED,gate.AUTOMATION41_AFTER))
 def test_absent43_preserves_the_exact_old41_contract(self):
  c=Read((False,)*9);self.assertEqual(bridge.expected_system_catalogue(c),old.EXPECTED);self.assertEqual(len(c.seen),1)
 def test_complete43_requires_registry_and_full_catalogue_before_new41_digest(self):
  c=Read();self.assertEqual(bridge.expected_system_catalogue(c),bridge.SYSTEM_AFTER);self.assertEqual(len(c.seen),3)
 def test_each_missing_footprint_rejects_partial43(self):
  for index in range(9):
   with self.subTest(index=index):
    footprint=[True]*9;footprint[index]=False
    with self.assertRaises(ValueError):bridge.expected_system_catalogue(Read(tuple(footprint)))
 def test_bare_alternate_hash_never_skips_registry_or_own43_metadata(self):
  for c in (Read(registry='0'*64),Read(catalogue='0'*64)):
   with self.assertRaises(ValueError):bridge.expected_system_catalogue(c)
if __name__=='__main__':unittest.main()
