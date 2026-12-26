"""System catalogue follows verified70 via public footprint, never private markers."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_gate62 as gate,advances_startup70 as advances,supplier_money_startup71 as money
class SystemSuccessor(unittest.TestCase):
 def setUp(self):
  # These cases represent legacy69/70 and stub contract selection. Explicitly
  # absent74 is part of that fixture; assertions about69/70 seals stay intact.
  modern=patch.object(gate.financial,'present',return_value=False);modern.start();self.addCleanup(modern.stop)
  absent=patch.object(money,'present',return_value=False);self.money_absent=absent.start();self.addCleanup(absent.stop)
 def test_70_catalogue_is_used_instead_of_static_69_after_ready(self):
  c=object()
  with patch.object(gate,'contract',return_value=gate.settlements),patch.object(gate.settlements,'ready',return_value=True),patch.object(advances,'installed',return_value=True)as installed:
   self.assertEqual(gate.system_catalogue(c),advances.SYSTEM_AFTER);installed.assert_called_once_with(c)
   self.money_absent.assert_called_once_with(c)
 def test_69_still_returns_its_verified_catalogue(self):
  c=object()
  with patch.object(gate,'contract',return_value=gate.settlements),patch.object(gate.settlements,'ready',return_value=True),patch.object(advances,'installed',return_value=False):
   self.assertEqual(gate.system_catalogue(c),gate.settlements.SYSTEM_AFTER)
   self.money_absent.assert_called_once_with(c)
 def test_unready_or_partial_successor_never_returns_a_digest(self):
  c=object()
  with patch.object(gate,'contract',return_value=gate.settlements),patch.object(gate.settlements,'ready',return_value=False),patch.object(advances,'installed')as installed:
   with self.assertRaises(ValueError):gate.system_catalogue(c)
   installed.assert_not_called()
   self.money_absent.assert_not_called()
 def test_nonsettlement_legacy_contract_keeps_its_own_digest(self):
  c=object()
  with patch.object(gate,'contract',return_value=gate.tax_purchasing),patch.object(gate.tax_purchasing,'ready',return_value=True),patch.object(advances,'installed')as installed:
   self.assertEqual(gate.system_catalogue(c),gate.tax_purchasing.SYSTEM_AFTER);installed.assert_not_called()
   self.money_absent.assert_not_called()
if __name__=='__main__':unittest.main()
