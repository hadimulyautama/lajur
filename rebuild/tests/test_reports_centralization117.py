"""Report entry points stay centralized; operational/history access stays intact."""
from contextlib import nullcontext
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID
import os,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from fastapi.responses import HTMLResponse
from app import main,web,report_catalog_web as catalog,penjualan_navigasi as sales,persediaan_web as inventory
SESSION=(UUID(int=1),UUID(int=2),'synthetic')
ORIGIN='https://lajur-fixture.up.railway.app'
ENV={'LAJUR_PUBLIC_HOST':'lajur-fixture.up.railway.app','LAJUR_CSRF_SECRET':'synthetic-report117-'+'x'*40}

class Links(HTMLParser):
 def __init__(self,body):super().__init__();self.links=[];self.feed(body)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a':self.links.append(a.get('href',''))

class Reports(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  # main is imported before the per-test feature environment. Mount the same
  # conditional routers startup uses; host middleware and route gates stay real.
  from app import faktur_jasa_web,dokumen_biaya_draf_web
  for router,target in ((faktur_jasa_web.router,'/penjualan/piutang'),(dokumen_biaya_draf_web.router,'/biaya/dokumen/laporan')):
   if not any(getattr(r,'path','')==target for r in main.app.routes):main.app.include_router(router)

 def test_invoice_types_and_operational_stages_remain_without_report_shortcut(self):
  flags={'LAJUR_POSTING_ENABLED':'1','LAJUR_KONTAK_ENABLED':'1','LAJUR_PRODUK_ENABLED':'1','LAJUR_PENAWARAN_ENABLED':'1','LAJUR_PEMESANAN_ENABLED':'1','LAJUR_PENGIRIMAN_ENABLED':'1','LAJUR_FAKTUR_JASA_ENABLED':'1'}
  with patch.dict(os.environ,flags):
   for current in ('jasa','barang','penawaran','pemesanan','pengiriman'):
    links=Links(sales.header(current)).links
    self.assertNotIn('/penjualan/piutang',links)
    if current=='jasa':self.assertIn('/penjualan/barang',links)
    if current=='barang':self.assertIn('/penjualan',links)
   self.assertFalse(Links(sales.header('piutang')).links)
 def test_stock_general_report_is_not_an_operational_tab(self):
  for current in ('stok','gudang','barang','saldo-awal','transfer'):
   self.assertNotIn('/persediaan/kartu-stok',Links(inventory.header(current)).links)
  self.assertFalse(Links(inventory.header('kartu-stok')).links)
 def test_catalogue_http_preserves_existing_targets_and_filters(self):
  flags={name:'1'for name in ('LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PRODUK_ENABLED','LAJUR_PAJAK_ENABLED','LAJUR_JURNAL_MANUAL_ENABLED','LAJUR_FAKTUR_JASA_ENABLED','LAJUR_PERSEDIAAN_ENABLED','LAJUR_DOKUMEN_BIAYA_ENABLED','LAJUR_BIAYA_TERUTANG_ENABLED','LAJUR_REPORTS76_ENABLED')}
  flags.update(ENV)
  # Authentication and company-header fixture only; report/financial SQL is not run.
  with patch.dict(os.environ,flags),patch.object(web,'_session',return_value=SESSION),patch.object(web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
   client=TestClient(main.app,base_url=ORIGIN)
   response=client.get('/laporan?q=Piutang&kategori=Penjualan')
   self.assertEqual(response.status_code,200)
   self.assertIn('/penjualan/piutang',Links(response.text).links)
   response=client.get('/laporan')
   self.assertEqual(response.status_code,200)
   links=Links(response.text).links
   for path in ('/laporan/neraca','/laporan/arus-kas','/buku-besar','/biaya/dokumen/laporan','/biaya-terutang/laporan','/persediaan/kartu-stok'):
    self.assertIn(path,links)
   self.assertEqual(client.get('/laporan?company='+str(UUID(int=3))).status_code,409)
   with patch.object(web,'_session',side_effect=[SESSION,(SESSION[0],UUID(int=3),'synthetic')]):
    self.assertEqual(client.get('/laporan').status_code,409)
 def test_catalogue_disabled_gate_remains_closed_before_authentication(self):
  with patch.dict(os.environ,ENV),patch.object(web,'_posting_enabled',return_value=False),patch.object(web,'_session',side_effect=AssertionError('No auth/data read')):
   self.assertEqual(TestClient(main.app,base_url=ORIGIN).get('/laporan').status_code,404)

if __name__=='__main__':unittest.main()
