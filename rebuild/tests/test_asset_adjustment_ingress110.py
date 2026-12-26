"""ASGI ingress composition only. Auth resolution/private Rust hop mocked;
not a PostgreSQL, native Rust HTTP or financial posting proof.
"""
import base64,json,os,sys,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
import test_supplier_money_ingress as fixtures
from app import receiving_api as api,asset_adjustment_web as routes,period_control_startup as gate
class AssetAdjustmentIngress(unittest.TestCase):
 def setUp(self):
  h=fixtures.SupplierMoneyIngress();h.setUp();self.addCleanup(h.doCleanups);self.h=h
  p=patch.dict(os.environ,LAJUR_ASSET_ADJUSTMENT76_ENABLED='1',LAJUR_ASSET_ADJUSTMENT76_POSTING='1',LAJUR_PUBLIC_HOST='testserver');p.start();self.addCleanup(p.stop)
  # In-process ASGI only: config is synthetic, while real Origin/CSRF checks run.
  settings=patch.object(api.web,'_settings',return_value=('testserver',b'public-asgi-fixture-key-not-production'));settings.start();self.addCleanup(settings.stop)
  app=FastAPI();app.include_router(routes.router);self.client=TestClient(app,base_url='https://testserver');self.addCleanup(self.client.close)
  self.client.cookies.set('lajur_session','b'*48);self.client.cookies.set('lajur_csrf',h.csrf)
 def headers(self):return self.h.headers()|{'Origin':'https://testserver'}
 def preview(self):return dict(company_id=str(self.h.company),acquisition_id=str(uuid4()),input={'jenis':'renovasi'})
 def command(self):return dict(company_id=str(self.h.company),asset_id=str(uuid4()),request_id=str(uuid4()),input={'jenis':'renovasi'},fingerprint='a'*64)
 def test_preview_without_command_nonce_binds_unchanged_body_and_read_correlation(self):
  body=self.preview()
  with patch.dict(os.environ,LAJUR_ASSET_ADJUSTMENT76_POSTING='0'):
   r=self.client.post(routes.PREFIX+'/preview',json=body,headers=self.headers())
  self.assertEqual(r.status_code,200)
  method,target,raw,signature=self.h.transport.call_args.args
  self.assertEqual((method,target),('POST',routes.PREFIX+'/preview'));self.assertEqual(json.loads(raw),body)
  claims=json.loads(base64.urlsafe_b64decode(signature.split('.')[1]+'='*((-len(signature.split('.')[1]))%4)))
  self.assertEqual(claims['company'],str(self.h.company));self.assertIsInstance(claims['request_id'],str);self.assertNotIn('request_id',json.loads(raw))
 def test_only_asset_preview_has_the_nonce_free_dto(self):
  body=self.preview()
  r=self.client.post(routes.PREFIX+'/commands',json=body,headers=self.headers());self.assertEqual(r.status_code,422)
  self.h.transport.assert_not_called()
  body=self.command();self.h.transport.return_value=JSONResponse({'receipt_id':str(uuid4())},201)
  r=self.client.post(routes.PREFIX+'/commands',json=body,headers=self.headers());self.assertEqual(r.status_code,201)
  self.assertEqual(json.loads(self.h.transport.call_args.args[2])['request_id'],body['request_id'])
 def test_command_flags_csrf_and_company_fail_before_dispatch(self):
  for flag in ('LAJUR_ASSET_ADJUSTMENT76_ENABLED','LAJUR_ASSET_ADJUSTMENT76_POSTING','LAJUR_POSTING_ENABLED'):
   with self.subTest(flag=flag),patch.dict(os.environ,{flag:'0'}):
    self.assertIn(self.client.post(routes.PREFIX+'/commands',json=self.command(),headers=self.headers()).status_code,(403,503))
  self.assertEqual(self.client.post(routes.PREFIX+'/preview',json=self.preview(),headers=self.headers()|{'X-CSRF-Token':'bad'}).status_code,403)
  self.assertEqual(self.client.post(routes.PREFIX+'/preview',json=self.preview()|{'company_id':str(uuid4())},headers=self.headers()).status_code,409)
  self.h.transport.assert_not_called()
 def test_unallocated_or_bad_resource_never_reaches_session_transport(self):
  with patch.object(gate,'MODULE',None):
   for path in ('/bootstrap','/acquisitions/'+str(uuid4())):
    self.assertEqual(self.client.get(routes.PREFIX+path,headers=self.headers()).status_code,503)
   self.assertEqual(self.client.post(routes.PREFIX+'/commands',json=self.command(),headers=self.headers()).status_code,503)
  self.assertEqual(self.client.get(routes.PREFIX+'/acquisitions/not-an-id',headers=self.headers()).status_code,422)
  self.h.transport.assert_not_called()
 def test_lost_command_ack_keeps_exact_id_and_never_retries(self):
  body=self.command();self.h.transport.side_effect=OSError('Synthetic uncertain receipt')
  r=self.client.post(routes.PREFIX+'/commands',json=body,headers=self.headers());self.assertEqual(r.status_code,503);self.assertEqual(r.json()['code'],'write_unknown');self.assertEqual(r.json()['request_id'],body['request_id']);self.h.transport.assert_called_once()
 def test_read_context_is_rechecked_and_options_keep_encoded_filter(self):
  self.h.auth.side_effect=[self.h.active,(self.h.actor,uuid4(),self.h.active[2])]
  r=self.client.get(routes.PREFIX+'/acquisitions/'+str(uuid4())+'/options?kind=sources&q=%2B&page=2',headers=self.headers())
  self.assertEqual(r.status_code,409);self.assertTrue(self.h.transport.call_args.args[1].endswith('kind=sources&q=%2B&page=2'))
 def test_page_names_the_asset_uses_the_shared_back_and_explains_missing_recognition(self):
  from contextlib import contextmanager
  from fastapi.responses import HTMLResponse
  from app import aset_register,next110_startup,aset_register_web
  asset,acquisition=uuid4(),uuid4();seen={}
  def page(title,content,session,**kw):seen.update(kw,content=content);return HTMLResponse(content)
  for row in((acquisition,),None):
   class C:
    def execute(self,*a):return self
    def fetchone(self):return row
   @contextmanager
   def principal(*a,**k):yield C()
   with patch.object(routes.web,'_session',lambda r:self.h.active),patch.object(api,'resolve'),patch.object(routes.web,'_principal',principal),patch.object(next110_startup,'ready',lambda c:True),patch.object(aset_register,'get',lambda c,i:dict(nomor='AST-1',nama='Mesin <uji>')),patch.object(routes.frontend_assets,'asset_adjustment_markup',lambda:'<script></script>'),patch.object(aset_register_web,'writable',lambda:False),patch.object(routes.web,'_page',page):
    r=self.client.get('/aset-tetap/'+str(asset)+'/penyesuaian')
   self.assertIn('<strong>Mesin &lt;uji&gt;</strong><span>AST-1</span>',r.text);self.assertNotIn('Kembali ke',r.text);self.assertNotIn('frontend_header',seen)
   self.assertEqual(r.status_code,200 if row else 409);self.assertEqual('data-asset-editable="0"'in r.text,bool(row));self.assertEqual('belum memiliki pengakuan'in r.text,not row)
if __name__=='__main__':unittest.main()
