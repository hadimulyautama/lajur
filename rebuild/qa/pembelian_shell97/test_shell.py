"""Actual shell functions with synthetic identity/assets; no DB/auth acceptance."""
import importlib.util,os,sys,unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from test_navigation import ROOT,nav,pkg,gate,FLAGS,Markup

def load(name,path):
 spec=importlib.util.spec_from_file_location(pkg.__name__+'.'+name,path)
 mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;setattr(pkg,name,mod);spec.loader.exec_module(mod);return mod
header=load('header_navigasi',ROOT/'rebuild/app/header_navigasi.py')
web=ModuleType(pkg.__name__+'.web');web._session=lambda request:('actor-fixture','company-fixture-A')
web._page=lambda title,body,active,**kw:SimpleNamespace(headers={},body=body,title=title,active=active,options=kw)
sys.modules[web.__name__]=web;setattr(pkg,'web',web)
assets=ModuleType(pkg.__name__+'.frontend_assets');assets.receiving_markup=lambda:'<script data-entry="receiving"></script>';assets.purchasing_markup=lambda:'<script data-entry="purchasing"></script>';assets.loading_status=lambda:'<p role="status">Memuat</p>'
sys.modules[assets.__name__]=assets;setattr(pkg,'frontend_assets',assets);setattr(pkg,'pembelian_navigasi67',nav)
receiving=load('receiving_web',ROOT/'rebuild/app/receiving_web.py');purchasing=load('purchasing_web',ROOT/'rebuild/app/purchasing_web.py')
ID='11111111-1111-4111-8111-111111111111'
class Shell(unittest.TestCase):
 def setUp(self):self.env=patch.dict(os.environ,{**FLAGS,'LAJUR_PURCHASING70_ENABLED':'1'});self.env.start()
 def tearDown(self):self.env.stop()
 def test_heading_and_complete_navigation_precede_mount_and_assets_without_data_read(self):
  for module,mount in [(receiving,'lajur-receiving'),(purchasing,'lajur-purchasing')]:
   response=module.page(None);body=response.body
   self.assertLess(body.index('data-purchase-shell'),body.index('id="'+mount+'"'));self.assertLess(body.index('data-purchase-navigation'),body.index('role="status"'))
   self.assertEqual(body.count('<h1>Pembelian</h1>'),1);self.assertEqual(body.count('data-entry='),1);self.assertEqual(response.headers['Cache-Control'],'no-store');self.assertTrue(response.options['frontend_header'])
   self.assertIn('data-purchase-stage="retur"',body);self.assertIn('data-purchase-stage="utang"',body)
 def test_known_receiving_routes_keep_receiving_active_and_no_guessed_document_kind(self):
  for path in ['', 'orders','new/'+ID,ID,ID+'/edit']:
   self.assertEqual([a['data-purchase-stage']for a in Markup(receiving.page(None,path).body).anchors if a.get('aria-current')=='page'],['penerimaan'])
  for path in ['dokumen/'+ID,'dokumen/'+ID+'/ubah','dokumen/'+ID+'/hapus','dokumen/'+ID+'/duplikat']:
   self.assertFalse(any(a.get('aria-current')for a in Markup(purchasing.page(None,path).body).anchors if 'data-purchase-stage'in a))
 def test_invoice_return_refund_source_and_new_document_initial_stage(self):
  for kind,stage in [('invoice','tagihan'),('return','retur'),('refund','retur')]:
   for path in ['sumber/'+kind,'baru/'+kind+'/'+ID]:
    self.assertEqual([a['data-purchase-stage']for a in Markup(purchasing.page(None,path).body).anchors if a.get('aria-current')=='page'],[stage])
 def test_dp_only_does_not_enable_money_and_preserves_truthful_context(self):
  with patch.dict(os.environ,{'LAJUR_SUPPLIER_MONEY71_ENABLED':'0'}):
   body=purchasing.page(None,'dp/pesanan/'+ID).body
   self.assertNotIn('data-purchase-stage="pembayaran"',body);self.assertIn('data-purchase-stage="pemesanan" aria-current="page"',body)
   self.assertIn('data-purchase-context aria-live="polite">Uang muka pemasok</p>',body)
  with patch.dict(os.environ,{'LAJUR_SUPPLIER_MONEY71_ENABLED':'1'}):self.assertIn('data-purchase-stage="pembayaran" aria-current="page"',purchasing.page(None,'dp/pesanan/'+ID).body)
 def test_existing_route_session_company_feature_and_asset_failures_are_preserved(self):
  for module,flag in [(receiving,'LAJUR_RECEIVING_ENABLED'),(purchasing,'LAJUR_PURCHASING69_ENABLED')]:
   with patch.dict(os.environ,{flag:'0'}),self.assertRaises(HTTPException)as error:module.page(None)
   self.assertEqual(error.exception.status_code,404)
   with self.assertRaises(HTTPException)as error:module.page(None,'not-a-route')
   self.assertEqual(error.exception.status_code,404)
   with patch.object(web,'_session',return_value=('actor-fixture',None)),self.assertRaises(HTTPException)as error:module.page(None)
   self.assertEqual(error.exception.status_code,403)
  for feature,path in [('LAJUR_PURCHASING70_ENABLED','dp/pesanan/'+ID),('LAJUR_SUPPLIER_MONEY71_ENABLED','uangsupplier')]:
   with patch.dict(os.environ,{feature:'0'}),self.assertRaises(HTTPException)as error:purchasing.page(None,path)
   self.assertEqual(error.exception.status_code,404)
  with patch.object(assets,'purchasing_markup',return_value=''),self.assertRaises(HTTPException)as error:purchasing.page(None)
  self.assertEqual(error.exception.status_code,503)
if __name__=='__main__':unittest.main()
