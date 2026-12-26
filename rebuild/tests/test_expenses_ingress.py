"""Three expense lists: data-free shell, one signed read each, no writer."""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.requests import Request
from app import biaya_berulang58_web as recurring,biaya_dimuka_web as prepaid,dokumen_biaya_draf_web as documents
from app import expenses_web as module,frontend_assets,receiving_api

ON={k:'1'for k in('LAJUR_DOKUMEN_BIAYA_ENABLED','LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PAJAK_ENABLED','LAJUR_BIAYA_TERUTANG_ENABLED','LAJUR_BIAYA_BERULANG_ENABLED','LAJUR_BIAYA_DIMUKA_ENABLED')}
READS=('/documents','/schedules','/prepaid','/payees')

class Expenses(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(module.router);self.client=TestClient(app)
        self.active=(uuid4(),uuid4(),'0'*64)
    def request(self,path,query=b''):return Request({'type':'http','method':'GET','path':path,'headers':[],'query_string':query})
    def test_each_list_follows_its_own_switch(self):
        with patch.object(receiving_api.web,'_session')as session:
            with patch.dict(os.environ,{**ON,'LAJUR_DOKUMEN_BIAYA_ENABLED':'0'}):
                for path in(*READS,'/bootstrap'):self.assertEqual(self.client.get(module.API+path).status_code,503)
            for flag,path in(('LAJUR_BIAYA_BERULANG_ENABLED','/schedules'),('LAJUR_BIAYA_DIMUKA_ENABLED','/prepaid')):
                with patch.dict(os.environ,{**ON,flag:'0'}):self.assertEqual(self.client.get(module.API+path).status_code,503)
        session.assert_not_called()
    def test_profile_is_read_only(self):
        with patch.dict(os.environ,ON):self.assertFalse(receiving_api.writable(module.PROFILE))
        for path in READS:self.assertEqual(self.client.post(module.API+path,json={}).status_code,405)
    def test_company_is_checked_then_the_query_is_forwarded(self):
        identity=receiving_api.ServerIdentity(str(self.active[0]),str(self.active[1]),'lajur_pilot_a',10,1)
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'resolve',return_value=receiving_api.Resolved(identity,'Fixture','2026-12-25')),patch.object(receiving_api,'producer')as producer,patch.object(receiving_api,'transport',return_value=receiving_api.JSONResponse({}))as hop:
            producer.return_value.sign.return_value='signed'
            for path in READS:
                self.assertEqual(self.client.get(module.API+path,headers={'X-Lajur-Company':str(uuid4())}).status_code,409);hop.assert_not_called()
                self.assertEqual(self.client.get(module.API+path+'?q=%2B',headers={'X-Lajur-Company':str(self.active[1])}).status_code,200)
                self.assertEqual(hop.call_args.args[:3],('GET',module.API+path+'?q=%2B',b''));hop.reset_mock()
    def test_pages_are_shells_that_read_no_list(self):
        pages=((lambda r:documents.daftar_dokumen(r,self.active),'/biaya'),(recurring.listing,'/biaya/berulang'),(prepaid.listing,'/biaya-dibayar-di-muka'))
        for listing,path in pages:
            with self.subTest(path=path),patch.dict(os.environ,ON),patch.object(module.web,'_session',return_value=self.active),patch.object(frontend_assets,'expenses_markup',return_value='<script src="/static/x.js"></script>'),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active,**kwargs:HTMLResponse(body)),patch.object(module.web,'_stream_page',return_value='native')as native:
                html=listing(self.request(path)).body.decode()
                database.assert_not_called();native.assert_not_called()
                self.assertEqual(html.count('id="lajur-expenses"'),1);self.assertIn('href="'+path+'" aria-current="page"',html);self.assertIn(path+'?native=1',html)
                self.assertEqual(listing(self.request(path,b'native=1')),'native')
    def test_contract_matches_the_served_paths(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/expenses-v1.json').read_text())
        self.assertEqual(set(contract['paths']),{route.path for route in module.router.routes})
        self.assertTrue(all(set(path)=={'get'}for path in contract['paths'].values()))

if __name__=='__main__':unittest.main()
