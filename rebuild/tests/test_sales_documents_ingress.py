"""Sales lists: data-free shell, one signed read, each module's own switch."""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.requests import Request
from app import faktur_jasa_web,pemesanan_web,penawaran_web,pengiriman_web,tagihan47_web
from app import sales_documents_web as module,frontend_assets,receiving_api

ON={'LAJUR_KONTAK_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'}
LISTS={'penawaran':penawaran_web.listing,'pemesanan':pemesanan_web.listing,'pengiriman':pengiriman_web.listing,'jasa':faktur_jasa_web.daftar,'barang':tagihan47_web.listing}

class SalesDocuments(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(module.router);self.client=TestClient(app)
        self.active=(uuid4(),uuid4(),'0'*64)
    def test_each_list_follows_its_module(self):
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session')as session,patch.object(module,'available',return_value=False):
            for path in('/bootstrap',*('?stage='+stage for stage in LISTS)):self.assertEqual(self.client.get(module.API+path).status_code,503,path)
            session.assert_not_called()
        with patch.dict(os.environ,{},clear=True):self.assertEqual([s for s in LISTS if module.available(s)],[])
        self.assertFalse(module.available('retur'))
    def test_read_only_and_company_checked_before_forwarding(self):
        self.assertFalse(receiving_api.writable(module.PROFILE))
        self.assertEqual(self.client.post(module.API,json={}).status_code,405)
        identity=receiving_api.ServerIdentity(str(self.active[0]),str(self.active[1]),'lajur_pilot_a',10,1)
        with patch.dict(os.environ,ON),patch.object(module,'available',return_value=True),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'resolve',return_value=receiving_api.Resolved(identity,'Fixture','2026-12-25')),patch.object(receiving_api,'producer')as producer,patch.object(receiving_api,'transport',return_value=receiving_api.JSONResponse({}))as hop:
            producer.return_value.sign.return_value='signed'
            self.assertEqual(self.client.get(module.API+'?stage=jasa',headers={'X-Lajur-Company':str(uuid4())}).status_code,409);hop.assert_not_called()
            self.assertEqual(self.client.get(module.API+'?stage=jasa&q=%2B',headers={'X-Lajur-Company':str(self.active[1])}).status_code,200)
            self.assertEqual(hop.call_args.args[:3],('GET',module.API+'?stage=jasa&q=%2B',b''))
    def test_pages_are_shells_that_read_no_list(self):
        for stage,listing in LISTS.items():
            path=module.PATHS[stage]
            request=lambda query=b'':Request({'type':'http','method':'GET','path':path,'headers':[],'query_string':query})
            owner=sys.modules[listing.__module__]
            sessions=[patch.object(owner,name,return_value=self.active)for name in('session_for','_session','session')if hasattr(owner,name)]
            for item in sessions:item.start()
            try:
                with self.subTest(stage=stage),patch.object(module,'available',return_value=True),patch.object(frontend_assets,'sales_documents_markup',return_value='<script src="/static/x.js"></script>'),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active,**kwargs:HTMLResponse(body)),patch.object(module.web,'_stream_page',return_value='native')as native:
                    html=listing(request()).body.decode()
                    database.assert_not_called();native.assert_not_called()
                    self.assertEqual(html.count('id="lajur-sales-documents"'),1);self.assertIn(path+'?native=1',html)
                    self.assertEqual('data-tab-paths="/penjualan /penjualan/barang" hidden'in html,stage not in('jasa','barang'))
                    if stage in('jasa','barang'):self.assertIn('<a href="'+path+'" aria-current="page">',html)
                    if stage!='barang':self.assertEqual(listing(request(b'native=1')),'native')
            finally:
                for item in sessions:item.stop()
    def test_contract_matches_the_served_paths(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/sales-documents-v1.json').read_text())
        self.assertEqual(set(contract['paths']),{route.path for route in module.router.routes})
        self.assertEqual(contract['components']['schemas']['SalesStage']['enum'],list(LISTS))

if __name__=='__main__':unittest.main()
