"""Recipient-only UI lookup contract: bounded choices and unchanged transport."""
from contextlib import nullcontext,ExitStack
from pathlib import Path
import sys,unittest
from unittest.mock import patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import dokumen_biaya_draf_web as route,dokumen_biaya_penerima as read,dokumen_biaya_form as form,dokumen_biaya_gate as gate,web
A,C,B=UUID(int=1),UUID(int=2),UUID(int=3)
class Cursor:
 def __init__(self,data):self.data=data
 def fetchall(self):return self.data
 def fetchone(self):return self.data
class Conn:
 def __init__(self):self.calls=[]
 def execute(self,q,args):
  self.calls.append((q,args))
  return Cursor([(str(UUID(int=i)),f'Nama {i:03}')for i in range(20,41)])if'LIMIT 21'in q else Cursor((str(UUID(int=99)),'Pilihan tersimpan'))
class RecipientLookupTests(unittest.TestCase):
 def test_twenty_results_and_retained_choice_have_separate_slots(self):
  c=Conn();page=read.page(c,C,'nama',2,str(UUID(int=99)))
  self.assertEqual(len(page['items']),20);self.assertTrue(page['more']);self.assertEqual(page['page'],2)
  self.assertEqual(page['items'][-1]['value'],str(UUID(int=39)));self.assertEqual(page['selected_extra']['value'],str(UUID(int=99)))
  self.assertEqual(c.calls[0][1],(C,'nama',20));self.assertIn('ORDER BY lower(nama),id',c.calls[0][0]);self.assertNotIn('pemasok',c.calls[0][0])
 def test_query_text_is_bound_as_data_not_interpolated(self):
  c=Conn();read.page(c,C,"x' OR true --",1);self.assertNotIn("x' OR true",c.calls[0][0]);self.assertEqual(c.calls[0][1][1],"x' OR true --")
 def test_invalid_filters_do_not_execute_query(self):
  for kwargs in(dict(q='x'*101),dict(q='\x00'),dict(number=0),dict(number=10001),dict(number=True),dict(selected='not-a-uuid')):
   c=Conn()
   with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):read.page(c,C,**kwargs)
   self.assertFalse(c.calls)
 def request(self,query='',*,enabled=True,ready=True,sessions=None):
  app=FastAPI();app.include_router(route.router);c=Conn()
  with ExitStack()as s:
   s.enter_context(patch.object(web,'_session',side_effect=sessions or (lambda r:(A,C,'synthetic'))))
   s.enter_context(patch.object(web,'_principal',side_effect=lambda *a,**k:nullcontext(c)))
   s.enter_context(patch.object(gate,'enabled',return_value=enabled));s.enter_context(patch.object(gate,'ready',return_value=ready))
   return TestClient(app).get('/biaya/dokumen/pilihan-penerima?company='+str(C)+query),c
 def test_real_route_precedes_uuid_and_rechecks_response_context(self):
  r,c=self.request('&q=nama&page=2');self.assertEqual(r.status_code,200);self.assertEqual(len(r.json()['items']),20);self.assertEqual(r.headers['cache-control'],'no-store')
 def test_company_mismatch_or_switch_does_not_publish(self):
  r,c=self.request(sessions=lambda r:(A,B,'synthetic'));self.assertEqual(r.status_code,409);self.assertFalse(c.calls)
  answers=iter([(A,C,'s'),(A,B,'s')]);r,c=self.request(sessions=lambda r:next(answers));self.assertEqual(r.status_code,409)
 def test_feature_readiness_and_bad_query_fail_closed(self):
  for kwargs,status in[(dict(enabled=False),404),(dict(ready=False),503),(dict(query='&page=0'),422),(dict(query='&selected=wrong'),422)]:
   r,c=self.request(**kwargs);self.assertEqual(r.status_code,status)
 def test_only_recipient_select_has_one_unchanged_named_transport(self):
  html=form._select('item[2][penerima]','Penerima item','',[]);self.assertIn('data-expense-recipient',html);self.assertIn('Ketik nama penerima untuk mencari.',html);self.assertEqual(html.count('name="item[2][penerima]"'),1)
  self.assertNotIn('data-expense-recipient',form._select('item[2][akun_beban]','Akun beban','',[]))
if __name__=='__main__':unittest.main()
