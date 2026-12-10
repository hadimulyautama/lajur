"""Settlement ingress delta: genuine HTTP/session boundary, mocked private hop."""
import base64,hashlib,json,os,sys,time,unittest
from pathlib import Path
from uuid import UUID,uuid4
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from app import receiving_api as api,supplier_money_api as routes
from app.internal_channel import Producer,ServerIdentity

class SupplierMoneyIngress(unittest.TestCase):
 def setUp(self):
  self.actor=uuid4();self.company=uuid4();self.csrf='a'*48
  self.active=(self.actor,self.company,hashlib.sha256(self.csrf.encode()).hexdigest())
  self.identity=ServerIdentity(str(self.actor),str(self.company),'lajur_test_actor',12345,int(time.time()*1000)+60000)
  self.patches=[]
  def start(p):
   self.patches.append(p);return p.start()
  start(patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='0',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_POSTING_ENABLED='1',LAJUR_PUBLIC_HOST='receiving-fixture.up.railway.app',LAJUR_CSRF_SECRET='public-fixture-secret-not-used-for-signing-123456'))
  self.auth=start(patch.object(api.web,'_session',return_value=self.active))
  self.resolve=start(patch.object(api,'resolve',return_value=api.Resolved(self.identity,'Perusahaan contoh','2026-12-09')))
  start(patch.object(api,'producer',return_value=Producer(bytes(range(32)),'1234567890abcdef'*2)))
  self.transport=start(patch.object(api,'transport',return_value=JSONResponse({'items':[]},headers=api.HEADERS)))
  self.addCleanup(lambda:[p.stop()for p in reversed(self.patches)])
  app=FastAPI();app.include_router(routes.router)
  self.client=TestClient(app,base_url='https://receiving-fixture.up.railway.app')
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',self.csrf)
 def headers(self):return {'X-Lajur-Company':str(self.company),'X-CSRF-Token':self.csrf,'Origin':'https://receiving-fixture.up.railway.app'}
 def command(self):return dict(company_id=str(self.company),request_id=str(uuid4()),document_id=str(uuid4()),event_id=str(uuid4()),kind='advance_refund')
 def test_identity_and_exact_path_are_bound_to_server_session(self):
  headers=self.headers()|{'Authorization':'forged','X-Actor':str(uuid4())}
  result=self.client.get(routes.PREFIX+'/accounts?q=%2B&per_page=20',headers=headers)
  self.assertEqual(result.status_code,200)
  method,target,body,signature=self.transport.call_args.args
  self.assertEqual((method,target,body),('GET',routes.PREFIX+'/accounts?q=%2B&per_page=20',b''))
  claims=json.loads(base64.urlsafe_b64decode(signature.split('.')[1]+'='*((-len(signature.split('.')[1]))%4)))
  self.assertEqual(claims['actor'],str(self.actor));self.assertEqual(claims['company'],str(self.company))
 def test_post_requires_both_global_and_module_gates(self):
  for flag in ('LAJUR_SUPPLIER_MONEY71_ENABLED','LAJUR_SUPPLIER_MONEY71_POSTING','LAJUR_POSTING_ENABLED'):
   with self.subTest(flag=flag),patch.dict(os.environ,{flag:'0'}):
    result=self.client.post(routes.PREFIX+'/commands',json=self.command(),headers=self.headers())
    self.assertIn(result.status_code,(403,503))
  self.transport.assert_not_called()
 def test_preview_remains_read_only_when_posting_is_off(self):
  with patch.dict(os.environ,LAJUR_SUPPLIER_MONEY71_POSTING='0'):
   result=self.client.post(routes.PREFIX+'/preview',json=self.command(),headers=self.headers())
  self.assertEqual(result.status_code,200);self.assertEqual(self.transport.call_args.args[1],routes.PREFIX+'/preview')
 def test_foreign_company_and_wrong_csrf_never_dispatch(self):
  result=self.client.post(routes.PREFIX+'/commands',json=self.command()|{'company_id':str(uuid4())},headers=self.headers())
  self.assertEqual(result.status_code,409)
  result=self.client.post(routes.PREFIX+'/commands',json=self.command(),headers=self.headers()|{'X-CSRF-Token':'bad'})
  self.assertEqual(result.status_code,403);self.transport.assert_not_called()
 def test_stale_read_is_discarded_and_ack_is_preserved(self):
  self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  result=self.client.get(routes.PREFIX+'/accounts',headers=self.headers())
  self.assertEqual(result.status_code,409);self.assertNotIn('items',result.json())
  self.auth.reset_mock();self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  body=self.command();self.transport.return_value=JSONResponse({'document_id':body['document_id'],'event_id':body['event_id'],'revision':1,'number':'TP-TEST-1','replayed':False},201,headers=api.HEADERS)
  result=self.client.post(routes.PREFIX+'/commands',json=body,headers=self.headers())
  self.assertEqual(result.status_code,201);self.assertEqual(result.json()['document_id'],body['document_id']);self.auth.assert_called_once()
 def test_lost_ack_is_not_retried(self):
  body=self.command();self.transport.side_effect=OSError('synthetic lost ACK')
  result=self.client.post(routes.PREFIX+'/commands',json=body,headers=self.headers())
  self.assertEqual(result.status_code,503);self.assertEqual(result.json()['code'],'write_unknown');self.assertEqual(result.json()['request_id'],body['request_id']);self.transport.assert_called_once()
 def test_bootstrap_does_not_publish_company_or_csrf_after_context_switch(self):
  self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  result=self.client.get(routes.PREFIX+'/bootstrap')
  self.assertEqual(result.status_code,409);self.assertEqual(result.json()['code'],'conflict');self.assertEqual(result.json()['fields'][0]['field'],'context')
  self.assertNotIn('company_id',result.json());self.assertNotIn('csrf_token',result.json());self.transport.assert_not_called()
 def test_bootstrap_rechecks_revocation_and_normal_payload(self):
  self.resolve.side_effect=[api.Resolved(self.identity,'Perusahaan contoh','2026-12-09'),api.web.HTTPException(403,'revoked')]
  result=self.client.get(routes.PREFIX+'/bootstrap');self.assertEqual(result.status_code,403);self.assertNotIn('actor_id',result.json())
  self.resolve.side_effect=None
  result=self.client.get(routes.PREFIX+'/bootstrap');self.assertEqual(result.status_code,200);self.assertEqual(result.json()['company_id'],str(self.company));self.assertEqual(result.headers['cache-control'],'no-store')
 def test_read_history_and_payment_paths_and_invalid_id(self):
  ident=str(uuid4())
  for suffix in ('/history',''):
   result=self.client.get(routes.PREFIX+'/documents/'+ident+suffix,headers=self.headers())
   self.assertEqual(result.status_code,200);self.assertEqual(self.transport.call_args.args[1],routes.PREFIX+'/documents/'+ident+suffix)
  self.transport.reset_mock()
  result=self.client.get(routes.PREFIX+'/documents/not-a-uuid',headers=self.headers())
  self.assertEqual(result.status_code,422);self.transport.assert_not_called()

 def test_cancel_is_authenticated_writing_and_lost_ack_is_never_retried(self):
  body=self.command()
  result=self.client.post(routes.PREFIX+'/cancel-request',json=body,headers=self.headers()|{'X-CSRF-Token':'bad'})
  self.assertEqual(result.status_code,403);self.transport.assert_not_called()
  with patch.dict(os.environ,LAJUR_SUPPLIER_MONEY71_POSTING='0'):
   result=self.client.post(routes.PREFIX+'/cancel-request',json=body,headers=self.headers())
  self.assertIn(result.status_code,(403,503));self.transport.assert_not_called()
  self.transport.side_effect=OSError('synthetic cancel ACK lost')
  result=self.client.post(routes.PREFIX+'/cancel-request',json=body,headers=self.headers())
  self.assertEqual(result.status_code,503);self.assertEqual(result.json()['code'],'write_unknown');self.assertEqual(result.json()['request_id'],body['request_id']);self.transport.assert_called_once()

if __name__=='__main__':unittest.main()
