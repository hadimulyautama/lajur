"""Targeted nonposting quote→existing order trace tests on disposable PostgreSQL."""
import sys,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).parent))
from penawaran_fixture import *
M=100_000_000

class Quotes(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.scope.__exit__(None,None,None)
 def new(self,role=A,**change):
  ident=uuid4();data=quote_data(self.connect,role,**change);event,key=quote_store(self.connect,ident,'tambah',data,role=role);return ident,data,event,key
 def read(self,q,role=A):
  with self.connect(role)as c:return quote.get(c,q)
 def approve(self,q):return quote_store(self.connect,q,'setujui',dict(alasan='Ref verifikasi penawaran'),1)
 def order(self,q,**change):
  order=uuid4();data=dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-'+str(order),alasan='Dari penawaran disetujui')|change
  quote_store(self.connect,q,'pesan',data,2);return UUID(data['perolehan'])
 def test_01_quote_approve_convert_no_post_no_invoice_no_start(self):
  before=ledger_fingerprint(self.connect);q,data,_,_=self.new();self.approve(q);order=self.order(q)
  self.assertEqual(ledger_fingerprint(self.connect),before)
  with self.connect(A)as c:
   h=quote.get(c,q);self.assertEqual((h['status'],h['perolehan'],h['revisi']),('dipesan',order,3))
   self.assertEqual(c.execute('SELECT jenis,nomor_tagihan FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(order,)).fetchone(),('pesanan',None))
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s AND jurnal_id IS NOT NULL',(order,)).fetchone(),(0,))
   self.assertIsNone(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(UUID(data['aset']),)).fetchone()[0])
 def test_02_chain_dp_receipt_invoice_settlement_trace_single_journals(self):
  q,data,_,_=self.new();self.approve(q);order=self.order(q);asset=UUID(data['aset'])
  dp=post_event(self.connect,order,'dp',event_data('dp'))[0]
  before=ledger_fingerprint(self.connect)
  quote_store(self.connect,q,'tutup',dict(alasan='Administrasi dokumen selesai; finansial masih aktif'),3)
  self.assertEqual(ledger_fingerprint(self.connect),before)
  self.assertEqual(self.read(q)['perolehan'],order)
  with self.connect(A)as c:c.execute('SELECT lajur.simpan_aset_register(%s,1,%s,%s,%s)',(asset,uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10'))))
  seed_evidence(self.connect,order)
  post_event(self.connect,order,'akui',event_data('akui'));post_event(self.connect,order,'alokasi',event_data('alokasi',dp_sumber=str(dp)))
  post_event(self.connect,order,'bayar',event_data('bayar'));post_event(self.connect,order,'bayar',event_data('bayar',jumlah=str(50*M),tanggal='2026-03-05'))
  with self.connect(A)as c:
   b=c.execute('SELECT lajur.saldo_nonstok_kandidat(%s)',(order,)).fetchone()[0]
   self.assertEqual(tuple(b[x]for x in ('dp','utang','aset','kas_keluar')),(0,0,100*M,100*M))
   self.assertEqual(c.execute('SELECT count(*),count(DISTINCT jurnal_id)FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s AND jurnal_id IS NOT NULL',(order,)).fetchone(),(5,5))
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.asal_pesanan_aset_kandidat WHERE perolehan_id=%s',(order,)).fetchone(),(1,))
 def test_03_close_before_order_blocks_conversion_and_does_not_post(self):
  q,_,_,_=self.new();self.approve(q);before=ledger_fingerprint(self.connect)
  quote_store(self.connect,q,'tutup',dict(alasan='Penawaran kedaluwarsa'),2)
  with self.assertRaises(psycopg.Error):self.order(q)
  self.assertEqual(self.read(q)['status'],'ditutup');self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_04_cancel_not_resume_and_order_cannot_financial_cancel(self):
  q,_,_,_=self.new();quote_store(self.connect,q,'batal',dict(alasan='Pemasok menarik penawaran'),1)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'setujui',dict(alasan='retry'),2)
  q,_,_,_=self.new();self.approve(q);self.order(q)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'batal',dict(alasan='Tidak boleh hapus pesanan'),3)
 def test_05_duplicate_supplier_number_and_retry_conflict(self):
  q,data,event,key=self.new();before=ledger_fingerprint(self.connect)
  self.assertEqual(quote_store(self.connect,q,'tambah',data,event=event,key=key)[0],event)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'tambah',data|dict(uraian='changed'),event=event,key=key)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,uuid4(),'tambah',data|dict(nomor=' '+data['nomor'].lower()+' '))
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_06_concurrent_conversion_one_existing_acquisition(self):
  q,_,_,_=self.new();self.approve(q)
  def convert(_):
   try:self.order(q);return 'created'
   except psycopg.Error:return 'held'
  with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(convert,range(2))),['created','held'])
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.asal_pesanan_aset_kandidat WHERE penawaran_id=%s',(q,)).fetchone(),(1,))
 def test_07_concurrent_close_or_convert_one_wins(self):
  q,_,_,_=self.new();self.approve(q)
  def action(n):
   try:
    if n:self.order(q)
    else:quote_store(self.connect,q,'tutup',dict(alasan='Close race'),2)
    return 'saved'
   except psycopg.Error:return 'held'
  with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(action,range(2))),['saved','held'])
 def test_08_failed_conversion_atomic_no_orphan_order_or_edge(self):
  q,data,_,_=self.new();self.approve(q)
  existing=uuid4()
  with self.connect(A)as c:c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(existing,uuid4(),UUID(data['aset']),SUPA,'langsung',None,'DIRECT existing','IDR'))
  with self.assertRaises(psycopg.Error):self.order(q)
  self.assertEqual(self.read(q)['status'],'disetujui');self.assertIsNone(self.read(q)['perolehan'])
 def test_09_two_tenant_foreign_quote_asset_supplier_denied(self):
  q,data,_,_=self.new();qb,_,_,_=self.new(B)
  self.assertIsNone(self.read(q,B));self.assertIsNone(self.read(qb,A))
  for payload in (data|dict(pemasok=str(SUPB)),quote_data(self.connect,B)):
   with self.assertRaises(psycopg.Error):quote_store(self.connect,uuid4(),'tambah',payload)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'setujui',dict(alasan='wrong tenant'),1,role=B)
 def test_10_invalid_dates_fx_extra_start_and_expiry_held(self):
  q,data,_,_=self.new();self.approve(q)
  for values in (dict(tanggal='2026-01-01'),dict(tanggal='2026-02-02')):
   with self.assertRaises(psycopg.Error):self.order(q,**values)
  for values in (dict(mata_uang='USD'),dict(tanggal='2099-01-01'),dict(berlaku_sampai='2026-01-01'),dict(tanggal_mulai='2026-01-01'),dict(nilai='1.1')):
   with self.assertRaises(psycopg.Error):quote_store(self.connect,uuid4(),'tambah',quote_data(self.connect,**values))
 def test_11_immutable_dml_stale_revision_and_non_rc(self):
  q,_,_,_=self.new();self.approve(q)
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'tutup',dict(alasan='stale'),1)
  with self.connect(A)as c:
   with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('DELETE FROM lajur.penawaran_aset_kandidat')
  with self.connect(A)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
   with self.assertRaisesRegex(psycopg.Error,'READ COMMITTED'):c.execute('SELECT lajur.simpan_penawaran_aset_kandidat(%s,%s,%s,%s,%s,%s)',(q,uuid4(),uuid4(),2,'tutup',Jsonb(dict(alasan='rr'))))
 def test_12_direct_does_not_invent_quote_or_order(self):
  before=ledger_fingerprint(self.connect);order,_=acquisition(self.connect,kind='langsung')
  with self.connect(A)as c:
   self.assertEqual(c.execute('SELECT tanggal_pesanan FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(order,)).fetchone(),(None,))
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.asal_pesanan_aset_kandidat WHERE perolehan_id=%s',(order,)).fetchone(),(0,))
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_13_duplicate_invoice_on_different_order_rolls_back_whole_journal(self):
  orders=[]
  for _ in range(2):
   q,data,_,_=self.new();self.approve(q);order=self.order(q);orders.append(order)
   with self.connect(A)as c:c.execute('SELECT lajur.simpan_aset_register(%s,1,%s,%s,%s)',(UUID(data['aset']),uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10'))))
  for order in orders:seed_evidence(self.connect,order)
  invoice='INV-SAME-'+str(uuid4());post_event(self.connect,orders[0],'akui',event_data('akui',nomor_tagihan=invoice))
  before=ledger_fingerprint(self.connect)
  with self.assertRaises(psycopg.Error):post_event(self.connect,orders[1],'akui',event_data('akui',nomor_tagihan=invoice.lower()))
  self.assertEqual(ledger_fingerprint(self.connect),before)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT nomor_tagihan FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(orders[1],)).fetchone(),(None,))

 def test_14_closed_accounting_period_nonposting_allowed_posting_held(self):
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:
   before=ledger_fingerprint(self.connect);q,_,_,_=self.new();self.approve(q);order=self.order(q)
   quote_store(self.connect,q,'tutup',dict(alasan='Administrative closure while accounting period closed'),3)
   self.assertEqual(ledger_fingerprint(self.connect),before)
   with self.assertRaises(psycopg.Error):post_event(self.connect,order,'dp',event_data('dp'))
   self.assertEqual(ledger_fingerprint(self.connect),before)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))

if __name__=='__main__':unittest.main(verbosity=2)
