"""Real HTTP shell routes/feature gates; no business writer or database."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import purchasing_web as shell

class PurchasingShell(unittest.TestCase):
 def setUp(self):
  self.patches=[]
  def start(p):self.patches.append(p);return p.start()
  start(patch.dict(os.environ,LAJUR_PURCHASING69_ENABLED='1'))
  self.auth=start(patch.object(shell.web,'_session',return_value=(uuid4(),uuid4(),'synthetic-csrf')))
  self.assets=start(patch.object(shell.frontend_assets,'purchasing_markup',return_value='<script type="module" src="/static/lajur/assets/purchasing.js"></script>'))
  self.page=start(patch.object(shell.web,'_page',side_effect=lambda title,body,active,**kw:HTMLResponse(body)))
  self.addCleanup(lambda:[p.stop()for p in reversed(self.patches)])
  app=FastAPI();app.include_router(shell.router);self.client=TestClient(app)
 def test_shell_loads_before_data_and_has_truthful_no_js_fallback(self):
  r=self.client.get(shell.BASE+'/tagihan');self.assertEqual(r.status_code,200);self.assertIn('id="lajur-purchasing"',r.text);self.assertIn('role="status"',r.text);self.assertIn('/pembelian/tagihan?native=1',r.text);self.assertIn('hanya memuat tagihan langsung',r.text);self.assertEqual(r.headers['cache-control'],'no-store');self.assertTrue(self.page.call_args.kwargs['frontend_header'])
 def test_lists_sources_create_detail_and_actions_open_directly(self):
  doc=str(uuid4())
  for path in ('tagihan','retur','refund','sumber/invoice','sumber/return','sumber/refund','baru/invoice/'+doc,'dokumen/'+doc,'dokumen/'+doc+'/ubah','dokumen/'+doc+'/hapus','dokumen/'+doc+'/duplikat'):
   with self.subTest(path=path):self.assertEqual(self.client.get(shell.BASE+'/'+path).status_code,200)
 def test_supplier_money_routes_are_closed_and_feature_gated(self):
  doc=str(uuid4());paths=('uangsupplier','uangsupplier/baru/advance_refund','uangsupplier/baru/batch_payment','uangsupplier/dokumen/'+doc,'uangsupplier/dokumen/'+doc+'/ubah','uangsupplier/dokumen/'+doc+'/hapus')
  with patch.dict(os.environ,LAJUR_SUPPLIER_MONEY71_ENABLED='0'):
   for path in paths:self.assertEqual(self.client.get(shell.BASE+'/'+path).status_code,404)
  self.auth.assert_not_called()
  with patch.dict(os.environ,LAJUR_SUPPLIER_MONEY71_ENABLED='1'):
   for path in paths:self.assertEqual(self.client.get(shell.BASE+'/'+path).status_code,200)
   for path in ('uangsupplier/baru/arbitrary','uangsupplier/dokumen/'+doc+'/duplikat','uangsupplier/dokumen/not-an-id'):
    self.assertEqual(self.client.get(shell.BASE+'/'+path).status_code,404)
 def test_asset_payment_keeps_asset_tabs_from_the_first_paint(self):
  doc=str(uuid4());pay=shell.BASE+'/uangsupplier/dokumen/'+doc;origin='/pembelian-aset/dokumen/'+doc
  with patch.dict(os.environ,LAJUR_SUPPLIER_MONEY71_ENABLED='1'),patch.object(shell.pembelian_navigasi67,'shell',return_value='')as nav:
   for source,gate,expected in((origin+'?per_page=50#riwayat-pembayaran',True,True),(origin,False,False),('/pembelian/tagihan/'+doc,True,False),('https://contoh.invalid'+origin,True,False),('',True,False)):
    with self.subTest(source=source,gate=gate),patch.object(shell.aset_gate62,'enabled',return_value=gate):
     self.assertEqual(self.client.get(pay,params={'from':source}).status_code,200);self.assertEqual(nav.call_args.kwargs,dict(asset=expected));self.assertEqual(nav.call_args.args[0],'tagihan')
 def test_disabled_or_unknown_path_is_not_an_entrypoint(self):
  with patch.dict(os.environ,LAJUR_PURCHASING69_ENABLED='0'):
   self.assertEqual(self.client.get(shell.BASE+'/tagihan').status_code,404)
  self.auth.assert_not_called()
  self.assertEqual(self.client.get(shell.BASE+'/arbitrary-write').status_code,404);self.auth.assert_not_called()
 def test_expired_session_or_no_company_never_publishes_shell(self):
  self.auth.side_effect=HTTPException(401,'Session ended')
  self.assertEqual(self.client.get(shell.BASE).status_code,401)
  self.auth.side_effect=None;self.auth.return_value=(uuid4(),None,'synthetic-csrf')
  self.assertEqual(self.client.get(shell.BASE).status_code,403);self.page.assert_not_called()
 def test_missing_build_is_clear_failure_and_no_write(self):
  self.assets.return_value='';r=self.client.get(shell.BASE);self.assertEqual(r.status_code,503);self.assertIn('Tidak ada perubahan disimpan',r.text);self.page.assert_not_called()

if __name__=='__main__':unittest.main()
