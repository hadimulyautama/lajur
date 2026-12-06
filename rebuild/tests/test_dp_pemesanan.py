"""Advance boundary: exact minor units and no hidden VAT erasure/coercion."""
from pathlib import Path
import sys,unittest
from copy import deepcopy
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dp_pemesanan as d

def raw():return dict(tanggal='06-12-2026',rekening='BANK-A',akun_uang_muka='UM-PELANGGAN',jumlah='300000',referensi='DP tahap pertama')
def order():return dict(snapshot=dict(isian=dict(harga_termasuk_pajak=False,item=[dict(versi_ppn='')]),item=[dict(pajak=None)],ppn_minor=0))
class AdvanceContract(unittest.TestCase):
 def test_normalization_is_exact_and_keeps_customer_reference(self):
  r=d.normalize_input(raw());self.assertEqual(r['tanggal'],'2026-12-06');self.assertEqual(r['referensi'],'DP tahap pertama');self.assertEqual(d.amount_minor(r['jumlah']),30000000)
 def test_minor_units_never_use_float_or_round_subcent(self):
  self.assertEqual(d.amount_minor('0.01'),1);self.assertEqual(d.amount_minor('1000.50'),100050);self.assertEqual(d.amount_input(100050),'1000.5')
  for x in('0','-1','0.005','1e3','1,000','NaN',float('inf'),1,Decimal('1')):
   with self.subTest(x=x),self.assertRaises(d.Invalid):d.amount_minor(x)
 def test_reject_unknown_missing_or_total_fields(self):
  for change in[{'total':'9'},{'pelanggan':'someone'},{'ppn':'tanpa'}]:
   with self.assertRaises(d.Invalid):d.normalize_input({**raw(),**change})
  r=raw();del r['rekening']
  with self.assertRaises(d.Invalid):d.normalize_input(r)
 def test_accounts_and_reference_are_bounded_not_inferred_by_name(self):
  r=raw();r['akun_uang_muka']=''
  with self.assertRaises(d.Invalid):d.normalize_input(r)
  r=raw();r['referensi']='x'*161
  with self.assertRaises(d.Invalid):d.normalize_input(r)
 def test_no_tax_snapshot_is_distinct_from_zero_tax_amount(self):
  o=order();self.assertFalse(d.tax_blocked(o))
  for tax in[{},dict(tarif='0'),dict(perlakuan='dibebaskan'),dict(pajak=0)]:
   x=deepcopy(o);x['snapshot']['item'][0]['pajak']=tax;self.assertTrue(d.tax_blocked(x))
 def test_any_line_tax_instruction_blocks_whole_order_without_mutating_it(self):
  o=order();o['snapshot']['isian']['item'].append(dict(versi_ppn='version-zero-rate'));o['snapshot']['item'].append(dict(pajak=None));before=deepcopy(o)
  self.assertTrue(d.tax_blocked(o));self.assertEqual(o,before)
 def test_missing_or_inconsistent_tax_evidence_fails_closed(self):
  for value in[{},dict(snapshot={}),dict(snapshot=dict(isian={})),dict(snapshot=dict(isian=dict(harga_termasuk_pajak=False,item=[]),item=[],ppn_minor=0))]:self.assertTrue(d.tax_blocked(value))
  o=order();o['snapshot']['isian']['harga_termasuk_pajak']=True;self.assertTrue(d.tax_blocked(o))
 def test_minor_input_rejects_bool_float_and_fractional_minor(self):
  for x in[True,1.0,Decimal('1.5'),-1,d.MAX_MINOR+1]:
   with self.subTest(x=x),self.assertRaises(d.Invalid):d.amount_input(x)
if __name__=='__main__':unittest.main()
