"""Read-only presentation parity and original tax form envelope, no DB mock writer."""
from pathlib import Path
import sys,unittest
from datetime import date
from decimal import Decimal,localcontext,ROUND_UP
from html.parser import HTMLParser
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pajak,pajak_tampilan as view,pajak_web as ui
class Form(HTMLParser):
 def __init__(self,raw):super().__init__();self.fields=[];self.forms=[];self.feed(raw)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='form':self.forms.append(a)
  if tag in ('input','select')and'name'in a:self.fields.append(a)
class Presentation(unittest.TestCase):
 def test_nominal_and_factor_display_does_not_change_inputs(self):
  a=(Decimal('12'),'nilai_lain',11,12);self.assertEqual(view.effective(*a),'11%');self.assertEqual(a,(Decimal('12'),'nilai_lain',11,12))
 def test_zero_is_explicit_and_missing_is_not_zero(self):
  self.assertEqual(view.effective(Decimal(0),'umum',1,1),'0%')
  self.assertEqual(view.effective(None,'umum',1,1),'Belum dapat dihitung')
 def test_nonterminating_rate_is_marked_approximate(self):self.assertEqual(view.effective(Decimal('5.125001'),'nilai_lain',2,3),'≈3,416667%')
 def test_six_decimal_ties_are_only_display_rounding(self):
  self.assertEqual(view.effective(Decimal('0.000001'),'nilai_lain',1,2),'≈0%')
  self.assertEqual(view.effective(Decimal('0.000003'),'nilai_lain',1,2),'≈0,000002%')
 def test_display_independent_of_ambient_decimal_context(self):
  with localcontext()as c:c.rounding=ROUND_UP;self.assertEqual(view.effective(Decimal('0.000001'),'nilai_lain',1,2),'≈0%')
 def test_reference_only_and_invalid_factors_do_not_invent_rate(self):
  for args in [(12,'khusus',None,None),(12,'belum_ditetapkan',None,None),(12,'umum',1,0)]:self.assertEqual(view.effective(*args),'Belum dapat dihitung')
 def test_new_form_preserves_canonical_post_fields_and_no_tax_defaults(self):
  ids=[UUID(int=n)for n in range(1,5)];html=ui.version_editor((ids[0],ids[1],''),'csrf',ids[2],ids[3],0,{})
  form=Form(html);self.assertEqual(len(form.forms),1);self.assertEqual(form.forms[0]['action'],f'/pajak/{ids[2]}/versi')
  self.assertEqual({a['name']for a in form.fields},set(pajak.KOLOM)|{'csrf','company','revisi','versi_id'})
  self.assertEqual(len(form.fields),len({a['name']for a in form.fields}))
  for name in ('tarif','akun','pembilang','penyebut'):self.assertEqual(next(a for a in form.fields if a['name']==name).get('value'),'')
 def test_retained_error_preserves_exact_rate_ratio_and_unchecked_replacement(self):
  ids=[UUID(int=n)for n in range(1,5)];values=dict(kode='UJI',nama='<Nama & sintetis>',arah='beli',mulai='2026-12-01',tarif='5,125001',metode='nilai_lain',pembilang='02',penyebut='03',akun='1291')
  before=values.copy();html=ui.version_editor((ids[0],ids[1],''),'csrf',ids[2],ids[3],1,values,open_start=date(2026,1,1),error='Periksa tanggal')
  parsed=Form(html);self.assertEqual(values,before)
  for key in ('tarif','pembilang','penyebut','akun','mulai'):self.assertEqual(next(a for a in parsed.fields if a['name']==key)['value'],values[key])
  self.assertNotIn('checked',next(a for a in parsed.fields if a['name']=='gantikan_terbuka'));self.assertNotIn('<Nama & sintetis>',html)
 def test_latest_future_version_is_labelled_not_currently_effective(self):
  html=ui.listing('','','aktif',1,[(UUID(int=1),'SYN','<Nama>', 'beli',True,date(2028,1,1),'terutang','nilai_lain',Decimal(12),11,12,'1291',None,'PPN Masukan <contoh>')])
  self.assertIn('Versi terbaru mulai',html);self.assertIn('01-01-2028',html);self.assertNotIn('<Nama>',html);self.assertIn('Belum didukung Biaya / Tagihan Pembelian',html)
  self.assertIn('1291 · PPN Masukan &lt;contoh&gt;',html)
 def test_missing_account_does_not_invent_a_transaction_prohibition(self):
  html=ui.listing('','','aktif',1,[(UUID(int=1),'SYN','Nama','jual',True,date(2026,1,1),'terutang','umum',Decimal(12),1,1,None,None,'')])
  self.assertIn('Belum dipetakan',html);self.assertIn('Akun PPN belum dipetakan',html);self.assertNotIn('Belum siap dipakai pada transaksi',html)
if __name__=='__main__':unittest.main()
