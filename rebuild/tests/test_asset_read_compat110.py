"""New caller/HTTP projection delta only. Synthetic read results, NO native PG
or browser claim. Existing financial/return/worker proofs are not rerun here.
"""
from pathlib import Path
import sys,unittest
from copy import deepcopy
from contextlib import nullcontext
from datetime import date
from uuid import UUID
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import aset_projection110 as projection,aset_register as register,aset_register_web as assetweb,aset_otomasi63,web,list_paging
A,B=UUID(int=1),UUID(int=2)
def item(n=10):return dict(id=UUID(int=n),revisi=1,nomor='AST-QA-'+str(n),nama='Aset sintetis',kategori='Peralatan',catatan='',mode='dengan',tanggal_tiba=date(2026,12,13),tanggal_siap=date(2026,12,13),tanggal_mulai=None,acquisition_id=UUID(int=n+100),capitalized=True,recognized_amount=60_000_000,depreciated_amount=0,book_value=60_000_000,book_verified=True,disposed_return=None)
def row(i,**kw):
 b=dict(company=str(B),asset=str(i['id']),version=1,cost=70_000_000,accumulated=1_000_000,book_value=69_000_000,book_verified=True,pending_source_count=0,pending_source_minor='0',work_in_progress_count=0);b.update(kw);return(i['id'],i['acquisition_id'],B,b)
class Result:
 def __init__(self,rows):self.rows=rows
 def __iter__(self):return iter(self.rows)
 def fetchone(self):return self.rows[0]if self.rows else None
class Connection:
 def __init__(self,items,rows=None,present=True):self.items=items;self.rows=[row(i)for i in items]if rows is None else rows;self.calls=[];self.present=present
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q==projection.PRESENT_SQL:return Result([(self.present,)])
  if q==projection.PAGE_SQL:return Result(self.rows)
  if q==register.BOOK_SUMMARY_SQL:return Result([(i['id'],i['acquisition_id'],1,60_000_000,0,True)for i in self.items])
  raise AssertionError('Unexpected query; no DB allowed in caller delta')
class Projection(unittest.TestCase):
 def test_selected_twenty_are_replaced_atomically_using_one_public_statement(self):
  items=[item(n)for n in range(10,30)];c=Connection(items);projection.project(c,items)
  self.assertEqual(len(c.calls),1);self.assertEqual(c.calls[0][1],([i['id']for i in items],))
  self.assertTrue(all(i['recognized_amount']==70_000_000 and i['book_value']==69_000_000 and i['adjustment_revision']==1 for i in items))
  self.assertIn('lajur.snapshot_perolehan_aset62',c.calls[0][0]);self.assertNotIn('simpan_',c.calls[0][0])
 def test_pending_source_including_zero_value_never_reuses_legacy_verified_money(self):
  for amount in ['0','5000000','100000000000000000000']:
   i=item();c=Connection([i],[row(i,book_verified=False,pending_source_count=1,pending_source_minor=amount)]);projection.project(c,[i])
   self.assertIsNone(i['book_value']);self.assertIsNone(i['recognized_amount']);self.assertFalse(i['book_verified']);self.assertIn('rekonsiliasi',projection.label(i))
 def test_foreign_missing_duplicate_or_wrong_math_never_publishes_half_a_page(self):
  for kind in ['foreign','missing','duplicate','math','acquisition','boolean']:
   items=[item(10),item(11)];rows=[row(i)for i in items]
   if kind=='foreign':rows[1][3]['company']=str(UUID(int=999))
   elif kind=='missing':rows.pop()
   elif kind=='duplicate':rows[1]=rows[0]
   elif kind=='math':rows[1][3]['book_value']=0
   elif kind=='acquisition':rows[1]=(rows[1][0],UUID(int=999),*rows[1][2:])
   else:rows[1][3]['cost']=True
   with self.assertRaises(projection.ProjectionUnavailable):projection.project(Connection(items,rows),items)
   self.assertTrue(all(i['book_value']==60_000_000 for i in items))
 def test_unallocated_pin_does_not_probe_or_activate_and_selected_window_is_bounded(self):
  c=Connection([])
  with patch.object(projection.successor,'MODULE',None):
   self.assertFalse(projection.present(c));self.assertEqual(c.calls,[])
  for items in [[item()]*2,[item(n)for n in range(10,111)]]:
   with self.assertRaises(projection.ProjectionUnavailable):projection.project(c,items)
  self.assertEqual(c.calls,[])
 def test_final_build_missing_canonical_reader_is_held_instead_of_falling_back(self):
  c=Connection([],present=False)
  with patch.object(projection.successor,'compiled_contract',return_value=True):
   with self.assertRaises(projection.ProjectionUnavailable):projection.present(c)
class RegisterHTTP(unittest.TestCase):
 def setUp(self):
  self.i=item();self.c=Connection([self.i]);self.active=(A,B,'synthetic')
  def listing(conn,**kw):
   values=[deepcopy(self.i)];register._book_summaries(conn,values);return dict(items=values,more=False,total=1)
  self.patches=[patch.object(web,'_session',return_value=self.active),patch.object(web,'_principal',side_effect=lambda *a,**kw:nullcontext(self.c)),patch.object(web,'_page',side_effect=lambda title,body,active:HTMLResponse('<html><main><h1>'+title+'</h1>'+body+'</main></html>')),patch.object(assetweb.gate,'enabled',return_value=True),patch.object(assetweb.gate,'ready',return_value=True),patch.object(assetweb.ui,'formal',return_value=True),patch.object(assetweb.ui,'bind_verified',return_value=None),patch.object(assetweb.ui,'reset_formal',return_value=None),patch.object(register.release62,'formal',return_value=True),patch.object(register,'_return_projection_available',return_value=False),patch.object(register,'listing',side_effect=listing),patch.object(projection.successor,'compiled_contract',return_value=True),patch.object(aset_otomasi63,'statuses',side_effect=AssertionError('Retired legacy automation status must not represent a revised asset')),patch('psycopg.connect',side_effect=AssertionError('No DB in synthetic HTTP projection'))]
  for p in self.patches:p.start()
  app=FastAPI();app.add_middleware(list_paging.ListPreferences);app.include_router(assetweb.router);self.client=TestClient(app)
 def tearDown(self):
  self.client.close()
  for p in reversed(self.patches):p.stop()
 def test_actual_register_get_uses_projected_value_and_component_label(self):
  r=self.client.get('/aset-tetap');self.assertEqual(r.status_code,200);self.assertIn('690.000',r.text);self.assertNotIn('600.000',r.text);self.assertIn('Jadwal per komponen',r.text)
  self.assertEqual(sum(q==projection.PAGE_SQL for q,_ in self.c.calls),1);self.assertEqual(r.headers['cache-control'],'no-store')
 def test_pending_or_corrupt_response_does_not_stream_old_verified_balance(self):
  self.c.rows=[row(self.i,book_verified=False,pending_source_count=1,pending_source_minor='5000000')]
  r=self.client.get('/aset-tetap');self.assertIn('Perlu rekonsiliasi buku',r.text);self.assertNotIn('600.000',r.text);self.assertIn('Sumber perbaikan perlu direkonsiliasi',r.text)
  self.c.rows=[row(self.i,company=str(UUID(int=999)))];r=self.client.get('/aset-tetap');self.assertIn('Data belum dapat ditampilkan',r.text);self.assertNotIn('600.000',r.text);self.assertNotIn('690.000',r.text)
if __name__=='__main__':unittest.main()
