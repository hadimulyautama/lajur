import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace
from contextlib import nullcontext
from uuid import uuid4
from unittest.mock import patch
import unittest
import psycopg
from app import rekonsiliasi_bank_web as r,rekonsiliasi_bank_tampilan as view,header_navigasi

class Recovery(unittest.TestCase):
 def context(self):
  s=(uuid4(),uuid4(),'session');f=dict(key=uuid4(),revision=3,company=s[1],csrf='csrf',tanggal='2026-12-07',arah='keluar',jumlah='1.000',referensi='<ref>',deskripsi='Nilai tetap',konfirmasi='rekening_koran_bank')
  return s,f,SimpleNamespace(url=SimpleNamespace(path='/kas-bank/1130/rekonsiliasi/manual'),cookies={'lajur_csrf':'csrf'})
 def test_known_invalid_nominal_is_editable_422_preserves_key_and_values(self):
  s,f,request=self.context()
  with patch.object(r,'response_context'),patch.object(r,'principal',return_value=nullcontext(None)),patch.object(r.reader,'read',return_value={'revisi':3}),patch.object(r.web,'_page',side_effect=lambda title,content,s:SimpleNamespace(body=content,status_code=200)):
   result=r.error('1130',s,request,f,failure=ValueError('Isi nominal tanpa pemisah ribuan.'))
  self.assertEqual(result.status_code,422)
  for text in('Isi nominal tanpa pemisah ribuan.','name="jumlah" value="1.000"','name="referensi" value="&lt;ref&gt;"',str(f['key']),'name="tanggal" value="2026-12-07"','Simpan bukti bank'):self.assertIn(text,result.body)
  self.assertNotIn('hasil belum',result.body.lower());self.assertNotIn('data-uncertain',result.body)
  self.assertNotIn('type="hidden" name="jumlah"',result.body)
 def test_ambiguous_transport_keeps_exact_payload_and_navigation_guard(self):
  s,f,request=self.context()
  with patch.object(r,'response_context'),patch.object(r,'principal',return_value=nullcontext(None)),patch.object(r.reader,'read',return_value={'revisi':3}),patch.object(r.web,'_page',side_effect=lambda title,content,s:SimpleNamespace(body=content,status_code=200)):
   result=r.error('1130',s,request,f,failure=psycopg.OperationalError('Synthetic transport unavailable'))
  self.assertEqual(result.status_code,409)
  for text in('data-uncertain="1"','data-engine-recovery','data-nav-outcome','type="hidden" name="jumlah" value="1.000"',str(f['key'])):self.assertIn(text,result.body)
  self.assertNotIn('history.back()',result.body)
 def test_explicit_server_rejection_is_editable_but_key_conflict_has_no_retry(self):
  s,f,request=self.context()
  with patch.object(r,'response_context'),patch.object(r,'principal',return_value=nullcontext(None)),patch.object(r.reader,'read',return_value={'revisi':4}),patch.object(r.web,'_page',side_effect=lambda title,content,s:SimpleNamespace(body=content,status_code=200)):
   failed=r.error('1130',s,request,f,failure=psycopg.errors.lookup('P0003')('Bukti akun berubah. Muat ulang dan periksa pilihan'))
   self.assertEqual(failed.status_code,422);self.assertIn('name="revision" value="4"',failed.body);self.assertIn(str(f['key']),failed.body)
   conflict=r.error('1130',s,request,f,failure=psycopg.errors.lookup('P0003')('Kunci permintaan telah digunakan dengan isi/pengguna berbeda'))
   self.assertEqual(conflict.status_code,409);self.assertNotIn('method="post"',conflict.body);self.assertIn('Periksa hasil',conflict.body)
 def test_delete_recovery_on_inactive_account_does_not_offer_correction(self):
  s,f,request=self.context();request.url.path='/kas-bank/1130/rekonsiliasi/bukti/'+str(uuid4());f.update(bukti_aksi='batal',alasan='',konfirmasi='bukti')
  with patch.object(r,'response_context'),patch.object(r,'principal',return_value=nullcontext(None)),patch.object(r.reader,'read',return_value={'revisi':3,'aktif':False}),patch.object(r.web,'_page',side_effect=lambda title,content,s:SimpleNamespace(body=content,status_code=200)):
   result=r.error('1130',s,request,f,failure=ValueError('Isi alasan penghapusan.'))
  self.assertEqual(result.status_code,422)
  self.assertNotIn('<option value="koreksi"',result.body)
  self.assertIn('Hapus bukti',result.body)
 def test_client_syntax_validation_happens_before_writer(self):
  for values in(('2026-02-30','masuk','1','ref',''),('2026-12-07','unknown','1','ref',''),('2026-12-07','masuk','1',' ','') ,('2026-12-07','masuk','1.000','ref','')):
   with self.assertRaises(ValueError):r.statement_payload('1130',*values)
  self.assertEqual(r.statement_payload('1130','2026-12-07','keluar','1000,50','ref','')['jumlah_minor'],-100050)
 def test_delete_editor_has_delete_specific_fields_and_effect(self):
  s,f,_=self.context();f['bukti_aksi']='batal'
  html=r.proof_editor(s,'csrf',f['key'],3,f)
  self.assertIn('data-proof-replacement hidden',html)
  self.assertIn('tidak membuat bukti pengganti, nomor baru atau jurnal.',html)
  self.assertIn('data-proof-save>Hapus bukti</button>',html)
  self.assertNotIn('<p data-proof-effect>Pengganti memperoleh',html)
 def test_scaffold_is_live_and_side_has_current_marker(self):
  data=dict(akun='1130',nama='Rekening',aktif=False,revisi=0,side='jurnal',status='semua',page=1,size=20,more=False,rows=None)
  html=view.render(data,prototype=False)
  self.assertNotIn('belum tersedia di Beta',html)
  self.assertIn('Memuat bukti',html)
  self.assertNotIn(' · Nonaktif',html)
  self.assertIn('aria-current="page" href="/kas-bank/1130/rekonsiliasi?sisi=jurnal"',html)
  self.assertIn('status|sisi|akun',header_navigasi.SCRIPT)

if __name__=='__main__':unittest.main()
