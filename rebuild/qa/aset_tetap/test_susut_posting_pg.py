import unittest,concurrent.futures
from susut_posting_fixture import *
class PostingPG(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cm=cluster();cls.connect=staticmethod(cls.cm.__enter__());seed_posting(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.cm.__exit__(None,None,None)
 def reject(self,asset,month='2026-03',role=A,**kwargs):
  with self.assertRaises(psycopg.Error):book_post(self.connect,asset,month,role,**kwargs)
 def entries(self,asset):
  with self.connect()as c:return c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(asset,)).fetchone()[0]
 def test01_no_implicit_entry_without_manual_start_review_or_policy(self):
  o,a,e=recognized(self.connect);before=ledger_fingerprint(self.connect);self.reject(a,fp='0'*64);self.assertEqual(self.entries(a),0)
  plan_store(self.connect,a,start_data(e));self.reject(a);self.assertEqual(self.entries(a),0);self.assertEqual(before,ledger_fingerprint(self.connect))
 def test02_three_periods_single_balanced_journals_residual_and_reconcile(self):
  o,a,e=planned(self.connect);review_store(self.connect,a)
  expected=[]
  for month in('2026-03','2026-04','2026-05'):expected.append(book_post(self.connect,a,month)[0])
  with self.connect(A)as c:
   r=posting.reconciliation(c,a);self.assertTrue(r['clean']);self.assertEqual(r['actual']['total'],9999999900);self.assertEqual(r['nilai_buku_aktual'],100)
   self.assertEqual([j['jurnal']for j in r['journals']],expected);self.assertTrue(all(len(j['baris'])==2 for j in r['journals']))
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.audit_posting WHERE jurnal_id=ANY(%s)',(expected,)).fetchone()[0],3)
 def test03_lost_response_exact_retry_and_new_nonce_period_duplicate_held(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);snap,fp=post_preview(self.connect,a);event,key=uuid4(),uuid4()
  first=book_post(self.connect,a,event=event,key=key,fp=fp)[0];before=ledger_fingerprint(self.connect)
  self.assertEqual(book_post(self.connect,a,event=event,key=key,fp=fp)[0],first);self.assertEqual(self.entries(a),1);self.assertEqual(before,ledger_fingerprint(self.connect));self.reject(a,fp=fp)
  with self.assertRaises(psycopg.Error):book_post(self.connect,a,'2026-04',event=event,key=key,fp=fp)
 def test04_concurrent_same_and_distinct_requests_one_business_entry(self):
  for same in(True,False):
   o,a,e=planned(self.connect);review_store(self.connect,a);fp=post_preview(self.connect,a)[1];shared=(uuid4(),uuid4())
   def run(_):
    event,key=shared if same else(uuid4(),uuid4())
    try:return book_post(self.connect,a,event=event,key=key,fp=fp)[0]
    except psycopg.Error:return None
   with concurrent.futures.ThreadPoolExecutor(2)as pool:results=list(pool.map(run,range(2)))
   self.assertEqual(self.entries(a),1)
   if same:self.assertEqual(results[0],results[1]);self.assertIsNotNone(results[0])
   else:self.assertEqual(sum(x is not None for x in results),1)
 def test05_positive_periods_must_be_in_order(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);self.reject(a,'2026-04');self.assertEqual(self.entries(a),0);book_post(self.connect,a);book_post(self.connect,a,'2026-04')
 def test06_before_effective_future_month_and_after_life_no_entry(self):
  o,a,e=planned(self.connect);review_store(self.connect,a)
  for month in('2026-02','2027-01','2026-06'):self.reject(a,month)
  self.assertEqual(self.entries(a),0)
 def test07_closed_missing_overlap_period_does_not_shift_posting_date(self):
  o,a,e=planned(self.connect);review_store(self.connect,a)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:self.reject(a)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
  for opened in(True,False):
   ident=uuid4()
   with self.connect(autocommit=True)as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,%s)',(ident,TA,date(2026,3,1),date(2026,3,31),opened))
   try:self.reject(a)
   finally:
    with self.connect(autocommit=True)as c:c.execute('DELETE FROM lajur.periode WHERE id=%s',(ident,))
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET awal=%s WHERE perusahaan_id=%s',(date(2026,4,1),TA))
  try:self.reject(a)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET awal=%s WHERE perusahaan_id=%s',(date(2026,1,1),TA))
  book_post(self.connect,a)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT tanggal FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(a,)).fetchone()[0],date(2026,3,31))
 def test08_stop_preserves_previous_journal_and_blocks_later_period(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);book_post(self.connect,a);before=ledger_fingerprint(self.connect)
  plan_store(self.connect,a,stop_data(efektif='2026-04-01'),'hentikan');self.reject(a,'2026-04');self.assertEqual(self.entries(a),1);self.assertEqual(before,ledger_fingerprint(self.connect))
 def test09_backdated_stop_reversal_and_mode_change_after_entry_held(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);book_post(self.connect,a);book_post(self.connect,a,'2026-04');before=ledger_fingerprint(self.connect)
  with self.assertRaises(psycopg.Error):plan_store(self.connect,a,stop_data(efektif='2026-04-01'),'hentikan')
  with self.assertRaises(psycopg.Error):post_event(self.connect,o,'balik',event_data('balik'),source=e)
  with self.assertRaises(psycopg.Error):
   with self.connect(A)as c:
    rev,number,name,cat,note=c.execute('SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(a,)).fetchone()
    c.execute('SELECT lajur.simpan_aset_register(%s,%s,%s,%s,%s)',(a,rev,uuid4(),'ubah_info',Jsonb(dict(nomor=number,nama=name,kategori=cat,catatan=note,mode='tanpa'))))
  self.assertEqual(before,ledger_fingerprint(self.connect))
 def test10_review_binds_source_accounts_policy_dates_and_rejects_stale(self):
  o,a,e=planned(self.connect);data=review_data(self.connect,a)
  with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET aktif=false WHERE perusahaan_id=%s AND kode='6100'",(TA,))
  try:
   with self.assertRaises(psycopg.Error):review_store(self.connect,a,data=data)
  finally:
   with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET aktif=true WHERE perusahaan_id=%s AND kode='6100'",(TA,))
  for changes in(dict(kebijakan='HMU'),dict(konfirmasi_tanggal=''),dict(konfirmasi_aktivasi=''),dict(alasan=''),dict(referensi='')):
   with self.assertRaises(psycopg.Error):review_store(self.connect,a,data=data|changes)
  review_store(self.connect,a,data=data)
  with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET nama='Changed account'WHERE perusahaan_id=%s AND kode='6100'",(TA,))
  try:
   self.assertIsNotNone(book_post(self.connect,a)[0]);self.assertEqual(self.entries(a),1) # label changes do not change the bound account mapping
  finally:
   with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET nama='Beban Penyusutan Fixture'WHERE perusahaan_id=%s AND kode='6100'",(TA,))
 def test11_profile_unknown_account_inactive_and_catalog_drift_fail_closed(self):
  o,a,e=planned(self.connect);review_store(self.connect,a)
  with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET aktif=false WHERE perusahaan_id=%s AND kode='1590'",(TA,))
  try:self.reject(a)
  finally:
   with self.connect(autocommit=True)as c:c.execute("UPDATE lajur.rekening SET aktif=true WHERE perusahaan_id=%s AND kode='1590'",(TA,))
  with patch.object(post_gate,'EXPECTED','0'):
   with self.connect(A)as c:self.assertFalse(post_gate.ready(c))
 def test12_two_tenant_viewer_unbound_revocation_and_audit_dml(self):
  o,a,e=planned(self.connect);review_store(self.connect,a)
  for role in(B,VIEWER,UNBOUND):self.reject(a,role=role,fp='0'*64)
  ob,ab,eb=planned(self.connect,B);review_store(self.connect,ab,B);book_post(self.connect,ab,role=B)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE aset_id=%s',(ab,)).fetchone()[0],0)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s',(UA,))
  try:self.reject(a,fp='0'*64)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s',(UA,))
  book_post(self.connect,a)
  for role in(A,CONTROL):
   for sql in('UPDATE lajur.entry_susut_kandidat SET jumlah=1','DELETE FROM lajur.review_susut_posting_kandidat','TRUNCATE lajur.entry_susut_kandidat'):
    with self.assertRaises(psycopg.Error):
     with self.connect(role)as c:c.execute(sql)
 def test13_zero_estimate_no_zero_entry_or_journal(self):
  o,a,e=recognized(self.connect,amount='1');plan_store(self.connect,a,start_data(e,residu='0'));review_store(self.connect,a);before=ledger_fingerprint(self.connect)
  self.reject(a);self.assertEqual(self.entries(a),0);self.assertEqual(before,ledger_fingerprint(self.connect));book_post(self.connect,a,'2026-04');self.reject(a,'2026-05');self.assertEqual(self.entries(a),1)
 def test14_stale_preview_after_stop_or_review_change_no_partial_claim(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);snap,fp=post_preview(self.connect,a);review_store(self.connect,a)
  self.reject(a,fp=fp);self.assertEqual(self.entries(a),0)
  fp=post_preview(self.connect,a)[1];plan_store(self.connect,a,stop_data(),'hentikan');self.reject(a,fp=fp);self.assertEqual(self.entries(a),0)
 def test15_transaction_rollback_after_canonical_posting_removes_entry_journal_claim(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);fp=post_preview(self.connect,a)[1];event,key=uuid4(),uuid4();before=ledger_fingerprint(self.connect)
  with self.connect(A)as c:
   c.execute('SELECT lajur.posting_susut_fixture(%s,%s,%s,%s,%s)',(a,date(2026,3,1),event,key,fp));c.rollback()
  self.assertEqual(self.entries(a),0);self.assertEqual(before,ledger_fingerprint(self.connect))
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.request_aset_kandidat WHERE permintaan_id=%s',(key,)).fetchone()[0],0)
 def test16_review_retry_and_no_new_review_after_entry(self):
  o,a,e=planned(self.connect);data=review_data(self.connect,a);event,key=review_store(self.connect,a,data=data)
  self.assertEqual(review_store(self.connect,a,data=data,event=event,key=key)[0],event);book_post(self.connect,a)
  with self.assertRaises(psycopg.Error):review_store(self.connect,a)
 def test17_concurrent_stop_and_post_share_acquisition_lock(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);book_post(self.connect,a);fp=post_preview(self.connect,a,'2026-04')[1]
  def run(action):
   try:
    if action=='stop':plan_store(self.connect,a,stop_data(efektif='2026-04-01'),'hentikan')
    else:book_post(self.connect,a,'2026-04',fp=fp)
    return action
   except psycopg.Error:return 'held'
  with concurrent.futures.ThreadPoolExecutor(2)as pool:result=list(pool.map(run,('stop','post')))
  self.assertEqual(result.count('held'),1)
 def test18_nondefault_isolation_private_binding_and_journal_history_unchanged(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);fp=post_preview(self.connect,a)[1]
  with self.assertRaises(psycopg.Error):
   with self.connect(A)as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');c.execute('SELECT lajur.posting_susut_fixture(%s,%s,%s,%s,%s)',(a,date(2026,3,1),uuid4(),uuid4(),fp))
  with self.assertRaises(psycopg.Error):
   with self.connect(A)as c:c.execute('SELECT lajur.binding_susut_posting_kandidat(%s)',(a,))
  def historical():
   with self.connect()as c:return c.execute('SELECT to_jsonb(j),to_jsonb(b)FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON b.jurnal_id=j.id WHERE j.id IN(%s,%s)ORDER BY j.id,b.urutan',(UUID(int=801),UUID(int=802))).fetchall()
  before=historical();book_post(self.connect,a);self.assertEqual(before,historical())

 def test19_concurrent_source_reversal_and_posting_one_safe_result(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);fp=post_preview(self.connect,a)[1]
  def run(action):
   try:
    if action=='reverse':post_event(self.connect,o,'balik',event_data('balik'),source=e)
    else:book_post(self.connect,a,fp=fp)
    return action
   except psycopg.Error:return 'held'
  with concurrent.futures.ThreadPoolExecutor(2)as pool:r=list(pool.map(run,('reverse','post')))
  self.assertEqual(r.count('held'),1)
 def test20_future_manual_activation_not_journal_effective_date(self):
  o,a,e=recognized(self.connect)
  with self.connect(autocommit=True)as c:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),TA,date(2027,1,1),date(2027,12,31)))
  try:
   plan_store(self.connect,a,start_data(e,mulai='2027-01-01'));review_store(self.connect,a);before=ledger_fingerprint(self.connect);self.reject(a,'2027-01');self.assertEqual(self.entries(a),0);self.assertEqual(before,ledger_fingerprint(self.connect))
  finally:
   with self.connect(autocommit=True)as c:c.execute('DELETE FROM lajur.periode WHERE perusahaan_id=%s AND awal=%s',(TA,date(2027,1,1)))

 def test21_unknown_profile_policy_stays_held(self):
  with cluster()as connect:
   seed_susut(connect);install_posting(connect,scope='belum_ditetapkan');o,a,e=planned(connect);before=ledger_fingerprint(connect)
   with self.assertRaises(psycopg.Error):review_store(connect,a)
   with self.assertRaises(psycopg.Error):book_post(connect,a,fp='0'*64)
   self.assertEqual(before,ledger_fingerprint(connect))
 def test22_all_seven_candidate_routes_cannot_reuse_request_for_other_action(self):
  from test_request_pg import Requests
  def operation(kind):
   if kind not in('penyusutan','posting_susut'):return Requests.operation(self,kind)
   o,asset,source=recognized(self.connect);data=start_data(source);event=uuid4()
   if kind=='penyusutan':return lambda key:plan_store(self.connect,asset,data,event=event,key=key)[0]
   plan_store(self.connect,asset,data);review_store(self.connect,asset);fp=post_preview(self.connect,asset)[1]
   return lambda key:book_post(self.connect,asset,event=event,key=key,fp=fp)[0]
  for first in('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut'):
   for second in('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut'):
    with self.subTest(first=first,second=second):
     a,b=operation(first),operation(second);key=uuid4();a(key);before=ledger_fingerprint(self.connect)
     with self.assertRaises(psycopg.Error):b(key)
     self.assertEqual(before,ledger_fingerprint(self.connect))
 def test23_read_reconciliation_rejects_wrong_accounts_legs_header_or_missing_audit(self):
  o,a,e=planned(self.connect);review_store(self.connect,a);ident=book_post(self.connect,a)[0]
  class Result:
   def __init__(self,rows=None,row=None):self.rows=rows;self.row=row
   def fetchall(self):return self.rows
   def fetchone(self):return self.row
  for defect in('wrong_account','extra_leg','wrong_request','wrong_actor','missing_audit'):
   with self.connect(A)as c:
    class ReadProxy:
     def execute(self,sql,args=None):
      r=c.execute(sql,args)
      if args==(ident,)and sql.startswith('SELECT akun,debit,kredit'):
       rows=r.fetchall()
       if defect=='wrong_account':rows=[('WRONG',rows[0][1],rows[0][2]),rows[1]]
       if defect=='extra_leg':rows.append(('WRONG',0,0))
       return Result(rows=rows)
      if args==(ident,)and sql.startswith('SELECT to_jsonb(j)'):
       j,ap=r.fetchone()
       if defect=='wrong_request':j['permintaan_id']=str(uuid4())
       if defect=='wrong_actor':ap['pengguna_id']=str(uuid4())
       if defect=='missing_audit':ap=None
       return Result(row=(j,ap))
      return r
    r=posting.reconciliation(ReadProxy(),a);self.assertFalse(r['clean']);self.assertIsNone(r['nilai_buku_aktual']);self.assertIsNone(r['gl_total'])
