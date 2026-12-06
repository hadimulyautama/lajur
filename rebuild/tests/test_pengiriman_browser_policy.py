"""Shipping may widen only its owned fixture, with report reads still GET-only."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from qa.penawaran.browser_pg import allowed_fixture_path

class ShippingPolicy(unittest.TestCase):
    def env(self):return dict(GITHUB_ACTIONS='true',LAJUR_PENGIRIMAN_QA_FIXTURE='PENGIRIMAN46_CORE_ONLY')
    def test_only_explicit_synthetic_mode(self):
        for missing in self.env():
            values=self.env();values.pop(missing)
            with self.subTest(missing=missing),patch.dict(os.environ,values,clear=True):
                self.assertFalse(allowed_fixture_path('/penjualan/pengiriman','pemesanan'))
        with patch.dict(os.environ,{**self.env(),'RAILWAY_PROJECT_ID':'not-allowed'},clear=True):
            self.assertFalse(allowed_fixture_path('/penjualan/pengiriman','pemesanan'))
    def test_app_pause_does_not_change_fixture_transport_scope(self):
        with patch.dict(os.environ,{**self.env(),'LAJUR_PENGIRIMAN_ENABLED':'0'},clear=True):
            self.assertTrue(allowed_fixture_path('/penjualan/pengiriman/abc/simpan','pemesanan','POST'))
            self.assertFalse(allowed_fixture_path('/pembelian/tagihan/buat','pemesanan','POST'))
    def test_report_get_only_no_other_stock_writes(self):
        with patch.dict(os.environ,self.env(),clear=True):
            self.assertTrue(allowed_fixture_path('/penjualan/pengiriman/abc/simpan','pemesanan','POST'))
            for path in ('/penjualan/piutang','/persediaan/kartu-stok'):
                self.assertTrue(allowed_fixture_path(path,'pemesanan','GET'))
                self.assertFalse(allowed_fixture_path(path,'pemesanan','POST'))
            for path in ('/persediaan/saldo-awal/buat','/penjualan/barang/baru','/penjualan/abc/terima','/penjualan/pengiriman-other'):
                self.assertFalse(allowed_fixture_path(path,'pemesanan','POST'))
            self.assertFalse(allowed_fixture_path('/penjualan/pengiriman','penawaran','GET'))
if __name__=='__main__':unittest.main()
