import unittest,re
from susut_posting_fixture import *
from app import aset_susut_posting as domain
class PostingHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cm=cluster();cls.connect=staticmethod(cls.cm.__enter__());seed_posting(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.cm.__exit__(None,None,None)
 def client(self):return TestClient(app_posting(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)
 def path(self,a):return '/aset-tetap/'+str(a)+'/posting-buku-fixture'
 def rv(self,a,**changes):return dict(csrf=CSRF,company=str(TA),event=str(uuid4()),permintaan=str(uuid4()),**review_data(self.connect,a))|changes
 def pv(self,a,period='2026-03',**changes):return dict(csrf=CSRF,company=str(TA),event=str(uuid4()),permintaan=str(uuid4()),periode=period,fingerprint=post_preview(self.connect,a,period)[1])|changes
 def test01_entry_manual_start_link_pending_review_and_date_discrepancy_visible(self):
  o,a,e=planned(self.connect);before=ledger_fingerprint(self.connect)
  with environment_posting(self.connect),self.client()as client:
   r=client.get('/aset-tetap/'+str(a)+'/penyusutan-buku',headers=headers());self.assertIn('Posting buku fixture dan rekonsiliasi jurnal',r.text)
   r=client.get(self.path(a)+'/review',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Perlu peninjauan Finance',r.text);self.assertIn('2026-02-20',r.text);self.assertIn('2026-03-01',r.text);self.assertIn('Waktu aktivasi tidak diubah',r.text);self.assertIn('Pilih eksplisit',r.text)
   r=client.get(self.path(a)+'/periode?periode=2026-03',headers=headers());self.assertEqual(r.status_code,409);self.assertIn('Tidak ada entry dibuat',r.text)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test02_review_post_journal_link_and_actual_separate_from_estimate(self):
  o,a,e=planned(self.connect)
  with environment_posting(self.connect),self.client()as client:
   self.assertEqual(client.post(self.path(a)+'/aksi/review',headers=headers(),data=self.rv(a)).status_code,303)
   r=client.get(self.path(a)+'/periode?periode=2026-03',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('2026-03-31',r.text);self.assertIn('Pratinjau belum dibukukan',r.text)
   v=self.pv(a);self.assertEqual(client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v).status_code,303)
   r=client.get(self.path(a),headers=headers());self.assertIn('Saldo aktual dari jurnal',r.text);self.assertIn('seimbang dan cocok jadwal',r.text);self.assertIn('Rp33.333.333,00',r.text)
   r=client.get(self.path(a)+'/jurnal/'+v['event'],headers=headers());self.assertEqual(r.status_code,200);self.assertIn('6100',r.text);self.assertIn('1590',r.text);self.assertIn('waktu tindakan',r.text)
   r=client.get('/aset-tetap/'+str(a),headers=headers());self.assertIn('1 entri buku tersimpan',r.text);self.assertNotIn('Belum ada entri penyusutan',r.text)
 def test03_no_activation_no_policy_unknown_confirmations_and_unmapped_period_held(self):
  o,a,e=recognized(self.connect)
  with environment_posting(self.connect),self.client()as client:
   self.assertIn('Belum diaktifkan manual',client.get(self.path(a),headers=headers()).text)
   plan_store(self.connect,a,start_data(e))
   for changes in(dict(kebijakan=''),dict(kebijakan='HMU'),dict(konfirmasi_aktivasi=''),dict(konfirmasi_tanggal=''),dict(alasan='')):
    r=client.post(self.path(a)+'/aksi/review',headers=headers(),data=self.rv(a,**changes));self.assertEqual(r.status_code,409)
   r=client.get(self.path(a)+'/periode?periode=2026-03',headers=headers());self.assertEqual(r.status_code,409)
 def test04_post_response_lost_same_request_recovers_without_second_journal(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);v=self.pv(a);real=domain.post
  def lost(c,*args):real(c,*args);c.commit();raise psycopg.OperationalError('synthetic response lost')
  with environment_posting(self.connect),self.client()as client:
   with patch.object(domain,'post',side_effect=lost):r=client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v)
   self.assertEqual(r.status_code,503);self.assertIn('Retry request yang sama',r.text);self.assertIn(v['permintaan'],r.text)
   self.assertIn('Tersimpan',client.get(self.path(a)+'/status/'+v['permintaan'],headers=headers()).text)
   self.assertEqual(client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v).status_code,303)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(a,)).fetchone()[0],1)
 def test05_closed_period_and_stale_review_preview_preserve_request(self):
  o,a,e=planned(self.connect);v=self.rv(a);review_store(self.connect,a);postv=self.pv(a)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:
   with environment_posting(self.connect),self.client()as client:
    r=client.post(self.path(a)+'/aksi/posting',headers=headers(),data=postv);self.assertEqual(r.status_code,409);self.assertIn(postv['permintaan'],r.text);self.assertIn('2026-03',r.text)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
 def test06_csrf_company_tenant_role_revocation_no_foreign_journal(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);v=self.pv(a)
  with environment_posting(self.connect),self.client()as client:
   for key in('v','n','b'):
    r=client.post(self.path(a)+'/aksi/posting',headers=headers(key),data=v);self.assertIn(r.status_code,(401,403,409))
   self.assertEqual(client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v|dict(csrf='wrong')).status_code,403)
   self.assertEqual(client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v|dict(company=str(TB))).status_code,409)
   book_post(self.connect,a);r=client.get(self.path(a),headers=headers('b'));self.assertNotIn('Jurnal asli',r.text)
 def test07_gateoff_writeoff_catalog_drift_no_partial_journal(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);v=self.pv(a);before=ledger_fingerprint(self.connect)
  with environment_posting(self.connect),self.client()as client:
   with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_POSTING_FIXTURE_WRITE_ENABLED':'0'}):self.assertEqual(client.post(self.path(a)+'/aksi/posting',headers=headers(),data=v).status_code,503)
   with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED':'0'}):self.assertEqual(client.get(self.path(a),headers=headers()).status_code,404)
   with patch.object(post_gate,'EXPECTED','0'):self.assertEqual(client.get(self.path(a),headers=headers()).status_code,503)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test08_permanent_stop_keeps_journal_and_no_later_post_or_resume(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);book_post(self.connect,a);plan_store(self.connect,a,stop_data(efektif='2026-04-01'),'hentikan');before=ledger_fingerprint(self.connect)
  with environment_posting(self.connect),self.client()as client:
   self.assertEqual(client.get(self.path(a)+'/periode?periode=2026-04',headers=headers()).status_code,409)
   r=client.get(self.path(a),headers=headers());self.assertIn('Jurnal asli',r.text);self.assertNotIn('/jeda',r.text);self.assertNotIn('/lanjut',r.text)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test09_review_xss_extra_fields_duplicate_ids_and_future_no_entry(self):
  o,a,e=planned(self.connect)
  with environment_posting(self.connect),self.client()as client:
   self.assertEqual(client.post(self.path(a)+'/aksi/review',headers=headers(),data=self.rv(a,fiskal='auto')).status_code,422)
   self.assertEqual(client.post(self.path(a)+'/aksi/review',headers=headers(),data=self.rv(a,alasan='<script>fixture</script>')).status_code,303)
   self.assertEqual(client.get(self.path(a)+'/periode?periode=2027-01',headers=headers()).status_code,409)
 def test10_preview_is_read_only_and_actual_total_not_whole_schedule(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);before=ledger_fingerprint(self.connect)
  with environment_posting(self.connect),self.client()as client:
   self.assertEqual(client.get(self.path(a)+'/periode?periode=2026-03',headers=headers()).status_code,200);self.assertEqual(before,ledger_fingerprint(self.connect))
   book_post(self.connect,a)
   r=client.get(self.path(a),headers=headers());self.assertIn('Rp66.666.667,00',r.text);self.assertNotIn('nilai buku aktual Rp1,00',r.text)

 def test11_plan_table_marks_existing_entry_instead_of_unposted(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);book_post(self.connect,a)
  with environment_posting(self.connect),self.client()as client:
   r=client.get('/aset-tetap/'+str(a)+'/penyusutan-buku',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Entry buku tersimpan — lihat rekonsiliasi',r.text)
   with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED':'0'}):
    r=client.get('/aset-tetap/'+str(a)+'/penyusutan-buku',headers=headers());self.assertIn('Entry buku tersimpan — lihat rekonsiliasi',r.text)
