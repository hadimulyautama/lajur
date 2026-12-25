"""Cash and bank tabs: data-free shell, one signed read each, no writer."""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.requests import Request
from app import cash_bank_web as module,frontend_assets,header_navigasi,kas_bank_web,receiving_api

ON={'LAJUR_POSTING_ENABLED':'1','LAJUR_SUPPLIER_MONEY71_ENABLED':'1'}
class CashBank(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(module.router);self.client=TestClient(app)
        self.active=(uuid4(),uuid4(),'0'*64)
    def request(self,path,query=b''):return Request({'type':'http','method':'GET','path':path,'headers':[],'query_string':query})
    def test_reads_are_gated_company_bound_and_read_only(self):
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'0'}):
            for path in('/bootstrap','/accounts','/movements'):self.assertEqual(self.client.get(module.API+path).status_code,503)
        identity=receiving_api.ServerIdentity(str(self.active[0]),str(self.active[1]),'lajur_pilot_a',10,1)
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'resolve',return_value=receiving_api.Resolved(identity,'Fixture','2026-12-25')),patch.object(receiving_api,'producer')as producer,patch.object(receiving_api,'transport',return_value=receiving_api.JSONResponse({}))as hop:
            self.assertFalse(receiving_api.writable(module.PROFILE));producer.return_value.sign.return_value='signed'
            for path in('/accounts','/movements'):
                self.assertEqual(self.client.get(module.API+path,headers={'X-Lajur-Company':str(uuid4())}).status_code,409);hop.assert_not_called()
                self.assertEqual(self.client.get(module.API+path+'?q=a',headers={'X-Lajur-Company':str(self.active[1])}).status_code,200)
                self.assertEqual(hop.call_args.args[:3],('GET',module.API+path+'?q=a',b''));hop.reset_mock()
    def test_tabs_are_shells_that_read_no_list(self):
        with patch.dict(os.environ,ON),patch.object(kas_bank_web,'_session',return_value=self.active),patch.object(frontend_assets,'cash_bank_markup',return_value='<script src="/static/x.js"></script>'),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)),patch.object(module.web,'_stream_page',return_value='native'):
            for _,path,_ in module.PAGES.values():
                html=kas_bank_web.kas_bank_page(self.request(path)).body.decode()
                self.assertIn('href="'+path+'" aria-current="page"',html);self.assertEqual(html.count('aria-current="page"'),1)
                self.assertEqual(header_navigasi.route(path)[0],path)
            self.assertEqual(kas_bank_web.kas_bank_page(self.request('/kas-bank',b'native=1')),'native')
            with patch.dict(os.environ,{'LAJUR_SUPPLIER_MONEY71_ENABLED':'0'}):
                self.assertNotIn('pembayaran-pemasok',kas_bank_web.kas_bank_page(self.request('/kas-bank')).body.decode())
                with self.assertRaises(HTTPException):kas_bank_web.kas_bank_page(self.request('/kas-bank/pembayaran-pemasok'))
            database.assert_not_called()
    def test_contract_matches_the_served_paths(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/cash-bank-v1.json').read_text())
        self.assertEqual(set(contract['paths']),{route.path for route in module.router.routes})

if __name__=='__main__':unittest.main()
