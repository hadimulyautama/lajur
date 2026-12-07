"""Purchase VAT input boundaries and roundtrip; SQL owns monetary results."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_barang as domain


def form():
 return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),asal='',gudang=str(uuid4()),pemasok=str(uuid4()),tanggal='07-12-2026',tanggal_faktur='07-12-2026',jatuh_tempo='',nomor_faktur='INV60',akun_utang='2100',referensi='Bukti pemasok',fingerprint='a'*64)
def row(**changes):
 item=dict(produk=str(uuid4()),satuan='kg',jumlah='10',nilai='111000',mode_pajak='termasuk',pajak_id=str(uuid4()),kredit_ppn='masukan');item.update(changes);return item

def parse(rows,**changes):
 head=form();head.update(changes)
 return domain.form_values(FormData([*head.items(),*((k,v)for item in rows for k,v in item.items())]))

class PurchaseVAT60(unittest.TestCase):
 def test_mixed_modes_explicit_credit_and_legacy_canonical_without_defaults(self):
  raw=[row(),row(mode_pajak='belum_termasuk',kredit_ppn='persediaan'),row(mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')]
  parsed=domain.parameters(parse(raw))[-1]
  self.assertEqual(parsed[0]['nilai'],11100000);self.assertEqual(parsed[0]['mode_pajak'],'termasuk')
  self.assertEqual(parsed[1]['kredit_ppn'],'persediaan')
  self.assertEqual(set(parsed[2]),set(domain.ITEM_FIELDS))
 def test_no_credit_treatment_inferred_from_product_or_account(self):
  for value in ('','beban','guess'):
   with self.subTest(value=value),self.assertRaises(domain.IsianTidakValid):domain.parameters(parse([row(kredit_ppn=value)]))
 def test_same_actual_dates_required_only_for_vat_input_and_dates_preserved(self):
  value=parse([row()],tanggal_faktur='06-12-2026')
  with self.assertRaisesRegex(domain.IsianTidakValid,'bertanggal berbeda'):domain.parameters(value)
  self.assertEqual(value['tanggal_faktur'],'06-12-2026');self.assertEqual(value['tanggal'],'07-12-2026')
  legacy=domain.parameters(parse([row(mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')],tanggal_faktur='06-12-2026'))
  self.assertEqual(legacy[4],date(2026,12,6))
 def test_reference_required_without_inventing_tax_invoice_from_supplier_number(self):
  with self.assertRaisesRegex(domain.IsianTidakValid,'referensi/bukti'):domain.parameters(parse([row()],referensi=''))
 def test_tax_controls_are_closed_and_aligned_for_all_twenty_rows(self):
  value=parse([row()for _ in range(20)])
  self.assertEqual(len(value['items']),20);self.assertEqual(len(domain.parameters(value)[-1]),20)
  head=form();item=row();item.pop('pajak_id')
  with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData([*head.items(),*item.items()]))
  for extra in ('ppn','nilai_dasar','bruto','akun_pajak','id_versi','pengguna_id'):
   with self.subTest(extra=extra),self.assertRaises(domain.IsianTidakValid):parse([row()],**{extra:'injected'})
 def test_inclusive_roundtrip_uses_original_input_not_capitalized_cost(self):
  item=dict(produk=str(uuid4()),satuan='kg',jumlah='10',dasar='kg',nilai=10000000,nilai_input=11100000,nilai_dasar=10000000,ppn=1100000,bruto=11100000,mode_pajak='termasuk',pajak_id=str(uuid4()),kredit_ppn='masukan')
  source=dict(id=uuid4(),referensi='Proof',gudang=uuid4(),pemasok=uuid4(),tanggal=date(2026,12,7),tanggal_faktur=date(2026,12,7),jatuh_tempo=None,nomor_faktur='INV60',akun_utang='2100',snapshot={'item':[item]})
  for duplicate,correction in ((True,False),(False,True)):
   result=domain.values_from(source,uuid4(),uuid4(),'csrf',duplicate=duplicate,correction=correction)
   self.assertEqual(result['items'][0]['nilai'],'111000');self.assertEqual(result['items'][0]['pajak_id'],item['pajak_id'])
   self.assertEqual(result['items'][0]['kredit_ppn'],'masukan')
 def test_vat_unavailable_fails_before_financial_rpc(self):
  from unittest.mock import patch
  class Never:
   def execute(self,*args):raise AssertionError('No financial SQL before feature gate')
  value=parse([row()])
  with patch('app.pembelian_ppn60_gate.configured',return_value=False):
   with self.assertRaisesRegex(domain.IsianTidakValid,'belum aktif'):domain.store(Never(),uuid4(),value)

if __name__=='__main__':unittest.main()
