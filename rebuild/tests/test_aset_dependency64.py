"""Successor64 gates: partial installation and worker/reader boundaries."""
import os,sys,unittest,hashlib,asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app import aset_gate62 as gate,aset_startup62 as v62,aset_startup63 as v63,aset_startup64 as v64,aset_startup65 as v65,aset_startup66 as v66,pengadaan_startup67 as v67,receiving_startup68 as v68,purchasing_startup69 as v69,lot_startup72 as v72,payment_correction_startup73 as v73,financial_startup74 as v74,aset_otomasi63 as status
from app import rekonsiliasi_bank_gate as bank
class Boundaries(unittest.TestCase):
 def setUp(self):
  for module in(v65,v66,v67,v68,v69,v72,v73,v74):
   absent=patch.object(module,'installed',return_value=False);absent.start();self.addCleanup(absent.stop)
 def test_bare_successor_is_present_even_when_features_off(self):
  class C:
   def execute(self,q,p=None):
    if q==gate.FOOTPRINT: value='registri_dependensi_aset64'in q
    elif q==v64.FOOTPRINT:value=True
    else:raise AssertionError(q)
    return SimpleNamespace(fetchone=lambda:(value,))
  c=C()
  with patch.dict(os.environ,{},clear=True),patch.object(v64,'ready',return_value=False)as current,patch.object(v63,'ready')as old:
   self.assertTrue(gate.installed(c));self.assertEqual(gate.health_readiness(c),(True,False,False))
   self.assertFalse(bank.ready(c));self.assertFalse(old.called);self.assertEqual(current.call_count,2)
 def test_successor_never_falls_back_after_drift(self):
  with patch.object(v64,'installed',return_value=True),patch.object(v64,'ready',return_value=False),patch.object(v63,'ready')as old:
   self.assertFalse(gate.ready(object()));self.assertFalse(gate.automatic_ready(object()));self.assertFalse(gate.worker_ready(object()));old.assert_not_called()
 def test_worker_rejects_valid63_but_reader_can_display63(self):
  with patch.object(v64,'installed',return_value=False),patch.object(v63,'installed',return_value=True),patch.object(v63,'ready',return_value=True):
   c=object();self.assertTrue(gate.automatic_ready(c));self.assertFalse(gate.worker_ready(c));self.assertIs(gate.contract(c),v63)
 def test_worker_accepts_only_exact64(self):
  for valid in(True,False):
   with patch.object(v64,'installed',return_value=True),patch.object(v64,'ready',return_value=valid):
    self.assertIs(gate.worker_ready(object()),valid)
 def test_automation_presentation_never_accepts_register_only62(self):
  with patch.object(gate,'enabled',return_value=True),patch.object(gate,'contract',return_value=v62),patch.object(v62,'installed')as inspect:
   available,_=status._available(object());self.assertFalse(available);inspect.assert_not_called()
 def test_source_and_predecessor_pins_are_not_guessed(self):
  sys.path.insert(0,str(ROOT/'tools'));import aset64_source
  raw=(ROOT/'migrations'/f'{v64.VERSION}.sql').read_bytes()
  self.assertTrue(v64.pinned());self.assertEqual(hashlib.sha256(raw).hexdigest(),v64.MIGRATION_SHA)
  self.assertEqual(aset64_source.render().encode(),raw)
  for module in(v62,v63):
   self.assertEqual(hashlib.sha256((ROOT/'migrations'/f'{module.VERSION}.sql').read_bytes()).hexdigest(),module.MIGRATION_SHA)
 def test_missing_pin_and_wrong_predecessor_fail_closed(self):
  with patch.object(v64,'EXPECTED',None):self.assertFalse(v64.pinned())
  with patch.object(v63,'MIGRATION_SHA','f'*64):self.assertFalse(v64.pinned())
 def test_manifest_has_only_unique_read_queries_and_exact_registry(self):
  checks=list(v64.catalogue_checks());self.assertEqual(len(checks),56)
  self.assertEqual(len({(q,str(p))for q,p,e in checks}),56)
  self.assertIn((v64.REGISTRY,None,v64.MIGRATION_SHA),checks)
  self.assertTrue(all(q.lstrip().startswith(('SELECT','WITH'))for q,p,e in checks))
class AsyncBoundary(unittest.IsolatedAsyncioTestCase):
 async def test_partial64_does_not_fallback_to63(self):
  c=SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(fetchone=AsyncMock(return_value=(True,)))))
  async def execute(q,p=None):
   present={v74.FOOTPRINT:False,v73.FOOTPRINT:False,v72.FOOTPRINT:False,v69.FOOTPRINT:False,v68.FOOTPRINT:False,v67.FOOTPRINT:False,v66.FOOTPRINT:False,v65.FOOTPRINT:False,v64.FOOTPRINT:True}
   if q not in present:raise AssertionError('Unexpected successor query: '+q)
   return SimpleNamespace(fetchone=AsyncMock(return_value=(present[q],)))
  c.execute=execute
  with patch.object(v64,'async_ready',new=AsyncMock(return_value=False))as new,patch.object(v63,'async_ready',new=AsyncMock())as old:
   self.assertFalse(await gate.async_ready(c));new.assert_awaited_once_with(c);old.assert_not_awaited()
if __name__=='__main__':unittest.main()
