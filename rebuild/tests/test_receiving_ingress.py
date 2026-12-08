"""Existing-session/CSRF transport contract. No database or financial writes."""
import base64,hashlib,json,os,sys,time,unittest
from pathlib import Path
from uuid import UUID,uuid4
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from app import receiving_api as api
from app.internal_channel import Producer,ServerIdentity,BODY_LIMIT

class ReceivingIngress(unittest.TestCase):
 def setUp(self):
  self.actor=UUID('11111111-1111-4111-8111-111111111111');self.company=UUID('22222222-2222-4222-8222-222222222222')
  self.csrf='a'*48;self.active=(self.actor,self.company,hashlib.sha256(self.csrf.encode()).hexdigest())
  self.identity=ServerIdentity(str(self.actor),str(self.company),'lajur_test_actor',12345,int(time.time()*1000)+60000)
  self.env=patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='1',LAJUR_POSTING_ENABLED='1',LAJUR_PUBLIC_HOST='receiving-fixture.up.railway.app',LAJUR_CSRF_SECRET='public-fixture-secret-not-used-for-signing-123456')
  self.env.start();self.addCleanup(self.env.stop)
  self.auth=patch.object(api.web,'_session',return_value=self.active).start();self.addCleanup(patch.stopall)
  self.resolve=patch.object(api,'resolve',return_value=api.Resolved(self.identity,'Perusahaan contoh','2026-12-08')).start()
  self.producer=patch.object(api,'producer',return_value=Producer(bytes(range(32)),'1234567890abcdef'*2)).start()
  self.transport=patch.object(api,'transport',return_value=JSONResponse(dict(items=[],pagination=dict(page=1,per_page=20,more=False,total=0)),headers=api.HEADERS)).start()
  app=FastAPI();app.include_router(api.router);self.client=TestClient(app,base_url='https://receiving-fixture.up.railway.app')
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',self.csrf)
 def headers(self):
  return {'X-Lajur-Company':str(self.company),'X-CSRF-Token':self.csrf,'Origin':'https://receiving-fixture.up.railway.app'}
 def command(self):
  return dict(company_id=str(self.company),request_id=str(uuid4()),event_id=str(uuid4()),receipt_id=str(uuid4()),
              revision=0,order_id=str(uuid4()),order_revision=1,action='receive',reason='',input=None,fingerprint=None)
 def test_get_ignores_forged_identity_headers_and_preserves_encoded_query(self):
  headers=self.headers();headers.update(Authorization='forged',Cookie='ignored',**{'X-Actor':'forged','X-Principal':'postgres'})
  response=self.client.get(api.PREFIX+'/orders?q=%2B&page=1',headers=headers)
  self.assertEqual(response.status_code,200);self.assertEqual(response.headers['cache-control'],'no-store')
  method,target,body,authorization=self.transport.call_args.args
  self.assertEqual((method,target,body),('GET',api.PREFIX+'/orders?q=%2B&page=1',b''))
  encoded=authorization.split('.')[1];claims=json.loads(base64.urlsafe_b64decode(encoded+'='*((-len(encoded))%4)))
  self.assertEqual(claims['actor'],str(self.actor));self.assertEqual(claims['company'],str(self.company));self.assertEqual(claims['principal'],'lajur_test_actor')
 def test_read_completed_after_company_switch_is_not_published(self):
  self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  response=self.client.get(api.PREFIX+'/orders',headers=self.headers())
  self.assertEqual(response.status_code,409);self.assertNotIn('items',response.json());self.transport.assert_called_once()
 def test_read_completed_after_access_revocation_is_not_published(self):
  self.resolve.side_effect=[api.Resolved(self.identity,'Perusahaan contoh','2026-12-08'),api.web.HTTPException(403,'synthetic revoke')]
  response=self.client.get(api.PREFIX+'/orders',headers=self.headers())
  self.assertEqual(response.status_code,403);self.assertNotIn('items',response.json());self.transport.assert_called_once()
 def test_preview_completed_after_company_switch_is_not_published(self):
  self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  response=self.client.post(api.PREFIX+'/preview',json=self.command(),headers=self.headers())
  self.assertEqual(response.status_code,409);self.assertNotIn('items',response.json())
 def test_known_commit_is_not_relabelled_failure_after_company_switch(self):
  payload=self.command()
  self.auth.side_effect=[self.active,(self.actor,uuid4(),self.active[2])]
  self.transport.return_value=JSONResponse(dict(receipt_id=payload['receipt_id'],event_id=payload['event_id'],revision=1,number='TRM-TEST-1',replayed=False),201,headers=api.HEADERS)
  response=self.client.post(api.PREFIX+'/commands',json=payload,headers=self.headers())
  self.assertEqual(response.status_code,201);self.assertEqual(response.json()['receipt_id'],payload['receipt_id'])
  self.auth.assert_called_once();self.transport.assert_called_once()
 def test_stale_company_is_rejected_before_lookup_or_transport(self):
  headers=self.headers();headers['X-Lajur-Company']=str(uuid4())
  response=self.client.get(api.PREFIX+'/orders',headers=headers)
  self.assertEqual(response.status_code,409);self.resolve.assert_not_called();self.transport.assert_not_called()
 def test_valid_post_forwards_the_exact_raw_body_once(self):
  payload=self.command();raw=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
  response=self.client.post(api.PREFIX+'/commands',content=raw,headers={**self.headers(),'Content-Type':'application/json'})
  self.assertEqual(response.status_code,200);self.transport.assert_called_once()
  self.assertEqual(self.transport.call_args.args[2],raw)
 def test_wrong_csrf_and_foreign_origin_never_dispatch(self):
  for key,value in [('X-CSRF-Token','wrong'),('Origin','https://other.invalid')]:
   with self.subTest(key=key):
    headers=self.headers();headers[key]=value
    response=self.client.post(api.PREFIX+'/commands',json=self.command(),headers=headers)
    self.assertEqual(response.status_code,403)
  self.transport.assert_not_called()
 def test_invalid_public_configuration_is_unavailable_before_dispatch(self):
  with patch.dict(os.environ,LAJUR_PUBLIC_HOST='invalid.test'):
   response=self.client.post(api.PREFIX+'/commands',json=self.command(),headers=self.headers())
  self.assertEqual(response.status_code,503);self.assertEqual(response.json()['code'],'unavailable')
  self.transport.assert_not_called()
 def test_foreign_company_body_cannot_override_current_session(self):
  payload=self.command();payload['company_id']=str(uuid4())
  response=self.client.post(api.PREFIX+'/commands',json=payload,headers=self.headers())
  self.assertEqual(response.status_code,409);self.transport.assert_not_called()
 def test_command_transport_failure_is_unknown_and_not_retried(self):
  payload=self.command();self.transport.side_effect=OSError('synthetic transport failure')
  response=self.client.post(api.PREFIX+'/commands',json=payload,headers=self.headers())
  self.assertEqual(response.status_code,503);self.assertEqual(response.json()['code'],'write_unknown')
  self.assertEqual(response.json()['request_id'],payload['request_id']);self.transport.assert_called_once()
 def test_preview_failure_is_not_an_uncertain_save(self):
  self.transport.side_effect=OSError('synthetic transport failure')
  response=self.client.post(api.PREFIX+'/preview',json=self.command(),headers=self.headers())
  self.assertEqual(response.status_code,503);self.assertEqual(response.json()['code'],'unavailable')
  self.transport.assert_called_once()
 def test_failure_before_dispatch_is_not_an_uncertain_save(self):
  self.producer.return_value=MagicMock(sign=MagicMock(side_effect=ValueError('synthetic setup failure')))
  response=self.client.post(api.PREFIX+'/commands',json=self.command(),headers=self.headers())
  self.assertEqual(response.status_code,503);self.assertEqual(response.json()['code'],'unavailable');self.transport.assert_not_called()
 def test_body_limit_and_content_type_fail_without_auth_database_work(self):
  response=self.client.post(api.PREFIX+'/commands',content=b'x'*(BODY_LIMIT+1),headers={**self.headers(),'Content-Type':'application/json'})
  self.assertEqual(response.status_code,413);self.auth.assert_not_called()
  response=self.client.post(api.PREFIX+'/commands',content=b'{}',headers={**self.headers(),'Content-Type':'text/plain'})
  self.assertEqual(response.status_code,415);self.auth.assert_not_called()
 def test_bootstrap_is_no_store_and_contains_the_existing_form_token_only(self):
  response=self.client.get(api.PREFIX+'/bootstrap')
  self.assertEqual(response.status_code,200);self.assertEqual(response.json()['csrf_token'],self.csrf)
  self.assertEqual(response.json()['company_id'],str(self.company));self.assertNotIn('principal',response.json())
  self.assertEqual(response.headers['cache-control'],'no-store');self.transport.assert_not_called()
 def test_disabled_feature_never_dispatches(self):
  with patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='0'):
   response=self.client.get(api.PREFIX+'/orders',headers=self.headers())
  self.assertEqual(response.status_code,503);self.transport.assert_not_called()
 def test_invalid_internal_response_preserves_uncertain_command_without_retry(self):
  for suffix in ['/commands','/preview']:
   for response_body in [b'{bad json',b'['*1100+b'0'+b']'*1100,b'x'*(api.RESPONSE_LIMIT+1)]:
    with self.subTest(suffix=suffix,bytes=len(response_body)):
     self.transport.side_effect=original_transport
     with patch('http.client.HTTPConnection')as connection,patch.dict(os.environ,LAJUR_RECEIVING_INTERNAL_PORT='9123'):
      fake=connection.return_value;fake.getresponse.return_value.status=200
      fake.getresponse.return_value.read.return_value=response_body
      payload=self.command();response=self.client.post(api.PREFIX+suffix,json=payload,headers=self.headers())
      self.assertEqual(response.status_code,503)
      self.assertEqual(response.json()['code'],'write_unknown'if suffix=='/commands'else'unavailable')
      self.assertEqual(response.json()['request_id'],payload['request_id'])
      fake.request.assert_called_once();fake.close.assert_called_once()
 def test_outgoing_transport_has_an_explicit_header_allowlist_and_no_proxy(self):
  # Test the actual function rather than the mocked per-request hop.
  with patch.object(http_module:=__import__('http.client',fromlist=['HTTPConnection']),'HTTPConnection')as connection:
   fake=connection.return_value;fake.getresponse.return_value.status=200
   fake.getresponse.return_value.read.return_value=b'{"items":[]}'
   with patch.dict(os.environ,LAJUR_RECEIVING_INTERNAL_PORT='9123'):
    # Save the original implementation before it was patched in setUp.
    original_transport('POST',api.PREFIX+'/commands',b'{}','LajurInternal public-fixture')
   kwargs=fake.request.call_args.kwargs;headers=kwargs['headers']
   self.assertEqual(set(headers),{'Accept','Authorization','Content-Type'})
   self.assertEqual(connection.call_args.args,('127.0.0.1',9123))
   fake.close.assert_called_once()

 def test_posting_disabled_cannot_dispatch_command(self):
  with patch.dict(os.environ,LAJUR_POSTING_ENABLED='0'):
   response=self.client.post(api.PREFIX+'/commands',json=self.command(),headers=self.headers())
  self.assertEqual(response.status_code,403);self.resolve.assert_not_called();self.transport.assert_not_called()

original_transport=api.transport
