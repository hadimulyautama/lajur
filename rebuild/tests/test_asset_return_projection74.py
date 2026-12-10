"""Read-only disposition proof; old recognition/depreciation remain historical."""
from copy import deepcopy
from datetime import date
from pathlib import Path
import sys,unittest
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_register as register,aset_susut_posting as posting

class Connection:
 def __init__(self,book,returned):self.book=book;self.returned=returned;self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q==register.BOOK_SUMMARY_SQL:return iter(self.book)
  if q==register.RETURN_SUMMARY_SQL:return iter(self.returned)
  raise AssertionError('Unexpected SQL')

class ReturnProjection(unittest.TestCase):
 def source(self,*,depreciated=3000,valid=True):
  asset,acquisition,ret,version=[uuid4()for _ in range(4)]
  item={'id':asset,'mode':'dengan','tanggal_tiba':date(2026,1,1),'tanggal_siap':date(2026,1,1)}
  book=(asset,acquisition,1,10000,depreciated,valid)
  returned=(asset,acquisition,ret,'RT-2026-000001',version,1,date(2026,12,10),10000,depreciated,10000-depreciated,depreciated,1100)
  return item,book,returned
 def summary(self,item,book,rows):
  c=Connection([book],rows)
  with patch.object(register.release62,'formal',return_value=True),patch.object(register,'_return_projection_available',return_value=True):register._book_summaries(c,[item])
  return c
 def test_actual_return_zeroes_active_book_without_erasing_history(self):
  item,book,row=self.source();c=self.summary(item,book,[row])
  self.assertEqual(item['recognized_amount'],10000);self.assertEqual(item['depreciated_amount'],3000)
  self.assertEqual(item['book_value'],0);self.assertTrue(item['book_verified'])
  self.assertEqual(item['disposed_return']['carrying'],7000);self.assertEqual(register.status(item)[0],'Diretur')
  self.assertEqual(len(c.calls),2);self.assertEqual(c.calls[0][1],([item['id']],)*3);self.assertEqual(c.calls[1][1],([item['id']],))
 def test_fully_depreciated_return_is_valid_with_zero_carrying(self):
  item,book,row=self.source(depreciated=10000);self.summary(item,book,[row]);self.assertTrue(item['book_verified']);self.assertEqual(item['disposed_return']['carrying'],0)
 def test_deleted_return_restores_original_verified_book_projection(self):
  item,book,_=self.source();self.summary(item,book,[]);self.assertEqual(item['book_value'],7000);self.assertIsNone(item['disposed_return'])
 def test_duplicates_wrong_acquisition_or_amount_never_fabricate_zero(self):
  for change in ('duplicate','acquisition','cost','accum','carrying','negative_gain','vat','unverified_book'):
   with self.subTest(change=change):
    item,book,row=self.source(valid=change!='unverified_book');row=list(row)
    if change=='acquisition':row[1]=uuid4()
    if change=='cost':row[7]+=1
    if change=='accum':row[8]+=1
    if change=='carrying':row[9]+=1
    if change=='negative_gain':row[10]=-1
    if change=='vat':row[11]=-1
    self.summary(item,book,[row,row]if change=='duplicate'else[row]);self.assertFalse(item['book_verified']);self.assertIsNone(item['book_value']);self.assertIsNone(item['disposed_return']);self.assertIn('ditahan',item['book_hold'])
 def test_planned_reconciliation_keeps_actual_depreciation_and_uses_disposition(self):
  item,book,row=self.source();self.summary(item,book,[row]);r={'state':{'plan':{'basis':10000}},'actual':{'total':3000},'clean':True,'gl_total':3000,'held':None};posting._reconcile_return_book(r,item)
  self.assertTrue(r['clean']);self.assertEqual(r['nilai_buku_aktual'],0);self.assertEqual(r['actual']['total'],3000);self.assertEqual(r['gl_total'],3000)
 def test_unmatched_depreciation_or_basis_holds_reconciliation(self):
  item,book,row=self.source();self.summary(item,book,[row])
  for basis,amount in[(9999,3000),(10000,2999)]:
   r={'state':{'plan':{'basis':basis}},'actual':{'total':amount},'clean':True,'gl_total':amount,'held':None};posting._reconcile_return_book(r,item);self.assertFalse(r['clean']);self.assertIsNone(r['nilai_buku_aktual']);self.assertIsNone(r['gl_total'])

class ProjectionPresence(unittest.TestCase):
 def test_old_schema_does_not_attempt_new_relation(self):
  from app import financial_startup74
  c=Connection([],[])
  with patch.object(financial_startup74,'present',return_value=False):self.assertFalse(register._return_projection_available(c))
  self.assertEqual(c.calls,[])
 def test_partial_successor_never_falls_back_to_original_value(self):
  from app import financial_startup74
  class C:
   def execute(self,q):return type('Cursor',(),{'fetchone':lambda self:(False,)})()
  with patch.object(financial_startup74,'present',return_value=True):
   with self.assertRaisesRegex(ValueError,'ditahan'):register._return_projection_available(C())
 def test_return_label_does_not_invent_depreciation_stop(self):
  for mode in ['tanpa','belum_ditentukan','dengan']:
   self.assertEqual(register.status({'mode':mode,'disposed_return':{'id':uuid4()}}),('Diretur','Aset telah diretur'))
 def test_ready_filter_excludes_returned_assets_without_erasing_dates(self):
  sql,args=register._listing_filter('Mesin','siap',True)
  self.assertIn('tanggal_siap IS NOT NULL',sql);self.assertIn("IN('semua','diretur')OR NOT(EXISTS",sql)
  self.assertEqual(args,('Mesin',)+('siap',)*6)
  old,_=register._listing_filter('','diretur',False);self.assertNotIn('lajur.retur_aset_efektif74',old)

if __name__=='__main__':unittest.main()
