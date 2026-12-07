import sys,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_gate as new,biaya_lunas57_gate as settled,penjualan47_gate as sales
class Successor(unittest.TestCase):
 def test_sales58_precedes57_and_never_falls_back(self):
  c=Mock()
  with patch.object(sales,'pinned',return_value=True),patch.object(new,'installed',return_value=True),patch.object(new,'ready',return_value=False),patch.object(settled,'ready')as legacy:
   self.assertFalse(sales.ready(c));legacy.assert_not_called()
 def test_paid_correction_uses58_when_installed(self):
  with patch.object(new,'installed',return_value=True),patch.object(new,'ready',return_value=True),patch.object(settled.frozen,'ready')as old:
   self.assertTrue(settled.ready(Mock()));old.assert_not_called()
 def test_uninstalled58_preserves57_fallback(self):
  with patch.object(new,'installed',return_value=False),patch.object(settled.frozen,'ready',return_value=True)as old:
   c=Mock();self.assertTrue(settled.ready(c));old.assert_called_once_with(c)
if __name__=='__main__':unittest.main()
