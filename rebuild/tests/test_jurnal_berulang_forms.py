"""Form/data acceptance independent of a database, renderer, or scheduler."""
import sys,unittest,copy,os,json
from pathlib import Path
from uuid import uuid4,UUID
from datetime import date
from html.parser import HTMLParser
from unittest.mock import patch
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import jurnal_berulang as d,jurnal_berulang_tampilan as v,db
class Tags(HTMLParser):
 def __init__(self,html):super().__init__();self.tags=[];self.feed(html)
 def handle_starttag(self,t,a):self.tags.append((t,dict(a)))
def values():
 return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),revisi='1',mulai='31-01-2026',interval_bulan='1',selesai='31-03-2026',tanpa_akhir='',nomor='JUB-1',referensi='Beban <b>aman</b>',aksi='simpan',baris=[dict(akun='Beban',deskripsi='Alokasi',debit='100',kredit=''),dict(akun='Utang',deskripsi='',debit='',kredit='100')])
class Forms(unittest.TestCase):
 def test_payload_minor_units_reuses_manual_balance_validation(self):
  p=d.payload(values());self.assertEqual(p['baris'][0]['debit'],10000);self.assertEqual(p['selesai'],'2026-03-31')
  x=values();x['baris'][1]['kredit']='99';self.assertRaises(d.Invalid,d.payload,x)
 def test_explicit_without_end_ignores_old_date_with_or_without_JS(self):
  x=values();x['tanpa_akhir']='1';self.assertIsNone(d.payload(x)['selesai'])
  x['selesai']='';self.assertIsNone(d.payload(x)['selesai'])
 def test_reject_duplicate_controls_and_mismatched_line_columns(self):
  pairs=[('csrf','a'),('csrf','b')];self.assertRaises(d.Invalid,d.form_values,FormData(pairs))
  self.assertRaises(d.Invalid,d.form_values,FormData([('akun','a'),('akun','b'),('debit','1')]))
 def test_form_roundtrip_keeps_failed_input_and_key(self):
  x=values();pairs=[(k,z) for k,z in x.items() if k!='baris']
  for r in x['baris']:pairs+=list(r.items())
  y=d.form_values(FormData(pairs));self.assertEqual(y,x)
 def test_locked_interval_one_named_control_and_no_picker_activation(self):
  x=values();row=dict(nomor='JUB-1',referensi='',mulai=date(2026,1,31),interval_bulan=1,selesai=date(2026,3,31),baris=d.payload(x)['baris'])
  state=dict(pernah_dicoba=True,ordinal_berikutnya=2,penanggung_jawab=dict(email='lama@contoh.invalid'),berikutnya='2026-02-28')
  html=v.editor(uuid4(),x,[],kind='ubah',before=row,state=state,operator='baru@contoh.invalid');tags=Tags(html).tags
  self.assertEqual(len([a for t,a in tags if a.get('name')=='interval_bulan']),1)
  self.assertIn('data-repeat-first="2"',html)
  self.assertNotIn('lama@contoh.invalid',html);self.assertIn('baru@contoh.invalid',html)
  self.assertIn('Pelaksana tetap Sistem perusahaan',html);self.assertNotIn('mengambil tanggung jawab',html)
  self.assertIn('readonly',next(a for t,a in tags if a.get('name')=='mulai'))
  self.assertEqual(len([a for t,a in tags if 'data-date-field' in a]),1) # end only
 def test_recovery_preserves_rows_request_and_escapes_references(self):
  x=values();html=v.recovery(uuid4(),x,'ubah');tags=Tags(html).tags
  self.assertIn('Beban &lt;b&gt;aman&lt;/b&gt;',html);self.assertNotIn('<b>aman</b>',html)
  self.assertEqual(len([a for t,a in tags if a.get('name')=='akun']),2)
  self.assertIn(x['permintaan'],html);self.assertIn('/ubah/periksa',html)
 def test_cancel_schedule_does_not_promise_reversal(self):
  html=v.editor(uuid4(),values(),[],kind='hapus')
  self.assertIn('tidak ada saldo yang dibalik',html);self.assertIn('Hapus Jadwal',html)
 def test_password_map_contract_preserved_without_connection(self):
  with patch.dict(os.environ,{'LAJUR_ROLE_PASSWORDS_JSON':json.dumps({'lajur_pilot_a':'synthetic-password'})}):
   self.assertEqual(db.role_password('lajur_pilot_a'),'synthetic-password')
   self.assertRaises(ValueError,db.role_password,'postgres')
   self.assertRaises(ValueError,db.role_password,'lajur_missing')
  with patch.dict(os.environ,{'LAJUR_ROLE_PASSWORDS_JSON':'{"lajur_pilot_a":"x","lajur_pilot_a":"y"}'}):
   self.assertRaises(ValueError,db.role_password,'lajur_pilot_a')

from contextlib import nullcontext
from types import SimpleNamespace
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from app import jurnal_berulang_web as routes
def data_from(x):
 return FormData([(k,z) for k,z in x.items() if k!='baris']+[kv for r in x['baris'] for kv in r.items()])
class Recovery(unittest.TestCase):
 def test_read_only_recovery_exact_receipt_redirect_no_store(self):
  x=values();root=uuid4();active=(uuid4(),UUID(x['company']),'csrf')
  known=dict(akar_id=root,versi=2,aksi='ubah',payload=d.payload(x))
  with patch.object(routes,'session',return_value=active),patch.object(routes.web,'_csrf'),patch.object(routes.web,'_check_company'),patch.object(routes.web,'_principal',return_value=nullcontext(object())),patch.object(routes,'available'),patch.object(d,'receipt',return_value=known),patch.object(d,'store',side_effect=AssertionError('Recovery must not write')):
   result=routes.recover(SimpleNamespace(),root,'ubah',data_from(x))
  self.assertEqual(result.status_code,303);self.assertEqual(result.headers['location'],d.BASE+'/'+str(root))
 def test_recovery_mismatch_rejects_instead_of_adopting_other_payload(self):
  x=values();root=uuid4();active=(uuid4(),UUID(x['company']),'csrf')
  known=dict(akar_id=root,versi=2,aksi='ubah',payload=dict(d.payload(x),referensi='Other'))
  with patch.object(routes,'session',return_value=active),patch.object(routes.web,'_csrf'),patch.object(routes.web,'_check_company'),patch.object(routes.web,'_principal',return_value=nullcontext(object())),patch.object(routes,'available'),patch.object(d,'receipt',return_value=known),patch.object(d,'store',side_effect=AssertionError('Must not write')):
   with self.assertRaises(HTTPException) as ex:routes.recover(SimpleNamespace(),root,'ubah',data_from(x))
  self.assertEqual(ex.exception.status_code,409)
 def test_unknown_not_found_preserves_original_key_without_automatic_retry(self):
  x=values();x['revisi']='0';root=uuid4();active=(uuid4(),UUID(x['company']),'csrf')
  with patch.object(routes,'session',return_value=active),patch.object(routes.web,'_csrf'),patch.object(routes.web,'_check_company'),patch.object(routes.web,'_principal',return_value=nullcontext(object())),patch.object(routes,'available'),patch.object(d,'receipt',return_value=None),patch.object(routes,'choices',return_value=[]),patch.object(routes,'identity_labels',return_value={active[0]:'admin@contoh.invalid'}),patch.object(routes,'response_page',side_effect=lambda title,body,*a,**k:HTMLResponse(body)),patch.object(d,'store',side_effect=AssertionError('Must not write')):
   result=routes.recover(SimpleNamespace(),root,'buat',data_from(x))
  self.assertEqual(result.status_code,200);self.assertIn(x['permintaan'],result.body.decode());self.assertIn('belum tercatat',result.body.decode())
class RecurringScaffold(unittest.IsolatedAsyncioTestCase):
 async def test_form_shell_before_any_account_or_schedule_read(self):
  calls=[];active=(uuid4(),uuid4(),'csrf');req=SimpleNamespace(url=SimpleNamespace(path=d.BASE+'/baru',query=''),cookies={})
  with patch.object(routes,'session',return_value=active),patch.object(routes.web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(routes.web,'_session',return_value=active),patch.object(routes.web,'_principal',side_effect=lambda *a,**kw:calls.append(1) or nullcontext()):
   response=routes.new(req);first=await anext(response.body_iterator)
  self.assertIn('Tanggal mulai',first);self.assertIn('disabled',first);self.assertEqual(calls,[])


class RetryVersionCopy(unittest.TestCase):
 def row_state(self,same):
  ident=uuid4();row=dict(id=ident,akar_id=uuid4(),nomor='JUB1',referensi='',aksi='ubah',versi=2,mulai=date(2026,1,31),interval_bulan=1,selesai=None,baris=d.payload(values())['baris'])
  state=dict(status='aktif',berikutnya='2026-02-28',jumlah_berhasil=1,penanggung_jawab=dict(email='admin@contoh.invalid'),terakhir_gagal=dict(versi_id=str(ident if same else uuid4()),tanggal='2026-02-28',alasan='akun'))
  return row,state
 def test_old_failure_does_not_impose_old_backoff_copy(self):
  row,state=self.row_state(False);html=v.detail(row,state,[],[])
  self.assertIn('Percobaan versi sebelumnya',html);self.assertIn('Versi terbaru menunggu',html);self.assertNotIn('paling cepat lima menit',html)
 def test_current_failure_still_explains_backoff(self):
  row,state=self.row_state(True);html=v.detail(row,state,[],[])
  self.assertIn('paling cepat lima menit',html);self.assertIn('Total per kejadian',html)

if __name__=='__main__':unittest.main()
