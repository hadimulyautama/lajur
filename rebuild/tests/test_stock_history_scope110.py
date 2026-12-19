"""Owner delta for EXISTING choice endpoint. Real in-process HTTP, synthetic
session/reader, no DB or listener. Does not integrate or test Tim Dua's UI patch.
"""
import sys,unittest
from pathlib import Path
from uuid import UUID
from contextlib import nullcontext
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from app import saldo_awal_web as stock,saldo_awal as domain,web
A,B,P,OTHER=(UUID(int=n)for n in range(1,5))
class HistoryScope(unittest.TestCase):
 def setUp(self):
  self.patches=[patch.object(stock.persediaan_gate,'enabled',return_value=True),patch.object(web,'_session',return_value=(A,B,'synthetic')),patch.object(web,'_principal',side_effect=lambda *a,**k:nullcontext(object())),patch.object(stock,'available',return_value=True),patch('psycopg.connect',side_effect=AssertionError('No DB in HTTP scope delta'))]
  for p in self.patches:p.start()
  app=FastAPI();app.include_router(stock.router);self.client=TestClient(app)
 def tearDown(self):
  self.client.close()
  for p in reversed(self.patches):p.stop()
 def get(self,**p):return self.client.get('/persediaan/saldo-awal/pilihan',params=dict(jenis='barang',company=str(B),**p))
 def test_history_scope_reaches_existing_reader_for_archived_product_on_page_two(self):
  def choices(c,kind,q,selected,page,**kw):
   self.assertEqual((kind,q,selected,page),('barang','SKU-ARSIP',None,2));self.assertEqual(kw,dict(bounded=True,include_archived=True))
   return dict(items=[dict(value=str(P),label='SKU-ARSIP · Barang diarsipkan')],page=page,more=False)
  with patch.object(domain,'choices',side_effect=choices)as lookup:r=self.get(q='SKU-ARSIP',page=2,scope='inventory_history')
  self.assertEqual(r.status_code,200);self.assertEqual(r.json()['scope'],'inventory_history');self.assertEqual(r.json()['items'][0]['value'],str(P));self.assertEqual(lookup.call_count,1);self.assertEqual(r.headers['cache-control'],'no-store')
 def test_default_stays_active_only_and_invalid_scope_never_reaches_reader(self):
  with patch.object(domain,'choices',return_value=dict(items=[],page=1,more=False))as lookup:
   r=self.get();self.assertEqual(r.status_code,200);self.assertNotIn('scope',r.json());self.assertFalse(lookup.call_args.kwargs['include_archived']);lookup.reset_mock()
   for params in [dict(scope='all'),dict(scope='inventory_history',jenis='ekuitas')]:
    p=dict(jenis='barang',company=str(B));p.update(params);r=self.client.get('/persediaan/saldo-awal/pilihan',params=p);self.assertEqual(r.status_code,422)
   r=self.client.get('/persediaan/saldo-awal/pilihan',params=[('jenis','barang'),('company',str(B)),('scope',''),('scope','inventory_history')]);self.assertEqual(r.status_code,422);lookup.assert_not_called()
 def test_foreign_company_and_revoked_session_do_not_reach_lookup(self):
  with patch.object(domain,'choices')as lookup:
   r=self.client.get('/persediaan/saldo-awal/pilihan',params=dict(jenis='barang',company=str(OTHER),scope='inventory_history'));self.assertEqual(r.status_code,409)
   with patch.object(web,'_session',side_effect=HTTPException(403,'Akses dicabut')):r=self.get(scope='inventory_history')
   self.assertEqual(r.status_code,403);lookup.assert_not_called()
 def test_context_change_after_lookup_does_not_publish_archived_data(self):
  with patch.object(domain,'choices',return_value=dict(items=[dict(value=str(P),label='Tidak boleh terbit')],page=1,more=False)),patch.object(web,'_session',side_effect=[(A,B,'synthetic'),(A,OTHER,'synthetic')]):r=self.get(scope='inventory_history')
  self.assertEqual(r.status_code,409);self.assertNotIn('Tidak boleh terbit',r.text)
if __name__=='__main__':unittest.main()
