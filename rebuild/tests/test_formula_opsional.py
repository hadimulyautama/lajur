"""Planned composition and actual production quantities are separate contracts."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import manufaktur as master,manufaktur_tampilan as master_view,konversi_produk as conversion,konversi_tampilan as view
from test_manufaktur import fixture
from test_konversi_produk import seed

class Inputs(HTMLParser):
 def __init__(self):super().__init__();self.inputs=[]
 def handle_starttag(self,tag,attrs):
  if tag=='input':self.inputs.append(dict(attrs))
 def named(self,name):return [x for x in self.inputs if x.get('name')==name]

class OptionalReference(unittest.TestCase):
 def test_master_blank_is_unknown_and_zero_is_an_explicit_different_input(self):
  v=master.form_values(fixture(formula_jumlah='',bahan_jumlah=''))
  raw=master.parameters(v)[3];self.assertIsNone(raw['jumlah_hasil']);self.assertIsNone(raw['bahan'][0]['jumlah'])
  for amount in ('0','-1','0.0000001','NaN'):
   with self.subTest(amount=amount),self.assertRaises(master.Invalid):master.parameters(dict(v,formula_jumlah=amount))
  raw=master.parameters(dict(v,bahan=[dict(v['bahan'][0],jumlah='0')]))[3]
  self.assertEqual(raw['bahan'][0]['jumlah'],'0');self.assertIsNone(raw['jumlah_hasil'])
 def test_new_master_does_not_invent_reference_one(self):
  p=Inputs();p.feed(master_view.recipe_fields({},optional_reference=True))
  field=p.named('formula_jumlah')[0];self.assertEqual(field['value'],'');self.assertNotIn('required',field)
  self.assertEqual(p.named('bahan_jumlah')[0]['value'],'')
 def test_pre_migration_reader_keeps_positive_reference_required(self):
  p=Inputs();p.feed(master_view.recipe_fields({},optional_reference=False))
  self.assertIn('required',p.named('formula_jumlah')[0]);self.assertEqual(p.named('formula_jumlah')[0]['value'],'')
 def test_loading_does_not_diagnose_unknown_database_capability(self):
  html=master_view.recipe_fields({},loading=True,optional_reference=None)
  self.assertIn('Memuat ketentuan takaran rencana',html);self.assertNotIn('versi database ini',html)
 def test_saved_nulls_roundtrip_to_blank_without_changing_raw_payload(self):
  raw=master.parameters(master.form_values(fixture(formula_jumlah='',bahan_jumlah='')))[3]
  saved=master.formula_values(dict(formula=raw));self.assertEqual(saved['formula_jumlah'],'');self.assertEqual(saved['bahan'][0]['jumlah'],'')
  self.assertIsNone(raw['jumlah_hasil']);self.assertIsNone(raw['bahan'][0]['jumlah'])
 def test_actual_output_stays_required_positive_even_with_unknown_plan(self):
  v=seed();v['jumlah_hasil']='6700';v['bahan'][0]['jumlah']='10000'
  args=conversion.parameters(v);self.assertEqual(args[5],'6700');self.assertEqual(args[7][0]['jumlah'],'10000')
  for bad in ('','0','-1','0.0000001'):
   with self.subTest(bad=bad),self.assertRaisesRegex(conversion.Invalid,'Jumlah aktual hasil utama'):
    conversion.parameters(dict(v,jumlah_hasil=bad))
 def test_error_form_keeps_actual_6700_and_every_material_input(self):
  v=seed();v.update(jumlah_hasil='6700',referensi='Hasil proses ini');v['bahan'][0].update(jumlah='10000')
  r=dict(snapshot=dict(produk=dict(sku='PK',nama='Beras PK'),hasil_utama=dict(jumlah=None,satuan='kg')),values=dict(jumlah_hasil='',bahan=[]))
  html=view.editor(uuid4(),v,recipe=r,error='Bahan 2: isi jumlah aktual',preserve_inputs=True)
  p=Inputs();p.feed(html);self.assertEqual(p.named('jumlah_hasil')[0]['value'],'6700');self.assertEqual(p.named('bahan_jumlah')[0]['value'],'10000')
  self.assertIn('Belum ditetapkan',html);self.assertIn('Bahan 2: isi jumlah aktual',html);self.assertIn('Hasil proses ini',html)
 def test_old_numeric_plan_still_visible_without_forcing_actual_to_match(self):
  v=seed();v['jumlah_hasil']='6700'
  r=dict(snapshot=dict(produk=dict(sku='PK',nama='Beras PK'),hasil_utama=dict(jumlah='100',satuan='kg')))
  html=view.editor(uuid4(),v,recipe=r);p=Inputs();p.feed(html)
  self.assertEqual(p.named('jumlah_hasil')[0]['value'],'6700');self.assertIn('hasil rencana 100 kg',html)

if __name__=='__main__':unittest.main()
