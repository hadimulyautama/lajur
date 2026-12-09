"""No DB. The absence/partial/uncalibrated rollout boundary fails closed."""
import sys,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import receiving_startup68 as spec,utang_pemasok
class ReceivingStartup68(unittest.TestCase):
 def test_uncalibrated_contract_never_queries_readiness_or_executes_registry(self):
  c=MagicMock()
  with patch.object(spec,'MIGRATION_SHA',None):
   self.assertFalse(spec.pinned());self.assertFalse(spec.ready(c));c.execute.assert_not_called()
 def test_only_absent_receiving_uses_the_old_supplier_control_query(self):
  c=MagicMock();c.execute.return_value.fetchone.return_value=(False,)
  with patch("app.rekonsiliasi_bank_gate.ready",return_value=True):query=utang_pemasok.control_accounts(c)
  self.assertIn("SELECT kode FROM kelompok",query);self.assertNotIn("akun_kontrol_pemasok68",query)
 def test_partial_or_uncalibrated_receiving_never_falls_back(self):
  for present in [(True,),None]:
   with self.subTest(present=present):
    c=MagicMock();c.execute.return_value.fetchone.return_value=present
    with self.assertRaises(ValueError):utang_pemasok.control_accounts(c)
 def test_calibrated_receiving_uses_ap_discriminator_and_excludes_tax(self):
  c=MagicMock();c.execute.return_value.fetchone.return_value=(True,)
  with patch.object(spec,"ready",return_value=True):
   query=utang_pemasok.control_accounts(c)
  self.assertIn("peran='utang_pemasok'",query);self.assertNotIn("SELECT kode FROM kelompok",query)

 def test_native_contract_pins_and_public_presence_scope_are_separate(self):
  self.assertTrue(spec.pinned())
  self.assertNotIn('migrasi_modul',spec.FOOTPRINT)
  self.assertIn('migrasi_modul',spec.STARTUP_FOOTPRINT)
  self.assertNotIn("'_generasi_biaya29'",spec.FOOTPRINT)
  self.assertNotIn("'_sumber_nomor_jurnal37'",spec.FOOTPRINT)
  self.assertTrue({'rekening','kontak','biaya_terutang','item_dokumen_biaya','versi_pajak'}<=set(spec.TABLES))

 def test_absent_receiving_with_invalid_legacy_contract_never_falls_back(self):
  c=MagicMock();c.execute.return_value.fetchone.return_value=(False,)
  with patch("app.rekonsiliasi_bank_gate.ready",return_value=False):
   with self.assertRaises(ValueError):utang_pemasok.control_accounts(c)

 def test_partial68_shared_reader_worker_and_health_never_fall_back_even_flag0(self):
  import os
  from app import aset_gate62 as gate
  with patch.dict(os.environ,{},clear=True),patch.object(gate.settlements,'installed',return_value=False),patch.object(gate,'installed',return_value=True),patch.object(spec,'installed',return_value=True),patch.object(spec,'ready',return_value=False),patch.object(gate.goods_purchasing,'ready')as old:
   c=object()
   self.assertFalse(gate.ready(c));self.assertFalse(gate.worker_ready(c));self.assertFalse(gate.automatic_ready(c))
   self.assertEqual(gate.health_readiness(c),(True,False,False));old.assert_not_called()
