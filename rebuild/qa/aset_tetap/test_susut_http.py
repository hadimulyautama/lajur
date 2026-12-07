import unittest
from susut_fixture import *
from app import aset_susut_web
class ManualBookHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cm=cluster();cls.connect=staticmethod(cls.cm.__enter__());seed_susut(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.cm.__exit__(None,None,None)
 def path(self,asset):return '/aset-tetap/'+str(asset)+'/penyusutan-buku'
 def client(self):return TestClient(app_susut(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)
 def test01_register_entry_blank_form_no_implicit_defaults(self):
  o,a,e=recognized(self.connect);before=ledger_fingerprint(self.connect)
  with environment_susut(self.connect),self.client()as client:
   r=client.get('/aset-tetap/'+str(a),headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Rencana dan pratinjau penyusutan buku',r.text)
   r=client.get(self.path(a)+'/form/mulai',headers=headers());self.assertEqual(r.status_code,200)
   for name in('mulai','umur_bulan','residu'):self.assertRegex(r.text,'name="'+name+'"[^>]*value=""')
   self.assertIn('Pilih eksplisit',r.text)
   r=client.get(self.path(a),headers=headers());self.assertIn('Belum ditetapkan',r.text);self.assertNotIn('<tbody><tr>',r.text)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test02_manual_start_preview_exact_residual_no_gl_or_legacy_register_mutation(self):
  o,a,e=recognized(self.connect);before=ledger_fingerprint(self.connect)
  with environment_susut(self.connect),self.client()as client:
   self.assertEqual(client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e)).status_code,303)
   r=client.get(self.path(a),headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Pratinjau — belum dibukukan',r.text);self.assertIn('Rp1,00',r.text);self.assertIn('2026-03',r.text)
   r=client.get('/aset-tetap/'+str(a),headers=headers());self.assertIn('2026-03-01',r.text)
  self.assertEqual(before,ledger_fingerprint(self.connect))
  with self.connect(A)as c:self.assertIsNone(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(a,)).fetchone()[0])
 def test03_unsupported_and_blank_inputs_held_keep_original_dates(self):
  o,a,e=recognized(self.connect)
  with environment_susut(self.connect),self.client()as client:
   for changes in(dict(mulai='15-03-2026'),dict(prorata='harian'),dict(metode=''),dict(umur_bulan='0'),dict(residu='100000000'),dict(fiskal='auto')):
    with self.subTest(changes=changes):
     r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e,**changes));self.assertIn(r.status_code,(409,422))
   r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e,mulai='15-03-2026'));self.assertIn('15-03-2026',r.text)
 def test04_auth_csrf_company_tenant_and_no_hidden_foreign_source(self):
  o,a,e=recognized(self.connect)
  with environment_susut(self.connect),self.client()as client:
   for key in('v','n','b'):
    r=client.post(self.path(a)+'/aksi/mulai',headers=headers(key),data=book_form(e));self.assertIn(r.status_code,(401,403,404,409))
   r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e,csrf='wrong'));self.assertEqual(r.status_code,403)
   r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e,company=str(TB)));self.assertEqual(r.status_code,409)
   r=client.get(self.path(a),headers=headers('b'));self.assertIn(r.status_code,(404,409));self.assertNotIn('Aset Sintetis',r.text)
 def test05_writeoff_gateoff_catalog_drift_preserves_input_no_plan(self):
  o,a,e=recognized(self.connect)
  with environment_susut(self.connect),self.client()as client:
   with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_CANDIDATE_WRITE_ENABLED':'0'}):
    r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e));self.assertEqual(r.status_code,503);self.assertIn('01-03-2026',r.text)
   with patch.object(aset_susut_gate,'EXPECTED','0'):self.assertEqual(client.get(self.path(a),headers=headers()).status_code,503)
   with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_CANDIDATE_ENABLED':'0'}):self.assertEqual(client.get(self.path(a),headers=headers()).status_code,404)
 def test06_commit_response_lost_same_request_and_raw_rupiah_preserved(self):
  o,a,e=recognized(self.connect);v=book_form(e);real=aset_susut.store
  def lost(c,*args):real(c,*args);c.commit();raise psycopg.OperationalError('synthetic response loss')
  with environment_susut(self.connect),self.client()as client:
   with patch.object(aset_susut,'store',side_effect=lost):r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=v)
   self.assertEqual(r.status_code,503);self.assertIn('Retry request yang sama',r.text);self.assertIn('value="'+v['permintaan']+'"',r.text);self.assertIn('name="residu" value="1"',r.text)
   self.assertIn('Tersimpan',client.get(self.path(a)+'/status/'+v['permintaan'],headers=headers()).text)
   self.assertEqual(client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=v).status_code,303)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.audit_rencana_susut_kandidat WHERE aset_id=%s',(a,)).fetchone()[0],1)
 def test07_permanent_stop_ui_history_no_resume_and_no_gl(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));before=ledger_fingerprint(self.connect)
  v=dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),**stop_data(efektif='01-05-2026'))
  with environment_susut(self.connect),self.client()as client:
   r=client.get(self.path(a)+'/form/hentikan',headers=headers());self.assertIn('Habis tersusut memerlukan bukti posting aktual',r.text)
   self.assertEqual(client.post(self.path(a)+'/aksi/hentikan',headers=headers(),data=v).status_code,303)
   r=client.get(self.path(a),headers=headers());self.assertIn('Penghentian permanen tercatat',r.text);self.assertNotIn('2026-05</td>',r.text);self.assertNotIn('/form/lanjut',r.text);self.assertNotIn('/form/jeda',r.text)
   for action in('jeda','lanjut'):self.assertEqual(client.get(self.path(a)+'/form/'+action,headers=headers()).status_code,404)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test08_closed_period_preview_visible_save_held_no_shift(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e))
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:
   with environment_susut(self.connect),self.client()as client:
    r=client.get(self.path(a),headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Tertutup/belum tersedia — tidak diposting',r.text)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
 def test09_reversal_or_mode_change_holds_preview_without_rewriting(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));post_event(self.connect,o,'balik',event_data('balik'),source=e)
  with environment_susut(self.connect),self.client()as client:
   r=client.get(self.path(a),headers=headers());self.assertEqual(r.status_code,409);self.assertIn('pengakuan sumber sudah berubah',r.text)
 def test10_duplicate_fields_extra_start_from_receipt_and_xss(self):
  o,a,e=recognized(self.connect)
  with environment_susut(self.connect),self.client()as client:
   r=client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=book_form(e,tanggal_tiba='2026-03-01'));self.assertEqual(r.status_code,422)
   v=book_form(e,alasan='<script>alert(1)</script>');self.assertEqual(client.post(self.path(a)+'/aksi/mulai',headers=headers(),data=v).status_code,303)
   r=client.get(self.path(a),headers=headers());self.assertNotIn('<script>alert(1)</script>',r.text);self.assertIn('&lt;script&gt;',r.text)

 def test11_source_purchase_and_proof_views_use_manual_plan_date(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e))
  with environment_susut(self.connect),self.client()as client:
   for path in('/pembelian-aset/'+str(o),'/pembelian-aset/'+str(o)+'/bukti','/pembelian-aset/'+str(o)+'/bukti/'+str(evidence_id(o))):
    with self.subTest(path=path):
     r=client.get(path,headers=headers());self.assertEqual(r.status_code,200);self.assertIn('2026-03-01',r.text)
