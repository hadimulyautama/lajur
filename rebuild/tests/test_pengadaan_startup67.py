"""Pure startup67 contracts with fake connections; no database or network."""
import hashlib,sys,unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengadaan_startup67 as m
CHANGED='SELECT changed_catalogue67'
UNCHANGED='SELECT unchanged_catalogue67'
KEY=hashlib.sha256(CHANGED.encode()).hexdigest()
def predecessor_checks():
 return [(CHANGED,None,'e'*64),(UNCHANGED,('bound-value',),True),(m.prior.REGISTRY,None,m.PRIOR_MIGRATION_SHA)]
@contextmanager
def calibrated(**overrides):
 values=dict(MIGRATION_SHA='a'*64,EXPECTED='b'*64,SYSTEM_AFTER='c'*64,CORE_AFTER='d'*64,PRIOR_BEFORE={KEY:'e'*64},PRIOR_AFTER={KEY:'f'*64})
 values.update(overrides)
 with patch.multiple(m,**values),patch.object(m.prior,'pinned',return_value=True),patch.object(m.prior,'catalogue_checks',side_effect=predecessor_checks):
  yield
class Fake:
 def __init__(self,values):self.values=values;self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p));value=self.values[q]
  class Result:
   def fetchone(self):return value
  return Result()
class AsyncFake:
 def __init__(self,values):self.values=values;self.calls=[]
 async def execute(self,q,p=None):
  self.calls.append((q,p));value=self.values[q]
  class Result:
   async def fetchone(self):return value
  return Result()
def answers():
 return {m.FOOTPRINT:(True,),**{q:(e,)for q,p,e in m.catalogue_checks()}}
class Catalogue67(unittest.TestCase):
 def test_tables_unchanged_and_all_expected_functions_covered(self):
  self.assertIs(m.TABLES,m.prior.TABLES)
  self.assertEqual(len(m.FUNCTIONS),len(set(m.FUNCTIONS)))
  self.assertTrue(set(m.prior.FUNCTIONS)<=set(m.FUNCTIONS))
  self.assertTrue(set(m.CHANGED_FUNCTIONS+m.NEW_FUNCTIONS)<=set(m.FUNCTIONS))
  for name in m.CHANGED_FUNCTIONS+m.NEW_FUNCTIONS:self.assertIn("'"+name+"'",m.CATALOG)
 def test_no_table_catalogue_rewrite(self):
  import re
  pattern=r'c.relname IN\([^)]*\)'
  self.assertEqual(re.search(pattern,m.CATALOG).group(),re.search(pattern,m.prior.CATALOG).group())
 def test_footprint_detects_any_new_private_public_registry_function(self):
  for name in m.NEW_FUNCTIONS:self.assertIn("'"+name+"'",m.FOOTPRINT)
  self.assertIn(m.VERSION,m.STARTUP_FOOTPRINT);self.assertNotIn('to_regclass',m.FOOTPRINT)
 def test_registry_replaced_once_and_other_queries_preserved(self):
  with calibrated():
   self.assertTrue(m.pinned());checks=list(m.catalogue_checks())
   self.assertEqual(len(checks),len(predecessor_checks())+1)
   self.assertIn((CHANGED,None,'f'*64),checks)
   self.assertIn((UNCHANGED,('bound-value',),True),checks)
   self.assertEqual(sum(q==m.REGISTRY for q,p,e in checks),1)
   self.assertNotIn(m.prior.REGISTRY,[q for q,p,e in checks])
   self.assertEqual(checks[-1],(m.CATALOG,None,'b'*64))
 def test_each_missing_calibration_pin_fails_closed(self):
  for key in('MIGRATION_SHA','EXPECTED','SYSTEM_AFTER','CORE_AFTER','PRIOR_BEFORE','PRIOR_AFTER'):
   with self.subTest(pin=key),calibrated(**{key:None}):self.assertFalse(m.pinned())
 def test_unreviewed_predecessor_source_or_check_rejected(self):
  with calibrated(),patch.object(m.prior,'MIGRATION_SHA','0'*64):self.assertFalse(m.pinned())
  with calibrated(PRIOR_BEFORE={KEY:'0'*64}):self.assertFalse(m.pinned())
  with calibrated(PRIOR_AFTER={}):self.assertFalse(m.pinned())
  with calibrated(PRIOR_AFTER={'0'*64:'f'*64}):self.assertFalse(m.pinned())
 def test_unknown_substitution_key_cannot_claim_a_missing_before_value(self):
  with calibrated(PRIOR_BEFORE={'0'*64:None},PRIOR_AFTER={'0'*64:'f'*64}):self.assertFalse(m.pinned())
 def test_registry_is_not_an_arbitrary_metadata_substitution(self):
  with calibrated(PRIOR_BEFORE={m.PRIOR_REGISTRY_SHA:m.PRIOR_MIGRATION_SHA},PRIOR_AFTER={m.PRIOR_REGISTRY_SHA:'f'*64}):self.assertFalse(m.pinned())
 def test_duplicate_predecessor_query_hashes_rejected(self):
  with calibrated(),patch.object(m.prior,'catalogue_checks',return_value=predecessor_checks()+[predecessor_checks()[0]]):self.assertFalse(m.pinned())
 def test_prior_must_itself_be_pinned(self):
  with calibrated(),patch.object(m.prior,'pinned',return_value=False):self.assertFalse(m.pinned())
class SyncReadiness67(unittest.TestCase):
 def test_unpinned_does_not_issue_any_readiness_query(self):
  c=Fake({})
  with patch.object(m,'pinned',return_value=False):self.assertFalse(m.ready(c))
  self.assertEqual(c.calls,[])
 def test_exact_readiness_and_parameters(self):
  with calibrated():
   c=Fake(answers());self.assertTrue(m.ready(c));self.assertIn((UNCHANGED,('bound-value',)),c.calls)
 def test_partial_or_mismatched_metadata_is_not_ready(self):
  with calibrated():
   values=answers();values[m.FOOTPRINT]=(False,);c=Fake(values);self.assertFalse(m.ready(c));self.assertEqual(len(c.calls),1)
   values=answers();values[CHANGED]=('bad',);self.assertFalse(m.ready(Fake(values)))
 def test_expected_system_absent_returns_none_without_successor_query(self):
  c=Fake({m.STARTUP_FOOTPRINT:(False,)})
  with patch.object(m,'ready')as ready:self.assertIsNone(m.expected_system_catalogue(c));ready.assert_not_called()
 def test_expected_system_partial_unknown_or_unverified_is_explicit_error(self):
  for present in((True,),(None,),None):
   with self.subTest(present=present),patch.object(m,'ready',return_value=False):
    with self.assertRaisesRegex(ValueError,'Pengadaan Barang'):m.expected_system_catalogue(Fake({m.STARTUP_FOOTPRINT:present}))
 def test_verified_system_returns_calibrated_hash(self):
  with calibrated(),patch.object(m,'ready',return_value=True):
   self.assertEqual(m.expected_system_catalogue(Fake({m.STARTUP_FOOTPRINT:(True,)})),'c'*64)
class AsyncReadiness67(unittest.IsolatedAsyncioTestCase):
 async def test_unpinned_issues_no_query(self):
  c=AsyncFake({})
  with patch.object(m,'pinned',return_value=False):self.assertFalse(await m.async_ready(c))
  self.assertEqual(c.calls,[])
 async def test_exact_and_bound_parameters(self):
  with calibrated():
   c=AsyncFake(answers());self.assertTrue(await m.async_ready(c));self.assertIn((UNCHANGED,('bound-value',)),c.calls)
 async def test_partial_and_mismatched_metadata_rejected(self):
  with calibrated():
   values=answers();values[m.FOOTPRINT]=(False,);self.assertFalse(await m.async_ready(AsyncFake(values)))
   values=answers();values[CHANGED]=('wrong',);self.assertFalse(await m.async_ready(AsyncFake(values)))
class SharedGate67(unittest.TestCase):
 def test_partial67_never_falls_back_to_valid66_even_with_switches_off(self):
  from app import aset_gate62 as gate
  with patch.object(gate.financial,'installed',return_value=False),patch.object(gate.correction,'installed',return_value=False),patch.object(gate.lot,'installed',return_value=False),patch.object(gate.settlements,'installed',return_value=False),patch.object(gate.receiving,'installed',return_value=False),patch.object(m,'installed',return_value=True),patch.object(m,'ready',return_value=False),patch.object(gate.tax_purchasing,'ready')as prior:
   c=object();self.assertFalse(gate.ready(c));self.assertFalse(gate.worker_ready(c));self.assertFalse(gate.automatic_ready(c));prior.assert_not_called()
 def test_exact67_system_catalogue_and_health_are_from_the_same_contract(self):
  from app import aset_gate62 as gate
  # This fixture explicitly models schema67, before the financial74 successor exists.
  with patch.object(gate.financial,'present',return_value=False),patch.object(gate.financial,'installed',return_value=False),patch.object(gate.correction,'installed',return_value=False),patch.object(gate.lot,'installed',return_value=False),patch.object(gate.settlements,'installed',return_value=False),patch.object(gate.receiving,'installed',return_value=False),patch.object(gate,'installed',return_value=True),patch.object(m,'installed',return_value=True),patch.object(m,'ready',return_value=True):
   c=object();self.assertEqual(gate.health_readiness(c),(True,True,True));self.assertEqual(gate.system_catalogue(c),m.SYSTEM_AFTER)
if __name__=='__main__':unittest.main()
