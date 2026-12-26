"""Exact125 destinations with explicit report/title deltas across sixteen gate combinations."""
import importlib.util,os,sys,unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_navigasi67 as current,report_catalog_web
spec=importlib.util.spec_from_file_location('app._purchase_nav125',Path(__file__).resolve().parents[1]/'qa/penjualan_ux/baseline/pembelian_navigasi67_125.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
class ReportSeparation(unittest.TestCase):
 def test_sixteen_gate_combinations_preserve_every_operational_destination(self):
  import re
  names=('LAJUR_ASET_TETAP_ENABLED','LAJUR_RECEIVING_ENABLED','LAJUR_PURCHASING69_ENABLED','LAJUR_SUPPLIER_MONEY71_ENABLED')
  for values in product(('0','1'),repeat=4):
   with self.subTest(gates=values),patch.dict(os.environ,{**dict(zip(names,values)),'LAJUR_POSTING_ENABLED':'1'}):
    expected=tuple(row for row in baseline.destinations()if row[0]not in('utang','pembayaran'))
    self.assertEqual(current.destinations(),expected)
    self.assertEqual(current.nav('utang'),'')
    for stage,_,_ in expected:
     html,n=re.subn(r'<li><a href="/pembelian/utang"[^>]*>Utang Pemasok</a></li>','',baseline.nav(stage))
     self.assertEqual(n,1)
     html=re.sub(r'<li><a href="/pembelian/penyelesaian/uangsupplier"[^>]*>.*?</li>','',html)
     html,titles=re.subn(r'<p class="page-sections-title">Halaman Pembelian</p>','',html)
     self.assertEqual(titles,1)
     self.assertIn('aria-label="Halaman Pembelian"',current.nav(stage))
     self.assertNotIn('<p class="page-sections-title">',current.nav(stage))
     self.assertEqual(current.nav(stage),html)
 def test_catalogue_keeps_supplier_debt_and_general_journal_urls(self):
  descriptors={row[0]:row[4]for row in report_catalog_web.DESCRIPTORS}
  self.assertEqual(descriptors['utang'],'/pembelian/utang')
  self.assertEqual(descriptors['jurnal-umum'],'/jurnal-umum')
  self.assertEqual(descriptors['retur-pembelian'],'/pembelian/penyelesaian/retur')
  self.assertEqual(descriptors['refund-pembelian'],'/pembelian/penyelesaian/refund')
  self.assertEqual(len(descriptors),14)
if __name__=='__main__':unittest.main()
