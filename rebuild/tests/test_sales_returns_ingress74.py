"""Actual public HTTP boundary; private hop mocked, not SQL posting proof."""
import json,os,unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
import test_supplier_money_ingress as fixtures
from app import receiving_api as api,sales_returns_api as routes
class SalesReturnsIngress(unittest.TestCase):
 def setUp(self):
  h=fixtures.SupplierMoneyIngress();h.setUp();self.addCleanup(h.doCleanups);self.h=h
  p=patch.dict(os.environ,LAJUR_SALES_RETURN74_ENABLED='1',LAJUR_SALES_RETURN74_POSTING='1');p.start();self.addCleanup(p.stop)
  app=FastAPI();app.include_router(routes.router);self.client=TestClient(app,base_url='https://receiving-fixture.up.railway.app')
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',h.csrf)
 def test_commands_require_both_posting_gates_and_csrf(self):
  for flag in ('LAJUR_SALES_RETURN74_ENABLED','LAJUR_SALES_RETURN74_POSTING','LAJUR_POSTING_ENABLED'):
   with self.subTest(flag=flag),patch.dict(os.environ,{flag:'0'}):
    r=self.client.post(routes.PREFIX+'/commands',json=self.h.command(),headers=self.h.headers());self.assertIn(r.status_code,(403,503))
  r=self.client.post(routes.PREFIX+'/commands',json=self.h.command(),headers=self.h.headers()|{'X-CSRF-Token':'bad'});self.assertEqual(r.status_code,403);self.h.transport.assert_not_called()
 def test_lost_ack_is_unknown_and_never_retried(self):
  self.h.transport.side_effect=OSError('Lost fixture ACK');p=self.h.command();r=self.client.post(routes.PREFIX+'/commands',json=p,headers=self.h.headers());self.assertEqual(r.status_code,503);self.assertEqual(r.json()['code'],'write_unknown');self.assertEqual(r.json()['request_id'],p['request_id']);self.h.transport.assert_called_once()
 def test_preview_and_exact_status_remain_reads_when_posting_paused(self):
  with patch.dict(os.environ,LAJUR_SALES_RETURN74_POSTING='0'):
   for path in ('/preview','/requests/status'):
    self.h.transport.reset_mock();r=self.client.post(routes.PREFIX+path,json=self.h.command(),headers=self.h.headers());self.assertEqual(r.status_code,200);self.assertEqual(self.h.transport.call_args.args[1],routes.PREFIX+path)
  self.h.transport.side_effect=OSError('Read failed');r=self.client.post(routes.PREFIX+'/requests/status',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.json()['code'],'unavailable')
 def test_read_status_rechecks_company_after_hop(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];r=self.client.post(routes.PREFIX+'/requests/status',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.status_code,409);self.assertEqual(r.json()['code'],'conflict')
 def test_known_command_ack_survives_a_later_context_switch(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];ack={'document_id':str(uuid4()),'event_id':str(uuid4()),'revision':1,'number':'RPB-2026-000001'};self.h.transport.return_value=JSONResponse(ack,201)
  r=self.client.post(routes.PREFIX+'/commands',json=self.h.command(),headers=self.h.headers());self.assertEqual(r.status_code,201);self.assertEqual(r.json(),ack);self.h.auth.assert_called_once()
 def test_foreign_scope_bad_id_and_unregistered_cancel_do_not_dispatch(self):
  r=self.client.post(routes.PREFIX+'/commands',json=self.h.command()|{'company_id':str(uuid4())},headers=self.h.headers());self.assertEqual(r.status_code,409)
  self.assertEqual(self.client.get(routes.PREFIX+'/documents/not-uuid',headers=self.h.headers()).status_code,422)
  self.assertEqual(self.client.post(routes.PREFIX+'/cancel',json=self.h.command(),headers=self.h.headers()).status_code,404);self.h.transport.assert_not_called()
 def test_bootstrap_discards_changed_context(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])];r=self.client.get(routes.PREFIX+'/bootstrap');self.assertEqual(r.status_code,409);self.assertNotIn('csrf_token',r.json())
if __name__=='__main__':unittest.main()
