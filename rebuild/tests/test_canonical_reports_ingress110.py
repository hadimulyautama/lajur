"""Actual ASGI route composition; identity resolution/private hop mocked.
Not a native database, RBAC or RustHTTP proof. No socket or real session.
"""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from starlette.responses import HTMLResponse
import test_supplier_money_ingress as fixture
from app.main import app
from app import receiving_api as api,canonical_reports_web as routes,period_control_startup as gate,frontend_assets,web,report_catalog_web as catalog
class ReportsIngress(unittest.TestCase):
 def setUp(self):
  h=fixture.SupplierMoneyIngress();h.setUp();self.addCleanup(h.doCleanups);self.addCleanup(h.client.close);self.h=h
  flags=patch.dict(os.environ,LAJUR_REPORTS76_ENABLED='1');flags.start();self.addCleanup(flags.stop)
  self.client=TestClient(app,base_url='https://receiving-fixture.up.railway.app');self.addCleanup(self.client.close)
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',h.csrf)
 def test_real_shells_and_catalogue_use_only_verified_context_and_built_entry(self):
  with patch.object(frontend_assets,'canonical_reports_markup',return_value='<script type="module" src="/static/lajur/assets/fixture.js"></script>'),patch.object(web,'_page',side_effect=lambda title,body,*args,**kw:HTMLResponse(body)):
   for path,kind in [('/laporan/neraca','balance'),('/laporan/arus-kas','cash')]:
    r=self.client.get(path);self.assertEqual(r.status_code,200);self.assertIn('data-kind="'+kind+'"',r.text);self.assertIn('data-company-id="'+str(self.h.company)+'"',r.text);self.assertEqual(r.headers['cache-control'],'no-store')
  from starlette.requests import Request
  req=Request({'type':'http','app':app,'headers':[]})
  ids=[v['id']for v in catalog.reports(req)];self.assertIn('neraca',ids);self.assertIn('arus-kas',ids)
  self.h.transport.assert_not_called()
 def test_reports_have_no_write_capability_and_no_command_route(self):
  self.assertFalse(api.writable(api.CANONICAL_REPORTS));r=self.client.get(routes.PREFIX+'/bootstrap');self.assertEqual(r.status_code,200);self.assertFalse(r.json()['capabilities']['write'])
  self.assertIn(self.client.post(routes.PREFIX+'/commands',json=self.h.command()).status_code,(404,405));self.h.transport.assert_not_called()
 def test_scope_encoded_filters_and_response_context_keep_existing_rules(self):
  path=routes.PREFIX+'/snapshot?kind=cash&from=2025-12-01&to=2025-12-31&q=%2B&page=2&per_page=20'
  r=self.client.get(path,headers=self.h.headers());self.assertEqual(r.status_code,200);self.assertEqual(self.h.transport.call_args.args[1],path)
  self.h.transport.reset_mock();r=self.client.get(path,headers=self.h.headers()|{'X-Lajur-Company':str(uuid4())});self.assertEqual(r.status_code,409);self.h.transport.assert_not_called()
 def test_disabled_or_unallocated_contract_never_dispatches(self):
  with patch.dict(os.environ,LAJUR_REPORTS76_ENABLED='0'):
   self.assertEqual(self.client.get('/laporan/neraca').status_code,404);self.assertEqual(self.client.get(routes.PREFIX+'/snapshot',headers=self.h.headers()).status_code,503)
  with patch.object(gate,'MODULE',None):self.assertEqual(self.client.get(routes.PREFIX+'/bootstrap').status_code,503)
  self.h.transport.assert_not_called()
if __name__=='__main__':unittest.main()
