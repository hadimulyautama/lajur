"""Actual order HTTP entry/form; DB is mocked here, native SQL QA is separate."""
from contextlib import ExitStack,contextmanager
from copy import deepcopy
import os,unittest
from urllib.parse import urlencode
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from starlette.datastructures import FormData
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pemesanan as domain,pemesanan_web as screen,pemesanan_form as forms,web,list_paging
from test_penawaran_form import (ACTIVE,HOST,CSRF,ROOT,FINGERPRINT,Result,raw,payload,snapshot,record)

class Connection:
 def __init__(self):self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q.startswith('SELECT lajur.pratinjau_pemesanan44('):return Result((dict(snapshot=snapshot(),fingerprint=FINGERPRINT),))
  if q.startswith('SELECT lajur.simpan_pemesanan44('):return Result((uuid4(),))
  if q.startswith('SELECT snapshot,encode('):return Result((snapshot(),FINGERPRINT))
  raise AssertionError(q)
 def writers(self):return[c for c in self.calls if c[0].startswith('SELECT lajur.simpan_pemesanan44(')]

def order_payload(**kw):return {**payload(state='open',**kw),'asal_penawaran':''}
def order_record():
 r=record();r['status']='open';r['nomor']='PS-2026-000001';r['snapshot']['asal_penawaran']=None;return r

class OrderHttp(unittest.TestCase):
 def setUp(self):
  s=self.s=ExitStack();self.addCleanup(s.close);self.c=Connection()
  @contextmanager
  def principal(active,**kwargs):
   self.assertEqual(active[:2],ACTIVE[:2]);yield self.c
  s.enter_context(patch.dict(os.environ,dict(LAJUR_PEMESANAN_ENABLED='1',LAJUR_PENAWARAN_ENABLED='1',LAJUR_PUBLIC_HOST=HOST,LAJUR_CSRF_SECRET='s'*48)))
  s.enter_context(patch.object(web,'_session',return_value=ACTIVE));s.enter_context(patch.object(web,'_principal',side_effect=principal))
  s.enter_context(patch.object(web,'_page',side_effect=lambda title,body,active:HTMLResponse('<main><h1>'+title+'</h1>'+body+'</main>')))
  for obj,name,value in[(screen.gate,'ready',True),(screen.reads,'options',{}),(screen.reads,'receipt',None),(screen.reads,'source',order_record()),(screen.reads,'history',[]),(screen,'names',None)]:s.enter_context(patch.object(obj,name,return_value=value))
  app=FastAPI();app.add_middleware(list_paging.ListPreferences);app.include_router(screen.router)
  self.client=TestClient(app,base_url='https://'+HOST,cookies={'lajur_csrf':CSRF},follow_redirects=False);self.addCleanup(self.client.close)
 def post(self,path,data):return self.client.post(path,content=urlencode(data),headers={'Origin':'https://'+HOST,'Content-Type':'application/x-www-form-urlencoded'})
 def test_create_is_one_save_with_source_bound_to_native_writer(self):
  data=order_payload();source=str(uuid4());data['asal_penawaran']=source
  r=self.post(domain.BASE+'/simpan/'+str(ROOT),data)
  self.assertEqual(r.status_code,303);self.assertEqual(len(self.c.writers()),1)
  args=self.c.writers()[0][1];self.assertEqual(str(args[-1]),source);self.assertEqual(args[4],'open')
 def test_open_edit_detail_and_delete_confirmation_never_write(self):
  for path in ['/baru','/'+str(ROOT),'/'+str(ROOT)+'/ubah','/'+str(ROOT)+'/hapus']:
   r=self.client.get(domain.BASE+path);self.assertEqual(r.status_code,200,path)
  self.assertFalse(self.c.writers());self.assertIn('Hapus Pemesanan',r.text)
 def test_invalid_quantity_keeps_input_source_and_key(self):
  data=order_payload();data['item.0.jumlah']='0';data['asal_penawaran']=str(uuid4())
  r=self.post(domain.BASE+'/simpan/'+str(ROOT),data)
  self.assertEqual(r.status_code,422);self.assertFalse(self.c.writers());self.assertIn(data['asal_penawaran'],r.text);self.assertIn(data['permintaan'],r.text)
 def test_csrf_and_cross_company_rejected_before_writer(self):
  for key,value in[('csrf','bad'),('company',str(uuid4()))]:
   data=order_payload();data[key]=value;r=self.post(domain.BASE+'/simpan/'+str(ROOT),data)
   self.assertEqual(r.status_code,403 if key=='csrf'else 409);self.assertFalse(self.c.calls)
 def test_source_control_duplicate_and_manual_fulfilment_status_rejected(self):
  pairs=list(order_payload().items());pairs.append(('asal_penawaran',str(uuid4())))
  with self.assertRaises(domain.Invalid):forms.parse(FormData(pairs))
  data=order_payload();data['status']='selesai'
  with self.assertRaises(domain.Invalid):forms.parse(FormData(data))
 def test_skeleton_precedes_active_form_without_manual_status(self):
  r=self.client.get(domain.BASE+'/baru');self.assertEqual(r.status_code,200)
  self.assertLess(r.text.index('id="loading-state"'),r.text.rindex('data-quote-save'));self.assertIn('Simpan Pemesanan',r.text)
  self.assertNotIn('Status setelah disimpan',r.text)
 def test_delete_posts_one_tombstone_not_a_general_ledger_call(self):
  r=self.post(domain.BASE+'/'+str(ROOT)+'/hapus',dict(csrf=CSRF,company=str(ACTIVE[1]),permintaan=str(uuid4()),revisi='1',status='dihapus'))
  self.assertEqual(r.status_code,303);self.assertEqual(self.c.writers()[0][1][3:5],('hapus','dihapus'))
 def test_fulfilment_visible_without_faking_delivery_action(self):
  from app import pemesanan_tampilan as view
  r=order_record();r['fulfilment']={r['snapshot']['isian']['item'][0]['id']:'2'}
  h=view.detail(r,[],CSRF,str(ACTIVE[1]))
  self.assertIn('Sudah dikirim',h);self.assertIn('Sisa',h);self.assertIn('3 kg',h);self.assertNotIn('Buat Pengiriman</a>',h)

if __name__=='__main__':unittest.main()
