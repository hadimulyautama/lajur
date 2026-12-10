"""Control-flow fixtures only; native metadata calibration is recorded separately."""
import hashlib,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import payment_correction_startup73 as gate,lot_startup72 as prior,aset_gate62 as assets,financial_startup74 as successor74
class Cursor:
 def __init__(self,row):self.row=row
 def fetchone(self):return self.row
class Connection:
 def __init__(self,present=True,overrides=None):self.present=present;self.overrides=overrides or{};self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q in self.overrides:return Cursor(self.overrides[q])
  if q==successor74.FOOTPRINT:return Cursor((False,))
  if q==gate.FOOTPRINT:return Cursor((self.present,))
  if q in(prior.FOOTPRINT,prior.AVAILABLE,gate.AVAILABLE,assets.FOOTPRINT):return Cursor((True,))
  checks=gate.catalogue_checks()if self.present else prior.catalogue_checks()
  for sql,params,e in checks:
   if(q,p)==(sql,params):return Cursor((e,))
  raise AssertionError('Unexpected metadata query')
class AsyncCursor:
 def __init__(self,c):self.c=c
 async def fetchone(self):return self.c.fetchone()
class AsyncConnection(Connection):
 async def execute(self,q,p=None):return AsyncCursor(super().execute(q,p))
class Contract(unittest.TestCase):
 def test_real_source_seal_matches_startup(self):
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
  import payment_correction73_source as source
  _,module,_,rows=source.assembled()
  self.assertEqual(module,[gate.VERSION,gate.MIGRATION_SHA]);self.assertEqual(len(rows),69);self.assertTrue(gate.pinned())
 def test_pure_catalogue_never_calls_runtime_ready(self):
  with patch.object(prior,'ready',side_effect=AssertionError('No recursion')):
   self.assertTrue(gate.pinned());checks=list(gate.catalogue_checks())
  names=[q for q,p,e in checks];self.assertEqual(len(names),len(set(names)))
  self.assertIn((gate.REGISTRY,None,gate.MIGRATION_SHA),checks)
  self.assertIn((prior.REGISTRY,None,prior.MIGRATION_SHA),checks)
 def test_clean72_still_works_and_keeps_system(self):
  c=Connection(False);self.assertFalse(gate.installed(c));self.assertTrue(prior.ready(c));self.assertIs(assets.contract(c),prior);self.assertEqual(assets.system_catalogue(c),prior.SYSTEM_AFTER)
 def test_complete73_delegates_and_preserves_workers(self):
  for consumer in(prior,gate,assets):
   c=Connection();self.assertTrue(consumer.ready(c));self.assertIn((gate.CATALOG,None),c.calls)
  c=Connection();self.assertIs(assets.contract(c),gate);self.assertEqual(assets.system_catalogue(c),gate.SYSTEM_AFTER);self.assertTrue(assets.worker_ready(c));self.assertTrue(assets.automatic_ready(c));self.assertEqual(assets.health_readiness(c),(True,True,True))
 def test_partial73_never_falls_back(self):
  with patch.object(gate,'MIGRATION_SHA',None):
   self.assertFalse(prior.ready(Connection()))
   with self.assertRaises(ValueError):assets.contract(Connection())
   with self.assertRaises(ValueError):prior.expected_system_catalogue(Connection())
 def test_registry_acl_role_and_predecessor_must_all_match(self):
  for q,p,e in gate.catalogue_checks():
   wrong=not e if type(e)is bool else None
   self.assertFalse(gate.ready(Connection(overrides={q:(wrong,)})),hashlib.sha256(q.encode()).hexdigest())
 def test_malformed_presence_is_not_clean_absence(self):
  for value in(None,(),(1,),(None,),[True]):
   with self.assertRaises(ValueError):gate.installed(Connection(overrides={gate.FOOTPRINT:value}))
 def test_private_audit_never_needs_direct_app_select(self):
  self.assertNotIn('FROM lajur.koreksi_pembayaran73',gate.FOOTPRINT)
  for term in('proacl','proowner','relacl','policies','triggers'):self.assertIn(term,gate.CATALOG)
class AsyncContract(unittest.IsolatedAsyncioTestCase):
 async def test_complete73_sync_async_same_contract(self):
  for consumer in(prior,gate,assets):
   c=AsyncConnection();self.assertTrue(await consumer.async_ready(c));self.assertIn((gate.CATALOG,None),c.calls)
 async def test_absent73_uses72(self):
  self.assertTrue(await prior.async_ready(AsyncConnection(False)));self.assertTrue(await assets.async_ready(AsyncConnection(False)))
 async def test_partial73_stays_closed(self):
  with patch.object(gate,'MIGRATION_SHA',None):
   self.assertFalse(await prior.async_ready(AsyncConnection()));self.assertFalse(await assets.async_ready(AsyncConnection()))
if __name__=='__main__':unittest.main()
