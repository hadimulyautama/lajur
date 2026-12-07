"""Evidence/date separation and no-persistence user entry tests."""
import sys,unittest
from pathlib import Path
from datetime import date
from dataclasses import replace
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).parent))
from penawaran_fixture import *
from app.aset_bukti import Evidence,Dates,validate

class EvidenceContract(unittest.TestCase):
 def setUp(self):
  self.ids=[uuid4()for _ in range(5)];self.today=date(2026,12,7)
  self.e=Evidence(*self.ids[:4],number='BAST-SYNTH',document_digest='a'*64,handed_over=date(2026,2,12),evidence_received=date(2026,2,15),status='diterima_sintetis',reviewer=self.ids[4],control='terverifikasi_skenario',review_reference='Review fixture only')
  self.d=Dates(date(2026,2,10),date(2026,2,20),date(2026,2,12),date(2026,2,16),'dengan',None)
 def report(self,e=None,d=None,**kw):return validate(e or self.e,d or self.d,company=self.ids[0],acquisition=self.ids[1],asset=self.ids[2],supplier=self.ids[3],today=self.today,open_day=lambda d:True,**kw)
 def test_01_separate_dates_no_inferred_start_or_recognition(self):
  r=self.report();self.assertTrue(r['scenario_inputs_complete']);self.assertIsNone(r['recognition_saved']);self.assertIsNone(r['start_saved']);self.assertFalse(r['posting_allowed']);self.assertEqual(r['depreciation_entries'],0)
 def test_02_arrival_does_not_replace_missing_bast_or_unclear_control(self):
  for e in (replace(self.e,status='belum_ada'),replace(self.e,control='belum_jelas'),replace(self.e,document_digest=''),replace(self.e,reviewer=None),replace(self.e,handed_over=None)):
   r=self.report(e=e);self.assertFalse(r['scenario_inputs_complete']);self.assertIsNone(r['recognition_saved']);self.assertEqual(r['depreciation_entries'],0)
 def test_03_wrong_tenant_source_and_dates_rejected(self):
  for e in (replace(self.e,company=uuid4()),replace(self.e,supplier=uuid4()),replace(self.e,evidence_received=date(2026,2,11)),replace(self.e,handed_over=date(2099,1,1))):self.assertTrue(self.report(e=e)['errors'])
 def test_04_no_date_defaults_even_clear_bast(self):
  r=self.report(d=replace(self.d,recognition_input=None));self.assertIsNone(r['recognition_saved']);self.assertFalse(r['scenario_inputs_complete']);self.assertEqual(r['depreciation_status'],'Belum Dimulai')
 def test_05_without_and_future_never_create_entries(self):
  for d in (replace(self.d,mode='tanpa'),replace(self.d,start_input=date(2027,1,1))):
   r=self.report(d=d);self.assertEqual(r['depreciation_entries'],0);self.assertIsNone(r['start_saved'])
  self.assertTrue(self.report(d=replace(self.d,mode='tanpa',start_input=date(2026,3,1)))['errors'])
 def test_06_not_ready_and_start_before_arrival_held(self):
  for d in (replace(self.d,ready=None,start_input=date(2026,2,16)),replace(self.d,start_input=date(2026,1,1))):self.assertTrue(self.report(d=d)['holds'])
 def test_07_closed_period_and_prearrival_invoice_held(self):
  r=validate(self.e,self.d,company=self.ids[0],acquisition=self.ids[1],asset=self.ids[2],supplier=self.ids[3],today=self.today,open_day=lambda d:False);self.assertTrue(r['holds'])
  self.assertTrue(self.report(d=replace(self.d,invoice=date(2026,2,1)))['holds'])

class EvidenceHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect);cls.env=environment_penawaran(cls.connect);cls.env.__enter__();cls.client=TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')
 @classmethod
 def tearDownClass(cls):cls.client.close();cls.env.__exit__(None,None,None);cls.scope.__exit__(None,None,None)
 def values(self):return dict(csrf=CSRF,company=str(TA),nomor_bast='BAST-SYNTH',digest_bast='a'*64,tanggal_bast='12-02-2026',tanggal_terima_bukti='15-02-2026',status_bukti='menunggu_verifikasi',penguasaan='belum_jelas',referensi_review='',tanggal_invoice='12-02-2026',tanggal_pengakuan='',tanggal_mulai='')
 def snapshot(self):
  with self.connect()as c:return{t:c.execute('SELECT to_jsonb(x)FROM lajur.'+t+' x ORDER BY to_jsonb(x)::text').fetchall()for t in ('request_aset_kandidat','aset_register','audit_aset_register','perolehan_nonstok_kandidat','event_nonstok_kandidat','bukti_penerimaan_aset_kandidat','audit_penerimaan_aset_kandidat','jurnal','baris_jurnal')}
 def test_08_real_entry_blank_dates_unknown_bast_no_persistence(self):
  order,_=acquisition(self.connect,arrived=True);url=f'/pembelian-aset/{order}/validasi-bukti';r=self.client.get(url,headers=headers());self.assertEqual(r.status_code,200);self.assertIn('name="tanggal_mulai" value=""',r.text)
  before=self.snapshot();r=self.client.post(url,data=self.values(),headers=headers());self.assertEqual(r.status_code,200);self.assertIn('penguasaan belum terverifikasi',r.text);self.assertIn('Belum Dimulai',r.text);self.assertEqual(self.snapshot(),before)
 def test_09_synthetic_accepted_evidence_and_future_start_still_preview_only(self):
  order,_=acquisition(self.connect,arrived=True);v=self.values()|dict(status_bukti='diterima_sintetis',penguasaan='terverifikasi_skenario',referensi_review='fixture review',tanggal_pengakuan='16-02-2026',tanggal_mulai='01-01-2027')
  before=self.snapshot();r=self.client.post(f'/pembelian-aset/{order}/validasi-bukti',data=v,headers=headers());self.assertEqual(r.status_code,200);self.assertIn('tanpa entri',r.text);self.assertEqual(self.snapshot(),before)
 def test_10_auth_company_tenant_and_financial_request_field(self):
  order,_=acquisition(self.connect);url=f'/pembelian-aset/{order}/validasi-bukti'
  self.assertEqual(self.client.get(url).status_code,401);self.assertEqual(self.client.get(url,headers=headers('b')).status_code,404)
  self.assertEqual(self.client.post(url,data=self.values()|dict(csrf='bad'),headers=headers()).status_code,403)
  self.assertEqual(self.client.post(url,data=self.values()|dict(company=str(TB)),headers=headers()).status_code,409)
  self.assertEqual(self.client.post(url,data=self.values()|dict(permintaan=str(uuid4())),headers=headers()).status_code,422)

if __name__=='__main__':unittest.main(verbosity=2)
