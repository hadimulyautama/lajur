"""Removing a UI reference must preserve immutable historical/replay data."""
from pathlib import Path
import sys,unittest
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import manufaktur_web as page,manufaktur_tampilan as view,produk_persediaan
from test_formula_opsional import Inputs

class ReadOnlyLookup:
 def __init__(self,row):self.row=row;self.calls=[]
 def execute(self,query,args):
  assert query.lstrip().startswith('SELECT') and 'FOR UPDATE' not in query and 'pg_advisory' not in query
  self.calls.append((query,args));return self
 def fetchone(self):return self.row

class RemoveReference(unittest.TestCase):
 def setUp(self):self.active=(uuid4(),uuid4(),'session');self.ident=uuid4()
 def test_new_master_is_unknown_without_reading_or_trusting_browser_value(self):
  c=ReadOnlyLookup(None);raw={'jumlah_hasil':'999','bahan':[]}
  result=page.preserve_output_quantity(c,self.active,self.ident,0,raw,None)
  self.assertIsNone(result['jumlah_hasil']);self.assertEqual(c.calls,[]);self.assertEqual(raw['jumlah_hasil'],'999')
 def test_edit_preserves_requested_immutable_version_in_own_company(self):
  c=ReadOnlyLookup(('1250',));result=page.preserve_output_quantity(c,self.active,self.ident,3,{'jumlah_hasil':None},None)
  self.assertEqual(result['jumlah_hasil'],'1250');self.assertEqual(c.calls[0][1],(self.active[1],self.ident,3))
  self.assertIn('audit_produk_manufaktur',c.calls[0][0]);self.assertIn('perusahaan_id=%s',c.calls[0][0])
 def test_unknown_legacy_reference_remains_unknown(self):
  self.assertIsNone(page.preserve_output_quantity(ReadOnlyLookup((None,)),self.active,self.ident,2,{},None)['jumlah_hasil'])
 def test_missing_or_foreign_revision_is_a_conflict_without_a_fallback(self):
  with self.assertRaises(produk_persediaan.Conflict):page.preserve_output_quantity(ReadOnlyLookup(None),self.active,self.ident,4,{},None)
 def test_known_replay_uses_receipt_including_original_create_not_current_master(self):
  for base in (0,2):
   c=ReadOnlyLookup(('9999',));result=page.preserve_output_quantity(c,self.active,self.ident,base,{},(self.active[0],self.ident,'1'))
   self.assertEqual(result['jumlah_hasil'],'1');self.assertEqual(c.calls,[])
 def test_known_null_replay_does_not_invent_a_reference(self):
  c=ReadOnlyLookup(('9999',));self.assertIsNone(page.preserve_output_quantity(c,self.active,self.ident,0,{},(self.active[0],self.ident,None))['jumlah_hasil']);self.assertEqual(c.calls,[])
 def test_foreign_actor_or_product_receipt_cannot_be_reused(self):
  for receipt in ((uuid4(),self.ident,'1'),(self.active[0],uuid4(),'1')):
   with self.subTest(receipt=receipt),self.assertRaises(produk_persediaan.Conflict):page.preserve_output_quantity(ReadOnlyLookup(None),self.active,self.ident,0,{},receipt)
 def test_edit_form_and_unknown_response_summary_do_not_leak_hidden_reference(self):
  values={'formula_jumlah':'123456789','formula_satuan':'kg','bahan':[]}
  for html in (view.recipe_fields(values),view.submitted_summary(values)):
   p=Inputs();p.feed(html);self.assertEqual(p.named('formula_jumlah'),[]);self.assertNotIn('123456789',html)
   self.assertNotIn('Hasil utama rencana',html);self.assertIn('Satuan hasil',html)
 def test_listing_uses_unit_without_output_reference(self):
  html=page.listing('','aktif',1,[(self.ident,'PK','Beras PK',True,3,'kg')])
  self.assertIn('Satuan hasil',html);self.assertNotIn('Hasil utama rencana',html)

if __name__=='__main__':unittest.main()
