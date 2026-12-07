"""User-entry request identity across quotes, orders and cash posting."""
import sys,unittest,re
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).parent))
from penawaran_fixture import *
from app import web,aset_request_gate

class RequestHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect);cls.env=environment_penawaran(cls.connect);cls.env.__enter__();cls.client=TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')
 @classmethod
 def tearDownClass(cls):cls.client.close();cls.env.__exit__(None,None,None);cls.scope.__exit__(None,None,None)
 def quote(self,key=None,role=A):
  d=quote_data(self.connect,role);d['nilai']=str(int(d['nilai'])//100)
  return uuid4(),dict(csrf=CSRF,company=str(TA if role==A else TB),permintaan=str(key or uuid4()),event=str(uuid4()),revisi='0')|d
 def quote_send(self,q,v,client=None,tenant='a'):
  return(client or self.client).post(f'/penawaran-aset/{q}/aksi/tambah',data=v,headers=headers(tenant),follow_redirects=False)
 def dp(self,key):
  order,_=acquisition(self.connect);d=event_data('dp');d['jumlah']=str(int(d['jumlah'])//100)
  v=dict(csrf=CSRF,company=str(TA),permintaan=str(key),fingerprint='',event=str(uuid4()),asal='',aksi='pratinjau')|d
  r=self.client.post(f'/pembelian-aset/{order}/aksi/dp',data=v,headers=headers(),follow_redirects=False);self.assertEqual(r.status_code,200,r.text)
  v['fingerprint']=re.search('name="fingerprint" value="([0-9a-f]{64})"',r.text).group(1);v['aksi']='simpan';return order,v
 def pay_send(self,order,v,client=None):return(client or self.client).post(f'/pembelian-aset/{order}/aksi/dp',data=v,headers=headers(),follow_redirects=False)
 def test_01_quote_key_cannot_create_order_or_payment(self):
  key=uuid4();q,v=self.quote(key);self.assertEqual(self.quote_send(q,v).status_code,303)
  asset=asset_only(self.connect);o=uuid4();form=dict(csrf=CSRF,company=str(TA),permintaan=str(key),aset=str(asset),pemasok=str(SUPA),jenis='langsung',tanggal='',referensi='direct-held',mata_uang='IDR')
  self.assertEqual(self.client.post(f'/pembelian-aset/{o}/buat',data=form,headers=headers(),follow_redirects=False).status_code,409)
  order,dp=self.dp(key);before=ledger_fingerprint(self.connect);self.assertEqual(self.pay_send(order,dp).status_code,409);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_02_financial_key_cannot_create_quote_and_exact_retry_recovers(self):
  key=uuid4();order,v=self.dp(key);orig=web._principal
  @contextmanager
  def dropped(*args,**kw):
   with orig(*args,**kw)as c:yield c
   if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic lost response after commit')
  with patch.object(web,'_principal',side_effect=dropped):r=self.pay_send(order,v)
  self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text)
  r=self.client.get('/pembelian-aset/status/'+str(key),headers=headers());self.assertIn('Permintaan tersimpan',r.text)
  before=ledger_fingerprint(self.connect);self.assertEqual(self.pay_send(order,v).status_code,303)
  q,values=self.quote(key);self.assertEqual(self.quote_send(q,values).status_code,409);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_03_lost_conversion_response_root_child_claims_once(self):
  q=uuid4();quote_store(self.connect,q,'tambah',quote_data(self.connect));quote_store(self.connect,q,'setujui',dict(alasan='Synthetic approve'),1)
  key=uuid4();v=dict(csrf=CSRF,company=str(TA),permintaan=str(key),event=str(uuid4()),revisi='2',perolehan=str(uuid4()),tanggal='10-01-2026',referensi='PO lost response',alasan='Synthetic convert');url=f'/penawaran-aset/{q}/aksi/pesan';orig=web._principal
  @contextmanager
  def dropped(*args,**kw):
   with orig(*args,**kw)as c:yield c
   if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic conversion loss')
  with patch.object(web,'_principal',side_effect=dropped):r=self.client.post(url,data=v,headers=headers(),follow_redirects=False)
  self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text)
  for _ in range(2):self.assertEqual(self.client.post(url,data=v,headers=headers(),follow_redirects=False).status_code,303)
  with self.connect(A)as c:
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.asal_pesanan_aset_kandidat WHERE penawaran_id=%s',(q,)).fetchone(),(1,))
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.request_aset_kandidat WHERE permintaan_id=%s',(key,)).fetchone(),(1,))
  self.assertEqual(self.client.post(url,data=v|dict(referensi='different payload'),headers=headers(),follow_redirects=False).status_code,409)
 def test_04_concurrent_user_requests_quote_vs_cash_one_winner(self):
  key=uuid4();q,qv=self.quote(key);order,pv=self.dp(key);barrier=Barrier(2)
  def run(which):
   with TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')as c:
    barrier.wait();return(self.quote_send(q,qv,c)if which else self.pay_send(order,pv,c)).status_code
  with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(run,(0,1))),[303,409])
 def test_05_two_tenant_same_request_key_allowed_and_hidden(self):
  key=uuid4();qa,va=self.quote(key);qb,vb=self.quote(key,B)
  self.assertEqual(self.quote_send(qa,va).status_code,303);self.assertEqual(self.quote_send(qb,vb,tenant='b').status_code,303)
  self.assertEqual(self.client.get('/penawaran-aset/'+str(qa),headers=headers('b')).status_code,404)
 def test_06_request_catalog_drift_fails_all_entry_gates(self):
  with patch.object(aset_request_gate,'EXPECTED','0'*64):
   for url in ('/aset-tetap','/pembelian-aset','/penawaran-aset'):self.assertEqual(self.client.get(url,headers=headers()).status_code,503)

 def test_07_rollback_gates_off_preserves_claims_audit_and_ledger(self):
  key=uuid4();q,qv=self.quote(key);self.assertEqual(self.quote_send(q,qv).status_code,303)
  order,pv=self.dp(uuid4());before=ledger_fingerprint(self.connect)
  with self.connect()as c:claims=c.execute('SELECT to_jsonb(x)FROM lajur.request_aset_kandidat x ORDER BY to_jsonb(x)::text').fetchall()
  flags={'LAJUR_ASET_REGISTER_ENABLED':'0','LAJUR_ASET_NONSTOK_CANDIDATE_ENABLED':'0','LAJUR_ASET_PENAWARAN_CANDIDATE_ENABLED':'0'}
  with patch.dict(os.environ,flags):
   self.assertEqual(self.quote_send(q,qv).status_code,404);self.assertEqual(self.pay_send(order,pv).status_code,404)
   for path in ('/aset-tetap','/pembelian-aset','/penawaran-aset'):self.assertEqual(self.client.get(path,headers=headers()).status_code,404)
  with self.connect()as c:self.assertEqual(c.execute('SELECT to_jsonb(x)FROM lajur.request_aset_kandidat x ORDER BY to_jsonb(x)::text').fetchall(),claims)
  self.assertEqual(ledger_fingerprint(self.connect),before)
  self.assertIn('Permintaan tersimpan',self.client.get('/penawaran-aset/status/'+str(key),headers=headers()).text)

if __name__=='__main__':unittest.main(verbosity=2)
