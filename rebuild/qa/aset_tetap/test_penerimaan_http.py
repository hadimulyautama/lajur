"""Typed evidence entry, acceptance, corrections and recognition through HTTP."""
import sys,unittest,re
from pathlib import Path
from fastapi.testclient import TestClient
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).parent))
from penerimaan_fixture import *
from app import aset_penerimaan_gate,web

class AcceptanceHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect);cls.env=environment_penawaran(cls.connect);cls.env.__enter__();cls.client=TestClient(app_penawaran(),base_url='https://asset-fixture.up.railway.app')
 @classmethod
 def tearDownClass(cls):cls.client.close();cls.env.__exit__(None,None,None);cls.scope.__exit__(None,None,None)
 def order(self):
  order,asset=acquisition(self.connect);mark_arrived(self.connect,order);return order,asset
 def values(self,rev=0,**data):return dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),revisi=str(rev))|data
 def send(self,order,proof,action,v):return self.client.post(f'/pembelian-aset/{order}/bukti/{proof}/aksi/{action}',data=v,headers=headers(),follow_redirects=False)
 def new(self,order):
  proof=uuid4();v=self.values(**document_data(proof));r=self.send(order,proof,'catat',v);self.assertEqual(r.status_code,303,r.text);return proof,v
 def accept(self,order,proof,clear=True):
  v=self.values(1,penguasaan='terverifikasi_skenario'if clear else'belum_jelas',tanggal_penguasaan='12-02-2026'if clear else'',referensi_review='Synthetic reviewer reference')
  self.assertEqual(self.send(order,proof,'terima',v).status_code,303);return v
 def finance_values(self,proof):
  data=event_data('akui',penerimaan_id=str(proof));data['jumlah']=str(int(data['jumlah'])//100)
  return dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),event=str(uuid4()),fingerprint='',asal='',aksi='pratinjau')|data
 def finance(self,order,v):return self.client.post(f'/pembelian-aset/{order}/aksi/akui',data=v,headers=headers(),follow_redirects=False)
 def test_01_blank_form_arrival_not_bast_create_nonposting(self):
  order,asset=self.order();before=ledger_fingerprint(self.connect);r=self.client.get(f'/pembelian-aset/{order}/bukti/baru',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('name="tanggal_serah_terima"',r.text);self.assertNotIn('name="tanggal_mulai"',r.text)
  proof,_=self.new(order);r=self.client.get(f'/pembelian-aset/{order}/bukti/{proof}',headers=headers());self.assertIn('Draf bukti',r.text);self.assertIn('Belum ditetapkan',r.text);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_02_accept_unknown_no_auto_date_then_review_explicit(self):
  order,asset=self.order();proof,_=self.new(order);self.accept(order,proof,False);before=ledger_fingerprint(self.connect)
  self.assertEqual(self.finance(order,self.finance_values(proof)).status_code,409)
  v=self.values(2,penguasaan='terverifikasi_skenario',tanggal_penguasaan='12-02-2026',referensi_review='Audited later clarification')
  self.assertEqual(self.send(order,proof,'review',v).status_code,303);self.assertEqual(ledger_fingerprint(self.connect),before)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone(),(None,))
 def test_03_explicit_recognition_records_fk_and_source_links(self):
  order,asset=self.order();proof,_=self.new(order);self.accept(order,proof);v=self.finance_values(proof)|dict(tanggal='16-02-2026');before=ledger_fingerprint(self.connect)
  r=self.finance(order,v);self.assertEqual(r.status_code,200,r.text);self.assertEqual(ledger_fingerprint(self.connect),before)
  v['fingerprint']=re.search('name="fingerprint" value="([0-9a-f]{64})"',r.text).group(1);v['aksi']='simpan'
  self.assertEqual(self.finance(order,v).status_code,303)
  r=self.client.get('/pembelian-aset/'+str(order),headers=headers());self.assertIn('Bukti pengakuan tersimpan',r.text);self.assertIn('/bukti/'+str(proof),r.text)
  r=self.client.get(f"/pembelian-aset/{order}/jurnal/{v['event']}",headers=headers());self.assertIn('revisi tersimpan 2',r.text)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT penerimaan_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(UUID(v['event']),)).fetchone(),(proof,));self.assertEqual(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone(),(None,))
 def test_04_unknown_tax_charges_held_with_accepted_evidence(self):
  order,asset=self.order();proof,_=self.new(order);self.accept(order,proof);before=ledger_fingerprint(self.connect)
  for change in ({'scope_pajak':''},{'bunga':'1'},{'biaya':'unknown'}):self.assertEqual(self.finance(order,self.finance_values(proof)|change).status_code,409)
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_05_response_lost_create_receipt_retry_once(self):
  order,asset=self.order();proof=uuid4();v=self.values(**document_data(proof));orig=web._principal
  @contextmanager
  def dropped(*args,**kw):
   with orig(*args,**kw)as c:yield c
   if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic evidence post-commit loss')
  with patch.object(web,'_principal',side_effect=dropped):r=self.send(order,proof,'catat',v)
  self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text)
  r=self.client.get(f"/pembelian-aset/{order}/bukti/status/{v['permintaan']}",headers=headers());self.assertIn('Permintaan tersimpan',r.text)
  self.assertEqual(self.send(order,proof,'catat',v).status_code,303)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.audit_penerimaan_aset_kandidat WHERE bukti_id=%s',(proof,)).fetchone(),(1,))
 def test_06_auth_csrf_company_tenant_and_date_injection(self):
  order,asset=self.order();proof=uuid4();v=self.values(**document_data(proof));url=f'/pembelian-aset/{order}/bukti'
  self.assertEqual(self.client.get(url).status_code,401);self.assertEqual(self.client.get(url,headers=headers('b')).status_code,404)
  self.assertEqual(self.send(order,proof,'catat',v|dict(csrf='bad')).status_code,403)
  self.assertEqual(self.send(order,proof,'catat',v|dict(company=str(TB))).status_code,409)
  self.assertEqual(self.send(order,proof,'catat',v|dict(tanggal_mulai='2026-02-12')).status_code,422)
 def test_07_duplicate_digest_payload_conflict_and_stale_revision(self):
  order,asset=self.order();proof,v=self.new(order);self.assertEqual(self.send(order,proof,'catat',v|dict(nomor='changed')).status_code,409)
  self.assertEqual(self.send(order,uuid4(),'catat',v|dict(permintaan=str(uuid4()),event=str(uuid4()))).status_code,409)
  self.accept(order,proof)
  self.assertEqual(self.send(order,proof,'cabut',self.values(1,alasan='stale')).status_code,409)
 def test_08_active_recognition_review_and_revoke_held(self):
  order,asset=self.order();proof,_=self.new(order);self.accept(order,proof);v=self.finance_values(proof);r=self.finance(order,v);v['fingerprint']=re.search('name="fingerprint" value="([0-9a-f]{64})"',r.text).group(1);v['aksi']='simpan';self.finance(order,v);before=ledger_fingerprint(self.connect)
  r=self.send(order,proof,'cabut',self.values(2,alasan='Cannot edit historical source'));self.assertEqual(r.status_code,409);self.assertIn('Cannot edit historical source',r.text);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_09_gate_off_catalog_drift_write_off_retains_form(self):
  order,asset=self.order();proof=uuid4();v=self.values(**document_data(proof))
  with patch.object(aset_penerimaan_gate,'EXPECTED','0'*64):self.assertEqual(self.client.get(f'/pembelian-aset/{order}/bukti',headers=headers()).status_code,503)
  with patch.dict(os.environ,{'LAJUR_ASET_NONSTOK_CANDIDATE_WRITE_ENABLED':'0'}):
   r=self.send(order,proof,'catat',v);self.assertEqual(r.status_code,503);self.assertIn(v['nomor'],r.text)
 def test_10_both_fact_dates_and_control_required_explicit_no_default(self):
  order,asset=self.order();proof,_=self.new(order)
  for control,day in (('belum_jelas','12-02-2026'),('terverifikasi_skenario','')):
   r=self.send(order,proof,'terima',self.values(1,penguasaan=control,tanggal_penguasaan=day,referensi_review='date must be explicit'));self.assertEqual(r.status_code,409)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.audit_penerimaan_aset_kandidat WHERE bukti_id=%s',(proof,)).fetchone(),(1,))

if __name__=='__main__':unittest.main(verbosity=2)
