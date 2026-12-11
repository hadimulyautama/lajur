"""New shell/navigation HTTP delta only; no DB or financial posting."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import sales_returns_web as shell,penjualan_navigasi as nav
class SalesReturnsShell(unittest.TestCase):
 def setUp(self):
  self.patches=[]
  def start(p):self.patches.append(p);return p.start()
  start(patch.dict(os.environ,LAJUR_SALES_RETURN74_ENABLED='1'))
  self.active=(uuid4(),uuid4(),'csrf');start(patch.object(shell.web,'_session',return_value=self.active))
  self.assets=start(patch.object(shell.frontend_assets,'sales_returns_markup',return_value='<script type="module" src="/static/lajur/assets/return.js"></script>'))
  start(patch.object(shell.web,'_page',side_effect=lambda title,body,active,**kw:HTMLResponse(body)))
  self.addCleanup(lambda:[p.stop()for p in reversed(self.patches)])
  app=FastAPI();app.include_router(shell.router);self.client=TestClient(app)
 def test_scaffold_no_script_message_and_company_are_ready_before_data(self):
  r=self.client.get(shell.BASE);self.assertEqual(r.status_code,200);self.assertIn('role="status"',r.text);self.assertIn('data-company-id="'+str(self.active[1])+'"',r.text);self.assertIn('memerlukan JavaScript',r.text);self.assertNotIn('<form',r.text);self.assertEqual(r.headers['cache-control'],'no-store')
 def test_direct_lists_detail_and_actions_and_closed_paths(self):
  doc=str(uuid4())
  for path in ('','sumber','baru/'+doc,'dokumen/'+doc,'dokumen/'+doc+'/ubah','dokumen/'+doc+'/hapus','dokumen/'+doc+'/duplikat'):
   self.assertEqual(self.client.get(shell.BASE+('/'+path if path else'')).status_code,200,path)
  for path in ('/dokumen/not-uuid','/dokumen/'+doc+'/cancel','/unknown'):
   self.assertEqual(self.client.get(shell.BASE+path).status_code,404)
 def test_unavailable_assets_or_disabled_feature_do_not_render_half_an_app(self):
  self.assets.return_value='';self.assertEqual(self.client.get(shell.BASE).status_code,503)
  with patch.dict(os.environ,LAJUR_SALES_RETURN74_ENABLED='0'):self.assertEqual(self.client.get(shell.BASE).status_code,404)
 def test_return_navigation_does_not_require_quotations(self):
  from app import penawaran,faktur_jasa_web
  with patch.object(penawaran,'enabled',return_value=False),patch.object(faktur_jasa_web,'enabled',return_value=True):
   self.assertIn('aria-current="page">Retur',nav.header('retur'));self.assertIn('href="/penjualan/retur"',nav.header('barang'))
if __name__=='__main__':unittest.main()
