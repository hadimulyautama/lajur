"""Manual journal acceptance boundaries; no hosted data or full-suite runner."""
import copy,sys,unittest
from pathlib import Path
from datetime import date
from uuid import uuid4
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
from fastapi.responses import HTMLResponse
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import jurnal_umum as d,jurnal_umum_tampilan as v,jurnal_umum_web as routes,web
def values():
 return dict(tanggal='04-12-2026',nomor='',referensi='Penyesuaian',baris=[
  dict(akun='A',deskripsi='Beban A',debit='60.01',kredit=''),
  dict(akun='B',deskripsi='Beban B',debit='39.99',kredit=''),
  dict(akun='C',deskripsi='Utang',debit='',kredit='100')],
  csrf='fixture',company=str(uuid4()),permintaan=str(uuid4()),revisi='0',aksi='simpan')
class Contract(unittest.TestCase):
 def test_three_lines_exact_minor_units(self):
  p=d.payload(values());self.assertEqual(p['tanggal'],'2026-12-04');self.assertEqual([r['debit'] for r in p['baris']],[6001,3999,0]);self.assertEqual(p['baris'][2]['kredit'],10000)
 def test_unbalanced_rejected_before_writer(self):
  p=values();p['baris'][0]['debit']='60';self.assertRaises(d.Invalid,d.payload,p)
 def test_one_cent_and_maximum_precision(self):
  p=values();p['baris']=p['baris'][::2];p['baris'][0]['debit']='0.01';p['baris'][1]['kredit']='0.01';self.assertEqual(d.payload(p)['baris'][0]['debit'],1)
  p['baris'][0]['debit']='0.001';self.assertRaises(d.Invalid,d.payload,p)
 def test_empty_double_sided_and_negative_rejected(self):
  for debit,credit in [('',''),('1','1'),('-1','0'),('1e2','0')]:
   p=values();p['baris'][0].update(debit=debit,kredit=credit);self.assertRaises(d.Invalid,d.payload,p)
 def test_bad_dates_and_control_characters(self):
  for value in ['31-02-2026','1899-12-31','2026-12-04junk']:
   p=values();p['tanggal']=value;self.assertRaises(d.Invalid,d.payload,p)
  p=values();p['baris'][0]['deskripsi']='x\x00';self.assertRaises(d.Invalid,d.payload,p)
 def test_roundtrip_preserves_values_and_descriptions(self):
  p=d.payload(values());p['tanggal']=date.fromisoformat(p['tanggal']);self.assertEqual(d.payload(d.values_from(p)),d.payload(values()))
 def test_duplicate_control_fields_and_uneven_arrays_rejected(self):
  p=FormData([('company','a'),('company','b'),('akun','A'),('akun','B')]);self.assertRaises(d.Invalid,d.form_values,p)
  p=FormData([('akun','A'),('akun','B'),('debit','1')]);self.assertRaises(d.Invalid,d.form_values,p)
 def test_sidebar_switch_preserves_legacy_route(self):
  import os
  class Identity:
   def __init__(self):self.n=0
   def execute(self,*args):self.n+=1;return self
   def fetchone(self):return ('Perusahaan',) if self.n==1 else (1,)
  with patch.dict(os.environ,{'LAJUR_JURNAL_MANUAL_ENABLED':'1'}),patch.object(web.db,'identitas',return_value=nullcontext(Identity())):
   body=web._page('Jurnal','Isi',('a','b','c')).body.decode()
  self.assertIn('href="/jurnal-umum"',body);self.assertNotIn('>Draf Jurnal</a>',body)
 def test_new_form_single_save_and_escaped_input(self):
  p=values();p['referensi']='<script>bad()</script>';body=v.editor(uuid4(),p,[('A','Akun A',True)])
  self.assertIn('Tambah baris',body);self.assertIn('Simpan',body);self.assertNotIn('Simpan draf',body);self.assertNotIn('<script>bad()',body);self.assertIn('&lt;script&gt;',body);self.assertIn('Tanggal Transaksi',body)
 def test_deleted_or_locked_has_no_edit_action(self):
  root=uuid4();p=d.payload(values());row=dict(p,id=root,akar_id=root,versi=1,aksi='buat',jurnal_id=root,pembalik_id=None)
  body=v.detail(row,[row],'Periode terkunci');self.assertNotIn('/ubah',body);self.assertNotIn('/hapus',body);self.assertIn('Periode terkunci',body)
  row['aksi']='hapus';body=v.detail(row,[row]);self.assertNotIn('/ubah',body);self.assertNotIn('>Hapus</a>',body)
 def test_deletion_confirmation_has_no_implicit_submit_link(self):
  p=values();p['nomor']='JU-1';body=v.editor(uuid4(),p,[],kind='hapus');self.assertIn('Hapus Jurnal',body);self.assertIn('Batal</a>',body);self.assertIn('pembalik',body);self.assertNotIn('data-journal-save',body)
 def test_delete_invalid_amount_renders_422_body_without_exception(self):
  p=values();p['nomor']='JU-1';p['baris'][0]['debit']='abc'
  body=v.editor(uuid4(),p,[],kind='hapus',error='Periksa nilai')
  self.assertIn('Periksa nilai',body);self.assertIn('disabled',body);self.assertNotIn('nan',body)
 def test_unknown_outcome_keeps_key_and_payload_for_read_only_recovery(self):
  p=values();root=uuid4();body=v.editor(root,p,[],uncertain=True,error='Belum pasti')
  self.assertIn('/'+str(root)+'/buat/periksa',body);self.assertIn(p['permintaan'],body);self.assertIn('value="60.01"',body);self.assertIn('Periksa hasil Simpan',body)
  self.assertNotIn('data-journal-save',body);self.assertNotIn('<pre>',body)
 def test_edit_comparison_exposes_prior_accounts_and_date(self):
  p=values();old=d.payload(p);old.update(tanggal=date(2026,1,1),nomor='JU-1')
  body=v.editor(uuid4(),p,[],kind='ubah',before=old);self.assertIn('Baris sebelum perubahan',body);self.assertIn('01-01-2026',body);self.assertIn('Beban A',body)
class Scaffold(unittest.IsolatedAsyncioTestCase):
 async def test_menu_and_form_before_database(self):
  calls=[];active=('a','b','csrf');req=SimpleNamespace(url=SimpleNamespace(path='/jurnal-umum/baru',query=''),cookies={})
  with patch.object(routes,'session',return_value=active),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=active),patch.object(web,'_principal',side_effect=lambda *a,**kw:calls.append(1) or nullcontext()):
   response=routes.new(req);first=await anext(response.body_iterator);self.assertIn('Tanggal',first);self.assertIn('disabled',first);self.assertEqual(calls,[])
if __name__=='__main__':unittest.main()
