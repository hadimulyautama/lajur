import unittest,concurrent.futures
from susut_koreksi_fixture import *
class Reversal(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cm=cluster();cls.connect=staticmethod(cls.cm.__enter__());seed_correction(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.cm.__exit__(None,None,None)
 def source(self,role=A,count=1):
  o,a,e=planned(self.connect,role);review_store(self.connect,a,role);ids=[book_post(self.connect,a,m,role)[0]for m in('2026-03','2026-04','2026-05')[:count]];return o,a,e,ids
 def result(self,a,role=A):
  with self.connect(role)as c:return posting.reconciliation(c,a)
 def test01_full_reverse_exact_mirror_original_immutable_net_zero(self):
  o,a,e,ids=self.source();original=self.result(a)['journals'][0];reverse(self.connect,a,ids[0]);r=self.result(a)
  self.assertTrue(r['clean']);self.assertTrue(r['needs_plan_review']);self.assertEqual(r['actual']['total'],0);self.assertEqual(r['nilai_buku_aktual'],10000000000);self.assertEqual(r['journals'][0],original)
 def test02_latest_active_first_tail_to_zero(self):
  o,a,e,ids=self.source(count=3)
  with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0])
  for ident in reversed(ids):reverse(self.connect,a,ident)
  r=self.result(a);self.assertEqual(r['actual']['total'],0);self.assertEqual(len(r['corrections']),3);self.assertTrue(r['clean'])
 def test03_retry_and_duplicate_business_once(self):
  o,a,e,ids=self.source();event,key,fp=reverse(self.connect,a,ids[0]);before=ledger_fingerprint(self.connect)
  self.assertEqual(reverse(self.connect,a,ids[0],event=event,key=key,fp=fp)[0],event)
  with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0],fp=fp)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test04_concurrent_same_and_different_request(self):
  for same in(True,False):
   o,a,e,ids=self.source();fp=reverse_preview(self.connect,a,ids[0])[1];pair=(uuid4(),uuid4())
   def run(_):
    event,key=pair if same else(uuid4(),uuid4())
    try:return reverse(self.connect,a,ids[0],event=event,key=key,fp=fp)[0]
    except psycopg.Error:return None
   with concurrent.futures.ThreadPoolExecutor(2)as pool:r=list(pool.map(run,range(2)))
   self.assertEqual(len(self.result(a)['corrections']),1)
   if same:self.assertEqual(r[0],r[1])
   else:self.assertEqual(sum(x is not None for x in r),1)
 def test05_closed_original_period_never_shifted(self):
  o,a,e,ids=self.source();before=ledger_fingerprint(self.connect)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:
   with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0])
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
  self.assertEqual(before,ledger_fingerprint(self.connect));self.assertEqual(self.result(a)['corrections'],[])
 def test06_correction_holds_future_post_repost_and_no_resume(self):
  o,a,e,ids=self.source();reverse(self.connect,a,ids[0]);before=ledger_fingerprint(self.connect)
  for month in('2026-03','2026-04'):
   with self.assertRaises(psycopg.Error):book_post(self.connect,a,month)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test07_source_company_actor_and_review_required(self):
  o,a,e,ids=self.source()
  for role in(B,VIEWER,UNBOUND):
   with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0],role,fp='0'*64)
  for change in(dict(scope='partial'),dict(konfirmasi=''),dict(alasan=''),dict(referensi=''),dict(tanggal='2026-12-01')):
   with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0],data=correction_data(**change))
 def test08_atomic_rollback_removes_reverse_and_claim(self):
  o,a,e,ids=self.source();data=correction_data();fp=reverse_preview(self.connect,a,ids[0])[1];before=ledger_fingerprint(self.connect);key=uuid4()
  with self.connect(A)as c:c.execute('SELECT lajur.balik_susut_fixture(%s,%s,%s,%s,%s,%s)',(a,ids[0],uuid4(),key,Jsonb(data),fp));c.rollback()
  self.assertEqual(before,ledger_fingerprint(self.connect));self.assertEqual(self.result(a)['corrections'],[])
 def test09_stale_preview_after_later_post_and_race_safe(self):
  o,a,e,ids=self.source();fp=reverse_preview(self.connect,a,ids[0])[1];book_post(self.connect,a,'2026-04')
  with self.assertRaises(psycopg.Error):reverse(self.connect,a,ids[0],fp=fp)
  o,a,e,ids=self.source();fp=reverse_preview(self.connect,a,ids[0])[1];postfp=post_preview(self.connect,a,'2026-04')[1]
  def run(which):
   try:
    if which=='reverse':reverse(self.connect,a,ids[0],fp=fp)
    else:book_post(self.connect,a,'2026-04',fp=postfp)
    return which
   except psycopg.Error:return 'held'
  with concurrent.futures.ThreadPoolExecutor(2)as pool:r=list(pool.map(run,('reverse','post')))
  self.assertEqual(r.count('held'),1)
 def test10_immutable_runtime_and_reversed_history_does_not_unlock_source(self):
  o,a,e,ids=self.source();reverse(self.connect,a,ids[0]);before=ledger_fingerprint(self.connect)
  for role in(A,CONTROL):
   with self.assertRaises(psycopg.Error):
    with self.connect(role)as c:c.execute('DELETE FROM lajur.koreksi_susut_kandidat')
  with self.assertRaises(psycopg.Error):post_event(self.connect,o,'balik',event_data('balik'),source=e)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test11_http_preview_save_journal_and_no_data_change_on_preview(self):
  o,a,e,ids=self.source();path='/aset-tetap/'+str(a)+'/koreksi-buku-fixture';v=dict(csrf=CSRF,company=str(TA),event=str(uuid4()),permintaan=str(uuid4()),fingerprint='',tahap='tinjau',**correction_data());before=ledger_fingerprint(self.connect)
  with environment_correction(self.connect),TestClient(app_correction(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)as client:
   r=client.get(path+'/'+str(ids[0]),headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Pilih eksplisit',r.text)
   r=client.post(path+'/'+str(ids[0]),headers=headers(),data=v);self.assertEqual(r.status_code,200);self.assertIn('2026-03-31',r.text);self.assertEqual(before,ledger_fingerprint(self.connect))
   import re
   v['fingerprint']=re.search('name="fingerprint" value="([a-f0-9]{64})"',r.text)[1];v['tahap']='simpan'
   self.assertEqual(client.post(path+'/'+str(ids[0]),headers=headers(),data=v).status_code,303)
   r=client.get(path,headers=headers());self.assertIn('Rp0,00',r.text);self.assertIn('jadwal memerlukan review koreksi',r.text);self.assertIn('Jurnal pembalik',r.text)
   self.assertEqual(client.get(path+'/jurnal/'+v['event'],headers=headers()).status_code,200)
 def test12_http_lost_response_same_request_and_auth(self):
  o,a,e,ids=self.source();path='/aset-tetap/'+str(a)+'/koreksi-buku-fixture/'+str(ids[0]);v=dict(csrf=CSRF,company=str(TA),event=str(uuid4()),permintaan=str(uuid4()),fingerprint=reverse_preview(self.connect,a,ids[0])[1],tahap='simpan',**correction_data());real=correction.store
  def lost(c,*args):real(c,*args);c.commit();raise psycopg.OperationalError('fixture loss')
  with environment_correction(self.connect),TestClient(app_correction(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)as client:
   self.assertEqual(client.post(path,headers=headers(),data=v|dict(csrf='bad')).status_code,403)
   with patch.object(correction,'store',side_effect=lost):r=client.post(path,headers=headers(),data=v)
   self.assertEqual(r.status_code,503);self.assertIn('Retry request yang sama',r.text)
   self.assertEqual(client.post(path,headers=headers(),data=v).status_code,303)

 def test13_parent_and_direct_read_fail_closed_on_correction_drift(self):
  o,a,e,ids=self.source();reverse(self.connect,a,ids[0])
  with patch.object(correction_gate,'EXPECTED','0'):
   with self.connect(A)as c:
    self.assertFalse(post_gate.ready(c))
    with self.assertRaises(posting.Invalid):posting.reconciliation(c,a)

 def test14_unclean_mirror_never_claims_verified_net_in_ui(self):
  o,a,e,ids=self.source();reverse(self.connect,a,ids[0]);real=correction.apply_reversals
  def broken(c,asset,result):
   r=real(c,asset,result);r['clean']=False;r['gl_total']=None;r['nilai_buku_aktual']=None;r['corrections'][0]['verified']=False;return r
  with environment_correction(self.connect),TestClient(app_correction(),base_url='https://asset-fixture.up.railway.app',follow_redirects=False)as client,patch.object(correction,'apply_reversals',side_effect=broken):
   r=client.get('/aset-tetap/'+str(a)+'/koreksi-buku-fixture',headers=headers());self.assertIn('Rekonsiliasi ditahan',r.text);self.assertNotIn('Jurnal bersih terverifikasi',r.text)
