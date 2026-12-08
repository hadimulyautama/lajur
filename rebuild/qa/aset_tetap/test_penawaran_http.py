"""User entry tests for nonposting supplier quotation status/trace, synthetic only."""
import sys,re,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).parent))
from penawaran_fixture import *
from app import aset_penawaran_gate as gate,web

class QuoteHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect)
  cls.env=environment_penawaran(cls.connect);cls.env.__enter__();cls.client=TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')
 @classmethod
 def tearDownClass(cls):cls.client.close();cls.env.__exit__(None,None,None);cls.scope.__exit__(None,None,None)
 def values(self,revision=0,**data):return dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),revisi=str(revision))|data
 def send(self,q,action,v):return self.client.post(f'/penawaran-aset/{q}/aksi/{action}',data=v,headers=headers(),follow_redirects=False)
 def new(self,**change):
  q=uuid4();d=quote_data(self.connect,**change);d['nilai']=str(int(d['nilai'])//100);v=self.values(**d)
  r=self.send(q,'tambah',v);self.assertEqual(r.status_code,303,r.text);return q,v
 def approved(self):
  q,v=self.new();self.assertEqual(self.send(q,'setujui',self.values(1,alasan='Sumber supplier diverifikasi')).status_code,303);return q,v
 def ordervalues(self):return self.values(2,perolehan=str(uuid4()),tanggal='10-01-2026',referensi='PO-'+str(uuid4()),alasan='Dari penawaran disetujui')
 def test_01_entry_optional_expiry_conversion_source_backlinks_no_post(self):
  before=ledger_fingerprint(self.connect)
  r=self.client.get('/penawaran-aset/baru',headers=headers());self.assertEqual(r.status_code,200);self.assertRegex(r.text,'name="berlaku_sampai"[^>]*');self.assertNotRegex(r.text,'name="berlaku_sampai"[^>]*required')
  q,v=self.new(berlaku_sampai='');self.assertEqual(self.send(q,'setujui',self.values(1,alasan='Approval dokumen')).status_code,303)
  order=self.ordervalues();self.assertEqual(self.send(q,'pesan',order).status_code,303)
  r=self.client.get('/penawaran-aset/'+str(q),headers=headers());self.assertIn('Pesanan sudah dibuat',r.text);self.assertIn('/pembelian-aset/'+order['perolehan'],r.text)
  r=self.client.get('/pembelian-aset/'+order['perolehan'],headers=headers());self.assertEqual(r.status_code,200);self.assertIn('/penawaran-aset/'+str(q),r.text);self.assertIn('Belum diakui',r.text)
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_02_close_remains_source_and_no_fake_financial_cancel(self):
  q,_=self.approved();order=self.ordervalues();self.send(q,'pesan',order);before=ledger_fingerprint(self.connect)
  self.assertEqual(self.send(q,'tutup',self.values(3,alasan='Administrasi selesai')).status_code,303)
  r=self.client.get('/penawaran-aset/'+str(q),headers=headers());self.assertIn('Ditutup administratif',r.text);self.assertIn('/pembelian-aset/'+order['perolehan'],r.text)
  self.assertNotIn('/form/pesan',r.text);self.assertNotIn('/form/batal',r.text);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_03_retry_duplicate_number_and_stale_values_retained(self):
  q,v=self.new();self.assertEqual(self.send(q,'tambah',v).status_code,303)
  self.assertEqual(self.send(uuid4(),'tambah',v|dict(permintaan=str(uuid4()),event=str(uuid4()))).status_code,409)
  self.send(q,'setujui',self.values(1,alasan='Approve'))
  r=self.send(q,'tutup',self.values(1,alasan='Stale close'));self.assertEqual(r.status_code,409);self.assertIn('Stale close',r.text)
 def test_04_uncertain_conversion_status_same_request_no_second_order(self):
  q,_=self.approved();v=self.ordervalues();orig=web._principal
  @contextmanager
  def dropped(*args,**kw):
   with orig(*args,**kw)as c:yield c
   if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic loss after commit')
  with patch.object(web,'_principal',side_effect=dropped):r=self.send(q,'pesan',v)
  self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text);self.assertIn(v['perolehan'],r.text)
  r=self.client.get('/penawaran-aset/status/'+v['permintaan'],headers=headers());self.assertIn('Permintaan tersimpan',r.text)
  self.assertEqual(self.send(q,'pesan',v).status_code,303)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.asal_pesanan_aset_kandidat WHERE penawaran_id=%s',(q,)).fetchone(),(1,))
 def test_05_auth_csrf_company_tenant_and_unsupported_financial_actions(self):
  q,_=self.approved();v=self.ordervalues()
  self.assertEqual(self.client.get('/penawaran-aset').status_code,401)
  self.assertEqual(self.send(q,'pesan',v|dict(csrf='bad')).status_code,403)
  self.assertEqual(self.send(q,'pesan',v|dict(company=str(TB))).status_code,409)
  self.assertEqual(self.client.get('/penawaran-aset/'+str(q),headers=headers('b')).status_code,404)
  self.assertEqual(self.client.get('/penawaran-aset',headers=headers('v')).status_code,403)
  for action in ('refund','ubah','hapus','penyusutan'):
   self.assertEqual(self.client.get(f'/penawaran-aset/{q}/form/{action}',headers=headers()).status_code,404)
 def test_06_defaultoff_writeoff_drift_public_execute(self):
  q,_=self.approved()
  with patch.dict(os.environ,{'LAJUR_ASET_PENAWARAN_CANDIDATE_ENABLED':'0'}):self.assertEqual(self.client.get('/penawaran-aset',headers=headers()).status_code,404)
  with patch.dict(os.environ,{'LAJUR_ASET_PENAWARAN_CANDIDATE_WRITE_ENABLED':'0'}):
   r=self.send(q,'tutup',self.values(2,alasan='Retained'));self.assertEqual(r.status_code,503);self.assertIn('Retained',r.text)
  with patch.object(gate,'EXPECTED','0'*64):self.assertEqual(self.client.get('/penawaran-aset',headers=headers()).status_code,503)
  with self.connect(autocommit=True)as c:
   c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)TO PUBLIC')
   try:self.assertEqual(self.client.get('/penawaran-aset',headers=headers()).status_code,503)
   finally:c.execute('REVOKE EXECUTE ON FUNCTION lajur.simpan_penawaran_aset_kandidat(uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC')
 def test_07_xss_and_financial_fields_not_accepted(self):
  q,v=self.new(uraian='<script>bad()</script>');r=self.client.get('/penawaran-aset/'+str(q),headers=headers());self.assertIn('&lt;script&gt;',r.text);self.assertNotIn('<script>bad()',r.text)
  self.assertEqual(self.send(q,'setujui',self.values(1,alasan='test',tanggal_mulai='2026-01-10')).status_code,422)
 def test_08_direct_path_has_no_required_quote(self):
  r=self.client.get('/pembelian-aset/baru',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Pembelian langsung',r.text);self.assertNotIn('name="penawaran"',r.text)
  ident,asset=acquisition(self.connect,kind='langsung');r=self.client.get('/pembelian-aset/'+str(ident),headers=headers());self.assertNotIn('Buka dokumen dan riwayat penawaran',r.text)

 def test_09_create_commit_loss_retains_request_without_second_db_read(self):
  q=uuid4();d=quote_data(self.connect);d['nilai']=str(int(d['nilai'])//100);v=self.values(**d);orig=web._principal;state={'committed':False}
  @contextmanager
  def unavailable(*args,**kw):
   if state['committed']:raise psycopg.OperationalError('synthetic follow-up outage')
   with orig(*args,**kw)as c:yield c
   if not kw.get('read_snapshot'):
    state['committed']=True;raise psycopg.OperationalError('synthetic create post-commit loss')
  with patch.object(web,'_principal',side_effect=unavailable):r=self.send(q,'tambah',v)
  self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text);self.assertIn(v['aset'],r.text);self.assertIn('fieldset disabled',r.text)
  self.assertEqual(self.send(q,'tambah',v).status_code,303)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.audit_penawaran_aset_kandidat WHERE penawaran_id=%s',(q,)).fetchone(),(1,))

if __name__=='__main__':unittest.main(verbosity=2)
