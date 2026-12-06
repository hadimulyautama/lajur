"""Regression cases for advance form transport and destructive-action meaning."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
import sys,unittest
from uuid import uuid4
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dp_pemesanan_form as forms,dp_pemesanan_tampilan as view,dp_pemesanan as domain

class AdvanceUI(unittest.TestCase):
 def setUp(self):
  self.order=dict(id=uuid4(),nomor='PS-2026-000001',revisi=1,snapshot=dict(total_minor=100000000,pelanggan=dict(nama='Pelanggan contoh')))
  self.values=forms.initial((uuid4(),uuid4()),SimpleNamespace(cookies={'lajur_csrf':'token'}),self.order)
  self.values['raw']=dict(tanggal='2026-12-06',rekening='1131',akun_uang_muka='2301',jumlah='300000',referensi='')
 def record(self,deleted=False):
  return dict(id=uuid4(),nomor='DPJ-2026-000001',revisi=2 if deleted else 1,aksi='hapus'if deleted else'terima',tanggal='2026-12-06',jumlah_minor=0 if deleted else 30000000,
   can_edit=not deleted,snapshot=dict(isian=deepcopy(self.values['raw']),sebelum=dict(jumlah_minor=30000000,total_dp_minor=50000000),sesudah=dict(jumlah_minor=0 if deleted else 30000000,total_dp_minor=20000000 if deleted else 50000000,sisa_minor=80000000, rekening_nama='Bank A',akun_uang_muka_nama='Uang muka pelanggan'),jurnal=[]))
 def test_parse_rejects_duplicate_and_unknown_fields(self):
  pairs=[*( (k,v)for k,v in self.values.items()if k!='raw'),*self.values['raw'].items()]
  self.assertEqual(forms.parse(FormData(pairs))['raw'],self.values['raw'])
  for extra in(('jumlah','1'),('posting','1')):
   with self.subTest(extra=extra),self.assertRaises(domain.Invalid):forms.parse(FormData([*pairs,extra]))
 def test_inline_editor_is_one_form_and_uses_an_unsaved_receipt_id(self):
  self.values['id']=str(uuid4());body=view.section(self.order,{},[],self.values,{})
  class Forms(HTMLParser):
   depth=0;nested=False;editors=0
   def handle_starttag(self,tag,attrs):
    if tag=='form':
     self.nested|=self.depth>0;self.depth+=1;self.editors+=int('data-dp-editor'in dict(attrs))
   def handle_endtag(self,tag):
    if tag=='form':self.depth-=1
  parser=Forms();parser.feed(body);self.assertFalse(parser.nested);self.assertEqual(parser.editors,1)
  self.assertIn('/dp/'+self.values['id']+'/simpan',body)
  self.assertIn('Simpan DP',body);self.assertNotIn('Sisa tagihan',body)
 def test_deleted_receipt_distinguishes_source_amount_and_zero_effective_balance(self):
  body=view.detail(self.order,self.record(True),[])
  self.assertIn('DP efektif',body);self.assertIn('Jumlah DP asal yang dibalik',body)
  self.assertIn('hanya membalik DP asal',body);self.assertNotIn('menggunakan pembalik dan pengganti',body)
  self.assertNotIn('>Ubah DP<',body)
 def test_edit_action_is_discoverable_before_long_posting_evidence(self):
  body=view.detail(self.order,self.record(),[])
  self.assertLess(body.index('>Ubah DP<'),body.index('Dampak versi DP ini'))
 def test_unknown_result_keeps_request_and_input_but_prevents_another_submit(self):
  body=view.editor(self.order,uuid4(),self.values,{},uncertain=True)
  self.assertIn(self.values['permintaan'],body);self.assertIn('value="300000"',body)
  self.assertIn('data-uncertain="1"',body);self.assertIn('<fieldset disabled>',body)
 def test_delete_confirmation_does_not_claim_a_bank_refund(self):
  r=self.record();body=view.confirm_delete(self.order,r,'token',str(uuid4()),str(uuid4()))
  self.assertIn('bukan pengembalian uang',body);self.assertIn('Hapus DP',body)
if __name__=='__main__':unittest.main()
