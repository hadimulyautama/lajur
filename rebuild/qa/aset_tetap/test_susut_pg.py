import unittest,concurrent.futures
from susut_fixture import *
from app.aset_susut import Invalid
class ManualBookPG(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cm=cluster();cls.connect=staticmethod(cls.cm.__enter__());cls.version=seed_susut(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.cm.__exit__(None,None,None)
 def counts(self,asset):
  with self.connect()as c:return c.execute('SELECT(SELECT count(*)FROM lajur.rencana_susut_aset_kandidat WHERE aset_id=%s),(SELECT count(*)FROM lajur.audit_rencana_susut_kandidat WHERE aset_id=%s)',(asset,asset)).fetchone()
 def state(self,asset,role=A):
  with self.connect(role)as c:return aset_susut.facts(c,asset)
 def reject(self,asset,data,action='mulai',role=A):
  with self.assertRaises(psycopg.Error):plan_store(self.connect,asset,data,action,role)
 def test01_no_implicit_plan_on_receipt_recognition_payment_or_preview(self):
  o,a,e=recognized(self.connect);before=ledger_fingerprint(self.connect)
  self.assertIsNone(aset_susut.preview(self.state(a)));self.assertEqual(self.counts(a),(0,0))
  with self.connect(A)as c:self.assertIsNone(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(a,)).fetchone()[0])
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test02_manual_source_basis_and_frozen_history(self):
  o,a,e=recognized(self.connect);before=ledger_fingerprint(self.connect);plan_store(self.connect,a,start_data(e))
  state=self.state(a);self.assertEqual(state['plan']['pengakuan_id'],str(e));self.assertEqual(state['plan']['basis'],10000000000)
  result=aset_susut.preview(state);self.assertEqual((result['total'],result['nilai_akhir']),(9999999900,100));self.assertEqual(self.counts(a),(1,1));self.assertEqual(before,ledger_fingerprint(self.connect))
 def test03_without_unready_unrecognized_and_wrong_source_held(self):
  o,a,e=recognized(self.connect,ready=False);self.reject(a,start_data(e));self.assertEqual(self.counts(a),(0,0))
  o,a,e=recognized(self.connect)
  with self.connect(A)as c:
   row=c.execute('SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(a,)).fetchone();rev,*info=row
   c.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',(a,rev,uuid4(),'ubah_info',Jsonb(dict(zip(('nomor','nama','kategori','catatan'),info))|dict(mode='tanpa'))))
  self.reject(a,start_data(e));o,b=acquisition(self.connect,arrived=True);self.reject(b,start_data(e));self.assertEqual(self.counts(b),(0,0))
 def test04_explicit_all_fields_dates_policy_and_basis_not_free_input(self):
  o,a,e=recognized(self.connect)
  for changes in(dict(mulai=''),dict(mulai='2026-03-15'),dict(mulai='2026-02-01'),dict(umur_bulan='0'),dict(residu='10000000000'),dict(residu='-1'),dict(metode='saldo_menurun'),dict(prorata='harian'),dict(kebijakan='HMU'),dict(alasan=''),dict(basis='100')):
   with self.subTest(changes=changes):self.reject(a,start_data(e,**changes))
  self.assertEqual(self.counts(a),(0,0))
 def test05_closed_or_missing_period_start_and_stop_no_date_shift(self):
  o,a,e=recognized(self.connect)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:self.reject(a,start_data(e))
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
  self.reject(a,start_data(e,mulai='2027-01-01'));plan_store(self.connect,a,start_data(e))
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:self.reject(a,stop_data(),'hentikan')
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
  self.assertEqual(self.state(a)['plan']['tanggal_mulai'],'2026-03-01');self.assertEqual(self.counts(a),(1,1))
 def test06_future_plan_no_entries_or_register_date_and_historical_gl_same(self):
  o,a,e=recognized(self.connect)
  with self.connect(autocommit=True)as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),TA,date(2027,1,1),date(2027,12,31)))
  try:
   before=ledger_fingerprint(self.connect);plan_store(self.connect,a,start_data(e,mulai='2027-01-01'))
   self.assertIn('belum dimulai',aset_susut.preview(self.state(a),today=date(2026,12,7))['status']);self.assertEqual(before,ledger_fingerprint(self.connect))
  finally:
   with self.connect(autocommit=True)as c:c.execute('DELETE FROM lajur.periode WHERE perusahaan_id=%s AND awal=%s',(TA,date(2027,1,1)))
 def test07_retry_lost_response_payload_conflict_and_two_concurrent_requests(self):
  o,a,e=recognized(self.connect);data=start_data(e);event,key=uuid4(),uuid4()
  def run():return plan_store(self.connect,a,data,event=event,key=key)[0]
  with concurrent.futures.ThreadPoolExecutor(2)as pool:self.assertEqual(list(pool.map(lambda _:run(),range(2))),[event,event])
  self.assertEqual(run(),event);self.assertEqual(self.counts(a),(1,1))
  with self.assertRaises(psycopg.Error):plan_store(self.connect,a,data|dict(umur_bulan='4'),event=event,key=key)
  self.reject(a,data)
 def test08_permanent_stop_no_resume_or_second_plan_and_no_gl(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));full=aset_susut.preview(self.state(a));before=ledger_fingerprint(self.connect)
  event,key=plan_store(self.connect,a,stop_data(),'hentikan');self.assertEqual(plan_store(self.connect,a,stop_data(),'hentikan',event=event,key=key)[0],event)
  state=self.state(a);part=aset_susut.preview(state);self.assertEqual(part['baris'],full['baris'][:2]);self.assertEqual(self.counts(a),(1,2));self.reject(a,start_data(e));self.reject(a,stop_data(),'hentikan')
  for action in('jeda','lanjut','hapus','ubah'):self.reject(a,stop_data(),action)
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test09_stop_unsupported_idle_exhaustion_midmonth_and_future_held(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e))
  for changes in(dict(kejadian='idle'),dict(kejadian='basis_habis_fixture'),dict(efektif='2026-05-15'),dict(efektif='2027-01-01'),dict(referensi=''),dict(alasan='')):
   with self.subTest(changes=changes):self.reject(a,stop_data(**changes),'hentikan')
  self.assertEqual(self.counts(a),(1,1))
 def test10_two_tenant_viewer_unbound_and_service_subject_denied(self):
  o,a,e=recognized(self.connect)
  for role in(B,VIEWER,UNBOUND):self.reject(a,start_data(e),role=role)
  ob,ab,eb=recognized(self.connect,B);plan_store(self.connect,ab,start_data(eb),role=B)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.rencana_susut_aset_kandidat WHERE aset_id=%s',(ab,)).fetchone()[0],0)
  with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.pengguna SET jenis_subjek='otomasi'WHERE id=%s",(UA,))
  try:self.reject(a,start_data(e))
  finally:
   with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.pengguna SET jenis_subjek='manusia'WHERE id=%s",(UA,))
 def test11_revoked_actor_runtime_dml_and_audit_immutable(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e))
  for role in(A,CONTROL):
   for sql in('UPDATE lajur.rencana_susut_aset_kandidat SET basis=1','DELETE FROM lajur.audit_rencana_susut_kandidat','TRUNCATE lajur.audit_rencana_susut_kandidat'):
    with self.assertRaises(psycopg.Error):
     with self.connect(role)as c:c.execute(sql)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s',(UA,))
  try:self.reject(a,stop_data(),'hentikan')
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s',(UA,))
 def test12_reversed_source_or_mode_changed_preview_held_no_rewrite(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));snapshot=self.state(a)['plan'];post_event(self.connect,o,'balik',event_data('balik'),source=e)
  with self.assertRaises(Invalid):aset_susut.preview(self.state(a))
  self.assertEqual(self.state(a)['plan'],snapshot);self.reject(a,stop_data(),'hentikan')
 def test13_candidate_request_six_route_matrix_no_crossroute_reuse(self):
  from test_request_pg import Requests
  def operation(kind):
   if kind!='penyusutan':return Requests.operation(self,kind)
   o,asset,source=recognized(self.connect);data=start_data(source);event=uuid4()
   return lambda key:plan_store(self.connect,asset,data,event=event,key=key)[0]
  routes=('register','penawaran','perolehan','nonstok','penerimaan','penyusutan')
  for first in routes:
   for second in routes:
    with self.subTest(first=first,second=second):
     write1,write2=operation(first),operation(second);key=uuid4();write1(key);before=ledger_fingerprint(self.connect)
     with self.assertRaises(psycopg.Error):write2(key)
     self.assertEqual(before,ledger_fingerprint(self.connect))
     with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.request_aset_kandidat WHERE permintaan_id=%s',(key,)).fetchone()[0],1)
 def test14_concurrent_different_start_or_stop_one_immutable_result(self):
  o,a,e=recognized(self.connect)
  def start(n):
   try:plan_store(self.connect,a,start_data(e,umur_bulan=str(n)));return True
   except psycopg.Error:return False
  with concurrent.futures.ThreadPoolExecutor(2)as pool:self.assertEqual(sorted(pool.map(start,(3,4))),[False,True])
  def stop(n):
   try:plan_store(self.connect,a,stop_data(alasan='Explicit fixture '+str(n)),'hentikan');return True
   except psycopg.Error:return False
  with concurrent.futures.ThreadPoolExecutor(2)as pool:self.assertEqual(sorted(pool.map(stop,(1,2))),[False,True])
  self.assertEqual(self.counts(a),(1,2))
 def test15_gates_drift_and_read_only_preview(self):
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));before=ledger_fingerprint(self.connect)
  with self.connect(A)as c:self.assertTrue(aset_susut_gate.ready(c));aset_susut.preview(aset_susut.facts(c,a));self.assertEqual(self.counts(a),(1,1))
  with patch.object(aset_susut_gate,'EXPECTED','0'):
   with self.connect(A)as c:self.assertFalse(aset_susut_gate.ready(c))
  self.assertEqual(before,ledger_fingerprint(self.connect))

 def test16_uuid_variants_direct_sql_preview_cannot_be_held_by_text_format(self):
  for wrapper in(lambda s:s.upper(),lambda s:'{'+s+'}',lambda s:s.replace('-','')):
   o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e,pengakuan_id=wrapper(str(e))))
   self.assertEqual(aset_susut.preview(self.state(a))['nilai_akhir'],100)
 def test17_overlapping_periods_start_and_stop_rejected(self):
  o,a,e=recognized(self.connect)
  for opened in(True,False):
   period=uuid4()
   with self.connect(autocommit=True)as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,%s)',(period,TA,date(2026,3,1),date(2026,5,31),opened))
   try:self.reject(a,start_data(e))
   finally:
    with self.connect(autocommit=True)as c:c.execute('DELETE FROM lajur.periode WHERE id=%s',(period,))
  plan_store(self.connect,a,start_data(e));period=uuid4()
  with self.connect(autocommit=True)as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,false)',(period,TA,date(2026,5,1),date(2026,5,31)))
  try:self.reject(a,stop_data(),'hentikan')
  finally:
   with self.connect(autocommit=True)as c:c.execute('DELETE FROM lajur.periode WHERE id=%s',(period,))
  self.assertEqual(self.counts(a),(1,1))
 def test18_dependency_catalog_and_mode_change_hold_without_plan_rewrite(self):
  from app import aset_nonstok_gate
  o,a,e=recognized(self.connect);plan_store(self.connect,a,start_data(e));snapshot=self.state(a)['plan']
  with patch.object(aset_nonstok_gate,'OWN_EXPECTED','0'):
   with self.connect(A)as c:self.assertFalse(aset_susut_gate.ready(c))
  with self.connect(A)as c:
   row=c.execute('SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(a,)).fetchone();rev,*info=row
   c.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',(a,rev,uuid4(),'ubah_info',Jsonb(dict(zip(('nomor','nama','kategori','catatan'),info))|dict(mode='tanpa'))))
  with self.assertRaises(Invalid):aset_susut.preview(self.state(a))
  self.assertEqual(self.state(a)['plan'],snapshot)
