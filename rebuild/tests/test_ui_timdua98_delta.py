"""Owned presentation/GET delta. Synthetic records only; no DB/writer startup."""
import os,sys,unittest
from pathlib import Path
from decimal import Decimal
from contextlib import nullcontext
from unittest.mock import patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import produk_web as products,manufaktur_web as manufacturing,penjualan_navigasi as sales,sales_returns_web as returns,web
from app import penawaran,pemesanan,pengiriman,faktur_jasa_web

ACTOR=UUID('10000000-0000-4000-8000-000000000001')
COMPANY=UUID('10000000-0000-4000-8000-000000000002')
PRODUCT=UUID('10000000-0000-4000-8000-000000000003')

class OwnedPresentationDelta(unittest.TestCase):
 def test_price_groups_rupiah_without_float_or_value_loss(self):
  for value,expected in [('6500','Rp6.500,00'),('0','Rp0,00'),('6500.50','Rp6.500,50'),('12345678901234567890.123456','Rp12.345.678.901.234.567.890,123456'),('123456789012345678901234567890.123456','Rp123.456.789.012.345.678.901.234.567.890,123456'),('-12.25','−Rp12,25')]:
   with self.subTest(value=value):self.assertEqual(products.price_label(Decimal(value)),expected)
  self.assertEqual(products.number(Decimal('6500.50')),'6500,50') # form serialization unchanged
 def test_desktop_and_phone_price_keep_zero_unknown_and_disabled_distinct(self):
  records=[(PRODUCT,'SKU-1','Produk sintetis','barang','kg',True,Decimal('6500.50'),True,Decimal('0'),True)]
  html=products.listing('','','aktif',1,records)
  self.assertGreaterEqual(html.count('Rp6.500,50'),2)
  self.assertGreaterEqual(html.count('Rp0,00'),2)
  self.assertIn('data-transaction-row',html)
  unknown=products.listing('','','aktif',1,[(PRODUCT,'SKU','Uji','barang','kg',True,None,False,None,True)])
  self.assertIn('Belum diisi',unknown);self.assertIn('Harga jual: belum diisi',unknown)
  self.assertNotIn('Rp0,00',unknown);self.assertNotIn('Harga beli:',unknown)
 def test_filtered_empty_manufacturing_does_not_suggest_a_duplicate_master(self):
  html=manufacturing.listing('TIDAK-ADA','aktif',1,[])
  self.assertIn('Ubah pencarian atau status',html)
  self.assertNotIn('Tambahkan produk beserta formulanya',html)
 def test_first_use_and_later_page_have_different_actions(self):
  first=manufacturing.listing('','aktif',1,[])
  later=manufacturing.listing('','aktif',2,[])
  self.assertIn('Tambahkan produk beserta formulanya',first)
  self.assertIn('Kembali ke halaman sebelumnya',later)
  self.assertNotIn('Tambahkan produk beserta formulanya',later)
 def test_archived_filter_does_not_suggest_creation(self):
  html=manufacturing.listing('','arsip',1,[])
  self.assertIn('cocok dengan filter',html);self.assertNotIn('Tambahkan produk beserta formulanya',html)
 def test_enabled_sales_stages_do_not_depend_on_quotation_or_return_flag(self):
  with patch.object(penawaran,'enabled',return_value=False),patch.object(pemesanan,'enabled',return_value=True),patch.object(pengiriman,'enabled',return_value=True),patch.object(faktur_jasa_web,'enabled',return_value=True),patch.dict(os.environ,{'LAJUR_SALES_RETURN74_ENABLED':'0'}):
   html=sales.header('pemesanan')
  self.assertIn('aria-current="page">Pemesanan',html)
  self.assertIn('href="/penjualan/pengiriman"',html)
  self.assertIn('href="/penjualan"',html)
  self.assertNotIn('href="/penjualan/penawaran"',html);self.assertNotIn('href="/penjualan/retur"',html)
 def test_disabled_sales_stages_are_not_added_for_consistency(self):
  with patch.object(penawaran,'enabled',return_value=False),patch.object(pemesanan,'enabled',return_value=False),patch.object(pengiriman,'enabled',return_value=False),patch.object(faktur_jasa_web,'enabled',return_value=False),patch.dict(os.environ,{'LAJUR_SALES_RETURN74_ENABLED':'0'}):
   html=sales.header('pemesanan')
  self.assertNotIn('aria-label="Penjualan"',html)

class OwnedGetEntryDelta(unittest.TestCase):
 def setUp(self):
  self.active=(ACTOR,COMPANY,'synthetic-hash');self.calls=[];self.rows=[]
  owner=self
  class ReadOnly:
   def execute(self,sql,params=()):
    owner.calls.append((sql,params))
    if not sql.lstrip().upper().startswith('SELECT'):raise AssertionError('No writes in UI fixture')
    return self
   def fetchall(self):return owner.rows
   def fetchone(self):return (False,)
  self.db=ReadOnly()
  self.patches=[
   patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'1','LAJUR_MANUFAKTUR_ENABLED':'1','LAJUR_SALES_RETURN74_ENABLED':'1'}),
   patch.object(web,'_session',return_value=self.active),
   patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext(self.db)),
   patch.object(web,'_page',side_effect=lambda title,body,*a,**kw:HTMLResponse('<main>'+body+'</main>')),
   patch.object(faktur_jasa_web,'enabled',return_value=True),
   patch.object(returns.frontend_assets,'sales_returns_markup',return_value='<script type="module" src="/static/synthetic-return.js"></script>')]
  for p in self.patches:p.start()
  self.addCleanup(lambda:[p.stop()for p in reversed(self.patches)])
  app=FastAPI();app.include_router(products.router);app.include_router(manufacturing.router);app.include_router(returns.router)
  self.client=TestClient(app)
 def test_product_get_renders_exact_prices_and_retains_query_contract(self):
  self.rows=[(PRODUCT,'SKU-1','Produk sintetis','barang','kg',True,Decimal('6500.50'),True,Decimal('0'),True)]
  r=self.client.get('/produk?q=produk&jenis=barang&status=aktif')
  self.assertEqual(r.status_code,200);self.assertIn('Rp6.500,50',r.text);self.assertIn('Rp0,00',r.text)
  self.assertEqual(len(self.calls),1)
  self.assertEqual(self.calls[0][1][:6],('aktif',True,'barang','barang','produk','produk'))
  self.assertEqual(r.headers['cache-control'],'no-store')
 def test_manufacturing_get_filtered_empty_uses_relevant_next_step(self):
  r=self.client.get('/manufaktur?q=TIDAK-ADA')
  self.assertEqual(r.status_code,200);self.assertIn('Ubah pencarian atau status',r.text)
  self.assertNotIn('Belum ada produk manufaktur. Tambahkan',r.text)
  self.assertTrue(self.calls)
 def test_manufacturing_product_handoff_retains_readable_identity(self):
  with patch.object(products,'stored_product',return_value=(2,dict(nama='Produk <sintetis>',sku='SKU-UI',dasar='kg'))),patch.object(products,'manufaktur_available',return_value=True),patch.object(self.db,'fetchone',return_value=(True,)):
   r=self.client.get('/produk/'+str(PRODUCT))
  self.assertEqual(r.status_code,200);self.assertIn('Produk &lt;sintetis&gt;',r.text);self.assertIn('SKU-UI',r.text)
  self.assertIn('<dt>Satuan dasar</dt><dd>kg</dd>',r.text)
  self.assertIn('href="/manufaktur/'+str(PRODUCT)+'"',r.text)
  loaded=r.text.split('<style>#loading-state,#page-scaffold{display:none}</style>',1)[-1]
  self.assertNotIn('action="/produk/',loaded)

 def test_return_shell_title_precedes_navigation_and_is_outside_react_mount(self):
  r=self.client.get('/penjualan/retur')
  self.assertEqual(r.status_code,200);self.assertEqual(r.text.count('<h1>Retur Penjualan</h1>'),1)
  self.assertLess(r.text.index('data-sales-return-heading'),r.text.index('aria-label="Penjualan"'))
  mount=r.text.split('id="lajur-sales-returns"',1)[1].split('<noscript>',1)[0]
  self.assertIn('data-heading-in-shell="1"',mount);self.assertNotIn('<h1>',mount)
  self.assertIn(str(COMPANY),mount);self.assertFalse(self.calls)
 def test_all_return_deep_shell_paths_keep_one_stable_title(self):
  for rest in ['sumber','baru/'+str(PRODUCT),'dokumen/'+str(PRODUCT),'dokumen/'+str(PRODUCT)+'/ubah','dokumen/'+str(PRODUCT)+'/hapus','dokumen/'+str(PRODUCT)+'/duplikat']:
   with self.subTest(rest=rest):
    r=self.client.get('/penjualan/retur/'+rest)
    self.assertEqual(r.status_code,200);self.assertEqual(r.text.count('<h1>Retur Penjualan</h1>'),1);self.assertIn('data-heading-in-shell="1"',r.text)
  self.assertFalse(self.calls)
if __name__=='__main__':unittest.main()
