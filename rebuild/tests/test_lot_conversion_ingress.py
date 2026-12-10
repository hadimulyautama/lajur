"""Lot ingress contract delta; real HTTP boundary with private hop mocked.
Not a PostgreSQL, business posting, browser or deployment proof.
"""
import base64,json,os,unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
import test_supplier_money_ingress as fixtures
from app import receiving_api as api,lot_conversion_api as routes

class LotConversionIngress(unittest.TestCase):
 def setUp(self):
  h=fixtures.SupplierMoneyIngress();h.setUp();self.addCleanup(h.doCleanups);self.h=h
  p=patch.dict(os.environ,LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1');p.start();self.addCleanup(p.stop)
  app=FastAPI();app.include_router(routes.router);self.client=TestClient(app,base_url='https://receiving-fixture.up.railway.app')
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',h.csrf)
 def test_server_identity_scope_and_closed_paths(self):
  r=self.client.get(routes.PREFIX+'/lots?warehouse_id='+str(uuid4())+'&product_id='+str(uuid4())+'&per_page=20',headers=self.h.headers()|{'X-Actor':str(uuid4()),'Authorization':'forged'})
  self.assertEqual(r.status_code,200);method,target,body,signature=self.h.transport.call_args.args
  token=signature.split('.')[1];claims=json.loads(base64.urlsafe_b64decode(token+'='*((-len(token))%4)))
  self.assertEqual(claims['actor'],str(self.h.actor));self.assertEqual(claims['company'],str(self.h.company));self.assertEqual(method,'GET');self.assertTrue(target.startswith(routes.PREFIX+'/lots?'))
  self.h.transport.reset_mock();r=self.client.post(routes.PREFIX+'/commands',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.status_code,404);self.h.transport.assert_not_called()
 def test_apply_and_cancel_are_writes_under_both_gates(self):
  for path in ('/apply','/cancel'):
   for flag in ('LAJUR_PHYSICAL_LOTS72_ENABLED','LAJUR_PHYSICAL_LOTS72_POSTING','LAJUR_POSTING_ENABLED'):
    with self.subTest(path=path,flag=flag),patch.dict(os.environ,{flag:'0'}):
     r=self.client.post(routes.PREFIX+path,json=self.h.command(),headers=self.h.headers());self.assertIn(r.status_code,(403,503))
  self.h.transport.assert_not_called()
 def test_preview_allowed_when_posting_paused_but_no_mutation_receipt(self):
  with patch.dict(os.environ,LAJUR_PHYSICAL_LOTS72_POSTING='0'):
   r=self.client.post(routes.PREFIX+'/preview',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.status_code,200)
  self.h.transport.side_effect=OSError('Synthetic preview timeout');r=self.client.post(routes.PREFIX+'/preview',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.json()['code'],'unavailable')
 def test_foreign_company_or_missing_csrf_never_dispatch(self):
  r=self.client.post(routes.PREFIX+'/apply',json=self.h.command()|{'company_id':str(uuid4())},headers=self.h.headers());self.assertEqual(r.status_code,409)
  r=self.client.post(routes.PREFIX+'/apply',json=self.h.command(),headers=self.h.headers()|{'X-CSRF-Token':'bad'});self.assertEqual(r.status_code,403);self.h.transport.assert_not_called()
 def test_lost_apply_and_cancel_ack_remain_unknown_without_retry(self):
  self.h.transport.side_effect=OSError('Synthetic lost ACK')
  for path in ('/apply','/cancel'):
   self.h.transport.reset_mock();body=self.h.command();r=self.client.post(routes.PREFIX+path,json=body,headers=self.h.headers())
   self.assertEqual(r.status_code,503);self.assertEqual(r.json()['code'],'write_unknown');self.assertEqual(r.json()['request_id'],body['request_id']);self.h.transport.assert_called_once()
 def test_known_apply_ack_is_not_replaced_by_context_switch(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];body=self.h.command();ack={'document_id':body['document_id'],'event_id':body['event_id'],'revision':1,'number':'KV-TEST-1','replayed':False};self.h.transport.return_value=JSONResponse(ack,201)
  r=self.client.post(routes.PREFIX+'/apply',json=body,headers=self.h.headers());self.assertEqual(r.status_code,201);self.assertEqual(r.json(),ack);self.h.auth.assert_called_once()
 def test_stale_read_is_discarded(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];r=self.client.get(routes.PREFIX+'/warehouses',headers=self.h.headers());self.assertEqual(r.status_code,409);self.assertNotIn('items',r.json())
 def test_bootstrap_requires_explicit_current_company_scope(self):
  for headers in ({},{'X-Lajur-Company':str(uuid4())}):
   r=self.client.get(routes.PREFIX+'/bootstrap',headers=headers);self.assertEqual(r.status_code,409);self.assertNotIn('csrf_token',r.json())
  r=self.client.get(routes.PREFIX+'/bootstrap',headers=self.h.headers());self.assertEqual(r.status_code,200);self.assertEqual(r.json()['company_id'],str(self.h.company))
 def test_bootstrap_does_not_leak_after_company_switch(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];r=self.client.get(routes.PREFIX+'/bootstrap',headers=self.h.headers());self.assertEqual(r.status_code,409);self.assertNotIn('csrf_token',r.json());self.assertNotIn('company_id',r.json())
 def test_identified_reader_routes_and_invalid_id(self):
  ident=str(uuid4())
  for suffix in ('/documents/'+ident,'/documents/'+ident+'/history','/requests/'+ident,'/formulas/'+ident):
   r=self.client.get(routes.PREFIX+suffix,headers=self.h.headers());self.assertEqual(r.status_code,200);self.assertEqual(self.h.transport.call_args.args[1],routes.PREFIX+suffix)
  self.h.transport.reset_mock();r=self.client.get(routes.PREFIX+'/documents/not-an-id',headers=self.h.headers());self.assertEqual(r.status_code,422);self.h.transport.assert_not_called()
if __name__=='__main__':unittest.main()
