"""Partial successors must not fall back to an older accepted reader."""
import os,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_gate62 as asset,aset_startup62 as cash,aset_startup63 as system
from app import rekonsiliasi_bank_gate as bank
class ReaderBoundary(unittest.TestCase):
 def test_system_footprint_selects_system_even_with_all_flags_off(self):
  c=object()
  with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'0','LAJUR_ASET_TETAP_WRITE_ENABLED':'0'},clear=True),patch.object(system,'installed',return_value=True),patch.object(system,'ready',return_value=False)as current,patch.object(cash,'ready')as old:
   self.assertFalse(asset.ready(c));current.assert_called_once_with(c);old.assert_not_called()
 def test_bank_never_uses_old_contract_if_partial_asset_successor_exists(self):
  c=object()
  with patch.object(asset,'installed',return_value=True),patch.object(asset,'ready',return_value=False),patch.object(bank,'_contract')as old:
   self.assertFalse(bank.ready(c));old.assert_not_called()
 def test_code_rollback_core62_remains_available_only_before_system_footprint(self):
  c=object()
  with patch.object(system,'installed',return_value=False),patch.object(cash,'ready',return_value=True)as core:
   self.assertTrue(asset.ready(c));core.assert_called_once_with(c)
 def test_flags_do_not_make_unpinned_system_metadata_ready(self):
  with patch.object(system,'EXPECTED',None):self.assertFalse(system.pinned())
 def test_public_probes_do_not_read_private_migration_table(self):
  for q in(asset.FOOTPRINT,system.FOOTPRINT,system.CATALOG,system.REGISTRY):self.assertNotIn('lajur.migrasi_modul',q)
class AsyncBoundary(unittest.IsolatedAsyncioTestCase):
 async def test_async_system_successor_never_falls_back(self):
  c=SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(fetchone=AsyncMock(return_value=(True,)))))
  with patch.object(system,'async_ready',new=AsyncMock(return_value=False))as new,patch.object(cash,'async_ready',new=AsyncMock())as old:
   self.assertFalse(await asset.async_ready(c));new.assert_awaited_once_with(c);old.assert_not_awaited()
if __name__=='__main__':unittest.main()
