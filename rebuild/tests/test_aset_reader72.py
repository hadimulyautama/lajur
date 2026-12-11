"""Partial successors must not fall back to an older accepted reader."""
import os,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_gate62 as asset,aset_startup62 as cash,aset_startup63 as system,aset_startup64 as dependency,aset_startup65 as purchasing,aset_startup66 as tax_purchasing,pengadaan_startup67 as goods_purchasing,receiving_startup68 as receiving,purchasing_startup69 as settlements,lot_startup72 as lot,payment_correction_startup73 as correction,financial_startup74 as financial
from app import rekonsiliasi_bank_gate as bank
class ReaderBoundary(unittest.TestCase):
 def setUp(self):
  for module in(dependency,purchasing,tax_purchasing,goods_purchasing,receiving,settlements,lot,correction,financial):
   absent=patch.object(module,'installed',return_value=False);absent.start();self.addCleanup(absent.stop)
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
  async def execute(query,params=None):
   present={financial.FOOTPRINT:False,correction.FOOTPRINT:False,lot.FOOTPRINT:False,settlements.FOOTPRINT:False,receiving.FOOTPRINT:False,goods_purchasing.FOOTPRINT:False,tax_purchasing.FOOTPRINT:False,purchasing.FOOTPRINT:False,dependency.FOOTPRINT:False,system.FOOTPRINT:True}
   if query not in present:raise AssertionError('Unexpected successor query: '+query)
   return SimpleNamespace(fetchone=AsyncMock(return_value=(present[query],)))
  c=SimpleNamespace(execute=AsyncMock(side_effect=execute))
  with patch.object(system,'async_ready',new=AsyncMock(return_value=False))as new,patch.object(cash,'async_ready',new=AsyncMock())as old:
   self.assertFalse(await asset.async_ready(c));new.assert_awaited_once_with(c);old.assert_not_awaited()

class HealthBoundary(unittest.TestCase):
 def test_absence_does_not_imply_ready_or_automatic(self):
  with patch.object(asset,'installed',return_value=False),patch.object(asset,'contract')as chosen:
   self.assertEqual(asset.health_readiness(object()),(False,False,False));chosen.assert_not_called()
 def test_exact_successor_is_read_once_and_drift_never_falls_back(self):
  for selected in (cash,system,dependency,purchasing,tax_purchasing,goods_purchasing,receiving,settlements):
   for valid in (True,False):
    with self.subTest(selected=selected.VERSION,valid=valid),patch.object(asset,'installed',return_value=True),patch.object(asset,'contract',return_value=selected),patch.object(selected,'ready',return_value=valid)as read:
     c=object();self.assertEqual(asset.health_readiness(c),(True,valid,valid and selected in(system,dependency,purchasing,tax_purchasing,goods_purchasing,receiving,settlements)));read.assert_called_once_with(c)
 def test_readiness_is_rechecked_on_the_next_request(self):
  with patch.object(asset,'installed',return_value=True),patch.object(asset,'contract',return_value=system),patch.object(system,'ready',side_effect=(True,False))as read:
   c=object();self.assertEqual(asset.health_readiness(c),(True,True,True));self.assertEqual(asset.health_readiness(c),(True,False,False));self.assertEqual(read.call_count,2)
 def test_actual_health_guards_preserve_feature_and_worker_requirements(self):
  import ast
  tree=ast.parse((Path(__file__).resolve().parents[1]/'app/main.py').read_text())
  health=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='health')
  body=next(n for n in health.body if isinstance(n,ast.Try)).body
  withnode=next(n for n in body if isinstance(n,ast.With))
  statements=withnode.body
  start=next(i for i,n in enumerate(statements)if isinstance(n,ast.ImportFrom)and any(a.name=='rekonsiliasi_bank_gate'for a in n.names))
  end=next(i for i,n in enumerate(statements[start:],start)if isinstance(n,ast.If)and isinstance(n.test,ast.BoolOp)and 'CANDIDATE' in ast.unparse(n))
  checks=[n for n in statements[start:end]if not isinstance(n,ast.ImportFrom)]
  fn=ast.FunctionDef(name='checks',args=ast.arguments(posonlyargs=[],args=[ast.arg(arg='connection')],kwonlyargs=[],kw_defaults=[],defaults=[]),body=checks,decorator_list=[])
  ns={'assets':asset,'bank_matching':bank,'os':os};exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'actual-health-guards','exec'),ns)
  cases=[
   ((False,False,False),{},False),
   ((False,False,False),{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'},True),
   ((True,False,False),{},True),
   ((True,True,False),{},False),
   ((True,True,False),{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'},True),
   ((True,True,True),{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1','LAJUR_ASET_TETAP_WRITE_ENABLED':'1','LAJUR_ASET_SUSUT_RUNNER_ENABLED':'1'},False),
   ((True,True,True),{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'0'},True),
   ((True,True,True),{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1','LAJUR_ASET_SUSUT_RUNNER_ENABLED':'1','LAJUR_ASET_TETAP_WRITE_ENABLED':'0'},True),
   ((False,False,False),{'LAJUR_ASET_SUSUT_RUNNER_ENABLED':'1'},True)]
  for state,flags,reject in cases:
   with self.subTest(state=state,flags=flags),patch.dict(os.environ,flags,clear=True),patch.object(asset,'health_readiness',return_value=state),patch.object(asset,'worker_ready',return_value=state[2]),patch.object(bank,'configured',return_value=True),patch.object(bank,'installed',return_value=True),patch.object(bank,'ready',return_value=True)as bankcheck:
    if reject:
     with self.assertRaises(ValueError):ns['checks'](object())
    else:ns['checks'](object())
    self.assertEqual(bankcheck.call_count,0 if state[0]else 1)

if __name__=='__main__':unittest.main()
