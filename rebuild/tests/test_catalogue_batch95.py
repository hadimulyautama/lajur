"""Failure oracles for every original pinned predicate; native SQL proof is separate."""
import asyncio,hashlib,re,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import catalogue_batch95 as batch,financial_startup74 as gate
from test_financial_startup74 import Connection,AsyncConnection,Cursor

class Contract(unittest.TestCase):
 def test_all_original_scopes_and_hashes_remain_distinct(self):
  checks=tuple(gate.catalogue_checks());catalogues=batch._catalogues(checks)
  self.assertEqual(len(checks),69);self.assertEqual(len(catalogues),31)
  sql,params=batch.compile_batch(catalogues)
  self.assertIsNone(params);self.assertTrue(sql.startswith('WITH __p95_rels AS MATERIALIZED'))
  for q,p,e in catalogues:
   for name in batch.scope(q,'rels')+batch.scope(q,'funcs'):self.assertIn("'"+name+"'",sql)
  self.assertEqual(len(re.findall(r' AS c[0-9]+\b',sql)),31)
  self.assertEqual(sql.count("SELECT encode(sha256(convert_to(body::text,'UTF8')),'hex') FROM metadata"),31)
 def test_scalar_order_and_short_circuit_are_preserved(self):
  checks=tuple(gate.catalogue_checks());first=checks[0]
  c=Connection(overrides={first[0]:(None,)})
  self.assertFalse(batch.matches(c,checks));self.assertEqual(c.calls,[(first[0],first[1])])
 def test_no_row_result_wrong_length_or_wrong_type_fails_closed(self):
  checks=tuple(gate.catalogue_checks());plan=batch._plan(checks)
  for row in [None,(),[],[e for q,p,e in batch._catalogues(checks)],tuple([None]*31),tuple([None]*30)]:
   c=Connection(overrides={plan[0][0]:row})
   self.assertFalse(batch.matches(c,checks),repr(type(row)))
 def test_each_hash_and_scalar_drift_rejects(self):
  checks=tuple(gate.catalogue_checks())
  for q,p,e in checks:
   with self.subTest(query=hashlib.sha256(q.encode()).hexdigest()):
    self.assertFalse(batch.matches(Connection(overrides={q:(None,)}),checks))
 def test_bool_is_not_integer_and_no_string_coercion(self):
  for q,p,e in gate.catalogue_checks():
   if type(e)is bool:
    self.assertFalse(batch.matches(Connection(overrides={q:(int(e),)}),gate.catalogue_checks()))
 def test_no_database_result_cache_between_calls_or_connections(self):
  c=Connection();checks=tuple(gate.catalogue_checks());self.assertTrue(batch.matches(c,checks));n=len(c.calls)
  self.assertTrue(batch.matches(c,checks));self.assertEqual(len(c.calls),2*n)
  q,p,e=batch._catalogues(checks)[-1];c.overrides[q]=(None,)
  self.assertFalse(batch.matches(c,checks));self.assertTrue(batch.matches(Connection(),checks))
 def test_unknown_template_uses_original_validation(self):
  checks=(('WITH rels AS(SELECT 1) SELECT 7',None,7),)
  class Original:
   def __init__(self):self.calls=[]
   def execute(self,q,p):self.calls.append((q,p));return Cursor((7,))
  c=Original();self.assertTrue(batch.matches(c,checks));self.assertEqual(c.calls,[(checks[0][0],None)])
 def test_no_catalogue_retains_original_scalar_checks(self):
  checks=(('SELECT 7',None,7),)
  class Original:
   def execute(self,q,p):return Cursor((7,))
  self.assertTrue(batch.matches(Original(),checks))
 def test_source_template_drift_is_not_compiled(self):
  q,p,e=batch._catalogues(tuple(gate.catalogue_checks()))[0]
  self.assertIsNone(batch._plan(((q.replace('proacl','proacl_changed'),p,e),)))
 def test_database_error_propagates_without_success_or_fallback(self):
  class Broken:
   def execute(self,q,p):raise PermissionError('denied')
  with self.assertRaises(PermissionError):batch.matches(Broken(),gate.catalogue_checks())

class HealthSnapshot(unittest.TestCase):
 def test_same_request_reuses_each_original_predicate_after_batch(self):
  from app.health_catalogue import HealthCatalogue
  checks=tuple(gate.catalogue_checks());raw=Connection();wrapped=HealthCatalogue(raw,checks)
  self.assertTrue(batch.matches(wrapped,checks));n=len(raw.calls)
  self.assertTrue(batch.matches(wrapped,checks));self.assertEqual(len(raw.calls),n)
  for q,p,e in batch._catalogues(checks):self.assertEqual(wrapped.execute(q,p).fetchone(),(e,))
  self.assertEqual(len(raw.calls),n)
 def test_new_health_instance_reads_again(self):
  from app.health_catalogue import HealthCatalogue
  checks=tuple(gate.catalogue_checks());raw=Connection()
  self.assertTrue(batch.matches(HealthCatalogue(raw,checks),checks));n=len(raw.calls)
  self.assertTrue(batch.matches(HealthCatalogue(raw,checks),checks));self.assertEqual(len(raw.calls),2*n)
 def test_unknown_allowed_scope_is_not_seeded(self):
  from app.health_catalogue import HealthCatalogue
  checks=tuple(gate.catalogue_checks());raw=Connection();wrapped=HealthCatalogue(raw,())
  self.assertTrue(batch.matches(wrapped,checks));self.assertEqual(wrapped.rows,{})
 def test_bad_batch_shape_never_poisons_health_rows(self):
  from app.health_catalogue import HealthCatalogue
  checks=tuple(gate.catalogue_checks());sql,params=batch._plan(checks)[0]
  wrapped=HealthCatalogue(Connection(overrides={sql:(None,)}),checks)
  self.assertFalse(batch.matches(wrapped,checks))
  self.assertTrue(all(not q.startswith('WITH rels AS')for q,p in wrapped.rows))
 def test_drift_is_cached_as_actual_failure_never_expected_success(self):
  from app.health_catalogue import HealthCatalogue
  checks=tuple(gate.catalogue_checks());q,p,e=batch._catalogues(checks)[-1]
  wrapped=HealthCatalogue(Connection(overrides={q:(None,)}),checks)
  self.assertFalse(batch.matches(wrapped,checks));self.assertEqual(wrapped.execute(q,p).fetchone(),(None,))

class AsyncContract(unittest.IsolatedAsyncioTestCase):
 async def test_async_same_69_invariants_and_fresh_values(self):
  c=AsyncConnection();self.assertTrue(await batch.async_matches(c,gate.catalogue_checks()));n=len(c.calls)
  self.assertTrue(await batch.async_matches(c,gate.catalogue_checks()));self.assertEqual(len(c.calls),2*n)
  for q,p,e in gate.catalogue_checks():
   self.assertFalse(await batch.async_matches(AsyncConnection(overrides={q:(None,)}),gate.catalogue_checks()))
if __name__=='__main__':unittest.main()
