"""Quotes/orders list: data-free shell, one signed read, no writer."""
import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams
from starlette.requests import Request
from app import aset_gate62,frontend_assets,pengadaan67_web,purchase_documents_web as module,receiving_api

ON={'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'}

class PurchaseDocuments(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(module.router);self.client=TestClient(app)
        self.active=(uuid4(),uuid4(),'0'*64)
    def test_disabled_module_never_reads_a_session(self):
        with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'0'}),patch.object(receiving_api.web,'_session')as session:
            for path in(module.API,module.API+'/assets',module.API+'/bootstrap'):self.assertEqual(self.client.get(path).status_code,503)
        session.assert_not_called()
    def test_profile_is_read_only(self):
        with patch.dict(os.environ,ON):self.assertFalse(receiving_api.writable(module.PROFILE))
        self.assertEqual(self.client.post(module.API,json={}).status_code,405)
    def test_company_must_match_before_the_private_hop(self):
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'transport')as hop:
            for headers in({},{'X-Lajur-Company':str(uuid4())}):self.assertEqual(self.client.get(module.API+'?kind=penawaran',headers=headers).status_code,409)
        hop.assert_not_called()
    def test_query_is_forwarded_unchanged_to_the_versioned_path(self):
        identity=receiving_api.ServerIdentity(str(self.active[0]),str(self.active[1]),'lajur_pilot_a',10,1)
        resolved=receiving_api.Resolved(identity,'Fixture','2026-12-25')
        with patch.dict(os.environ,ON),patch.object(receiving_api.web,'_session',return_value=self.active),patch.object(receiving_api,'resolve',return_value=resolved),patch.object(receiving_api,'producer')as producer,patch.object(receiving_api,'transport',return_value=receiving_api.JSONResponse({}))as hop:
            producer.return_value.sign.return_value='signed'
            self.assertEqual(self.client.get(module.API+'?kind=pesanan&q=%2B',headers={'X-Lajur-Company':str(self.active[1])}).status_code,200)
        self.assertEqual(hop.call_args.args[:3],('GET','/api/v1/purchasing/documents?kind=pesanan&q=%2B',b''))
    def test_page_is_a_shell_without_reading_documents(self):
        request=Request({'type':'http','method':'GET','path':'/pembelian','headers':[],'query_string':b'tab=pemesanan'})
        with patch.dict(os.environ,ON),patch.object(pengadaan67_web,'active_session',return_value=self.active),patch.object(frontend_assets,'purchase_documents_markup',return_value='<script src="/static/x.js"></script>'),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active,**kwargs:HTMLResponse(body)):
            html=pengadaan67_web.listing(request,tab='pemesanan').body.decode()
        database.assert_not_called()
        self.assertEqual(html.count('id="lajur-purchase-documents"'),1);self.assertEqual(html.count('data-purchase-navigation'),1+html.count('[data-purchase-navigation]'))
        self.assertIn('data-purchase-stage="pemesanan" aria-current="page"',html);self.assertIn('/pembelian?tab=pemesanan&amp;native=1',html)
    def test_asset_page_is_a_shell_with_both_category_tabs(self):
        from app import pembelian_aset65_web as assets
        request=Request({'type':'http','method':'GET','path':'/pembelian-aset','headers':[],'query_string':b'tab=tagihan'})
        for sections,goods in(('<nav class="purchase-sections"></nav>',1),('',0)):
            with self.subTest(goods=goods),patch.dict(os.environ,ON),patch.object(assets,'active_session',return_value=self.active),patch.object(frontend_assets,'purchase_documents_markup',return_value='<script src="/static/x.js"></script>'),patch('app.header_navigasi.purchase_sections',return_value=sections),patch.object(module.web,'_principal')as database,patch.object(module.web,'_page',side_effect=lambda title,body,active,**kwargs:HTMLResponse(body)):
                html=assets.listing(request,tab='tagihan').body.decode()
            database.assert_not_called()
            self.assertEqual(html.count('id="lajur-asset-purchases"'),1);self.assertIn('data-asset-stage="tagihan" aria-current="page"',html)
            self.assertNotIn('data-asset-navigation hidden',html);self.assertEqual(html.count('<nav data-purchase-navigation hidden'),goods);self.assertEqual(html.count('<nav data-purchase-navigation'),goods)
            self.assertIn('/pembelian-aset?tab=tagihan&amp;native=1',html)
    def test_contract_matches_the_served_paths(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/purchase-documents-v1.json').read_text())
        self.assertEqual(set(contract['paths']),{route.path for route in module.router.routes})
        self.assertTrue(all(set(path)=={'get'}for path in contract['paths'].values()))

if __name__=='__main__':unittest.main()
