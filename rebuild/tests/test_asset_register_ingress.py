"""Asset register list: a shell without database checks and one signed read."""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.requests import Request
from app import aset_register_web as native,asset_register_web as module,frontend_assets,receiving_api

ON={'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'}
class Register(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(module.router);self.client=TestClient(app)
        self.active=(uuid4(),uuid4(),'0'*64)
    def request(self,query=b''):return Request({'type':'http','method':'GET','path':'/aset-tetap','headers':[],'query_string':query})
    def test_read_is_gated_company_bound_and_has_no_writer(self):
        with patch.dict(os.environ,{**ON,'LAJUR_ASET_TETAP_ENABLED':'0'}):
            for path in('','/bootstrap'):self.assertEqual(self.client.get(module.API+path).status_code,503)
        self.assertEqual(self.client.post(module.API,json={}).status_code,405)
        identity=receiving_api.ServerIdentity(str(self.active[0]),str(self.active[1]),'lajur_pilot_a',10,1)
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'resolve',return_value=receiving_api.Resolved(identity,'Fixture','2026-12-25')),patch.object(receiving_api,'producer')as producer,patch.object(receiving_api,'transport',return_value=receiving_api.JSONResponse({}))as hop:
            producer.return_value.sign.return_value='signed'
            self.assertEqual(self.client.get(module.API,headers={'X-Lajur-Company':str(uuid4())}).status_code,409);hop.assert_not_called()
            self.assertEqual(self.client.get(module.API+'?status=siap',headers={'X-Lajur-Company':str(self.active[1])}).status_code,200)
            self.assertEqual(hop.call_args.args[:3],('GET',module.API+'?status=siap',b''))
    def test_page_opens_without_a_database_transaction(self):
        with patch.dict(os.environ,ON),patch.object(module.web,'_session',return_value=self.active),patch.object(frontend_assets,'asset_register_markup',return_value='<script src="/static/x.js"></script>'),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
            self.assertIn('id="lajur-asset-register"',native.daftar(self.request()).body.decode())
            database.assert_not_called();self.assertIsNone(module.shell(self.request(b'native=1')))
    def test_contract_matches_the_served_paths(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/asset-register-v1.json').read_text())
        self.assertEqual(set(contract['paths']),{route.path for route in module.router.routes})

if __name__=='__main__':unittest.main()
