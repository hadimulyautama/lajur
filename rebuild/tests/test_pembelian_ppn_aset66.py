"""Typed envelope, legacy fingerprint inputs and exact successor adoption."""
from pathlib import Path
import sys,unittest,copy,hashlib
from uuid import uuid4
from unittest.mock import patch
from types import SimpleNamespace
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_aset65 as d,aset_startup66 as metadata,aset_gate62 as gate,aset_otomasi63 as automation

def values(taxed=False):
 row=dict(id=str(uuid4()),harga='50000000',akun_aset='1301')
 if taxed:row.update(mode_pajak='belum_termasuk',pajak_id=str(uuid4()),kredit_ppn='masukan')
 return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),event=str(uuid4()),asal='',fingerprint='',tanggal='08-12-2026',tanggal_tagihan='08-12-2026',nomor_tagihan='INV',penerimaan=str(uuid4()),akun_utang='2100',akun_dp='1200',bukti='Bukti contoh',items=[row],konfirmasi_ppn='belum_dicatat'if taxed else'')
def form(v):
 return FormData([(k,x)for k,x in v.items()if k!='items']+[(f'item.{n}.{k}',x)for n,row in enumerate(v['items'])for k,x in row.items()])

class Envelope66(unittest.TestCase):
 def test_noVAT_legacy_three_fields_and_new_six_fields_have_identical_payload(self):
  old=values();new=copy.deepcopy(old);new['items'][0].update(mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')
  a=d.finance_data(d.finance_envelope(form(old),'akui'),'akui');b=d.finance_data(d.finance_envelope(form(new),'akui'),'akui')
  self.assertEqual(a,b);self.assertNotIn('konfirmasi_ppn',a);self.assertEqual(set(a['item'][0]),{'id','harga','akun_aset'});self.assertEqual(a['scope_pajak'],'tanpa_ppn_biaya_bunga')
 def test_checkbox_absent_on_noVAT_is_supported_without_new_steps(self):
  raw=form(values());raw=FormData([(k,x)for k,x in raw.multi_items()if k!='konfirmasi_ppn']);self.assertEqual(d.finance_envelope(raw,'akui')['konfirmasi_ppn'],'')
 def test_tax_fields_confirm_and_dates_are_explicit(self):
  v=values(True);p=d.finance_data(d.finance_envelope(form(v),'akui'),'akui');self.assertEqual(p['scope_pajak'],'ppn_aset66');self.assertEqual(p['konfirmasi_ppn'],'belum_dicatat');self.assertEqual(p['item'][0]['harga'],'50000000')
  for key,value in [('konfirmasi_ppn',''),('tanggal_tagihan','07-12-2026')]:
   bad=copy.deepcopy(v);bad[key]=value
   with self.assertRaises(d.documents.Invalid):d.finance_data(bad,'akui')
 def test_modes_treatments_and_hidden_amount_injection_remain_closed(self):
  for key,value in [('kredit_ppn','persediaan'),('kredit_ppn',''),('mode_pajak','infer'),('pajak_id','foreign-not-uuid')]:
   bad=values(True);bad['items'][0][key]=value
   with self.subTest(key=key,value=value),self.assertRaises(d.documents.Invalid):d.finance_data(bad,'akui')
  for field in ['ppn','bruto','nilai_aset','id_versi','akun_pajak','aktor']:
   bad=values(True);raw=form(bad);raw=FormData([*raw.multi_items(),('item.0.'+field,'1')])
   with self.subTest(field=field),self.assertRaises(d.documents.Invalid):d.finance_envelope(raw,'akui')
 def test_noVAT_cannot_silently_discard_tax_choices(self):
  v=values(True);v['items'][0]['mode_pajak']='tanpa_pajak'
  with self.assertRaises(d.documents.Invalid):d.finance_data(v,'akui')
 def test_gate_denies_before_financialRPC(self):
  class Never:
   def execute(self,*a):raise AssertionError('Financial SQL entered')
  with patch.object(d,'tax_ready',return_value=False):
   with self.assertRaises(d.documents.Invalid):d.preview(Never(),uuid4(),values(True),'akui',{'scope_pajak':'ppn_aset66'})
 def test_successor_is_pinned_to_deterministic_SQL(self):
  root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'));import ppn_aset66_source as source
  raw=(root/'migrations'/(metadata.VERSION+'.sql')).read_bytes();self.assertEqual(source.render().encode(),raw);self.assertEqual(hashlib.sha256(raw).hexdigest(),metadata.MIGRATION_SHA);self.assertTrue(metadata.pinned())
 def test_partial66_never_falls_back_to65(self):
  with patch.object(gate.financial,'installed',return_value=False),patch.object(gate.correction,'installed',return_value=False),patch.object(gate.lot,'installed',return_value=False),patch.object(gate.settlements,'installed',return_value=False),patch.object(gate.receiving,'installed',return_value=False),patch.object(gate.goods_purchasing,'installed',return_value=False),patch.object(metadata,'installed',return_value=True),patch.object(metadata,'ready',return_value=False),patch.object(gate.purchasing,'ready')as old:
   self.assertFalse(gate.ready(object()));old.assert_not_called()
 def test_automation_accepts_exact66_but_not_missing_or_unverified_metadata(self):
  with patch.object(gate,'enabled',return_value=True),patch.object(gate,'contract',return_value=metadata),patch.object(metadata,'installed',return_value=True),patch.object(metadata,'ready',return_value=True):self.assertEqual(automation._available(object()),(True,''))
  with patch.object(gate,'enabled',return_value=True),patch.object(gate,'contract',return_value=metadata),patch.object(metadata,'installed',return_value=True),patch.object(metadata,'ready',return_value=False):self.assertFalse(automation._available(object())[0])
  with patch.object(gate,'enabled',return_value=True),patch.object(gate,'contract',return_value=object()):self.assertFalse(automation._available(object())[0])
if __name__=='__main__':unittest.main()
