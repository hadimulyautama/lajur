"""Traceable receipt evidence → explicit recognition, with synthetic PostgreSQL."""
import sys,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
sys.path.insert(0,str(Path(__file__).parent))
from penerimaan_fixture import *
from app import aset_penerimaan

class Acceptance(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.scope.__exit__(None,None,None)
 def order(self):
  order,asset=acquisition(self.connect);mark_arrived(self.connect,order);return order,asset
 def ready(self):
  order,asset=self.order();proof,data,event,key=record_document(self.connect,order);accept_document(self.connect,order,proof)
  return order,asset,proof
 def recognize(self,order,proof,**change):return post_event(self.connect,order,'akui',event_data('akui',penerimaan_id=str(proof),**change))[0]
 def state(self,order,proof):
  with self.connect(A)as c:return aset_penerimaan.get(c,order,proof)
 def test_01_arrival_alone_and_dp_never_create_evidence_or_recognition(self):
  order,asset=self.order();before=ledger_fingerprint(self.connect)
  with self.assertRaises(psycopg.Error):self.recognize(order,uuid4())
  self.assertEqual(ledger_fingerprint(self.connect),before)
  post_event(self.connect,order,'dp',event_data('dp'))
  with self.connect(A)as c:
   self.assertEqual(c.execute('SELECT count(*)FROM lajur.bukti_penerimaan_aset_kandidat WHERE perolehan_id=%s',(order,)).fetchone(),(0,));self.assertEqual(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone(),(None,))
 def test_02_draft_accept_unknown_then_explicit_review_and_fk(self):
  order,asset=self.order();before=ledger_fingerprint(self.connect);proof,_,_,_=record_document(self.connect,order)
  with self.assertRaises(psycopg.Error):self.recognize(order,proof)
  accept_document(self.connect,order,proof,clear=False)
  with self.assertRaises(psycopg.Error):self.recognize(order,proof)
  self.assertEqual(ledger_fingerprint(self.connect),before)
  evidence_action(self.connect,order,proof,'review',dict(penguasaan='terverifikasi_skenario',tanggal_penguasaan='2026-02-14',referensi_review='Explicit correction of unclear control, fixture only'),2)
  with self.assertRaises(psycopg.Error):self.recognize(order,proof,tanggal='2026-02-13')
  event=self.recognize(order,proof,tanggal='2026-02-16')
  with self.connect(A)as c:
   row=c.execute('SELECT e.penerimaan_id,e.penerimaan_audit_id,a.revisi,j.tanggal FROM lajur.event_nonstok_kandidat e JOIN lajur.audit_penerimaan_aset_kandidat a ON(a.perusahaan_id,a.bukti_id,a.id)=(e.perusahaan_id,e.penerimaan_id,e.penerimaan_audit_id)JOIN lajur.jurnal j ON j.id=e.jurnal_id WHERE e.id=%s',(event,)).fetchone()
   self.assertEqual((row[0],row[2],row[3]),(proof,3,date(2026,2,16)))
   self.assertEqual(c.execute('SELECT tanggal_tiba,tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone(),(date(2026,2,10),None))
 def test_03_unknown_tax_cost_interest_held_even_accepted_evidence(self):
  order,asset,proof=self.ready();before=ledger_fingerprint(self.connect)
  for values in ({'scope_pajak':''},{'scope_pajak':'bebas_ppn'},{'biaya':'1'},{'bunga':'unknown'}):
   with self.assertRaises(psycopg.Error):self.recognize(order,proof,**values)
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_04_active_recognition_blocks_review_and_revocation(self):
  order,asset,proof=self.ready();self.recognize(order,proof);before=ledger_fingerprint(self.connect)
  for action,data in [('cabut',dict(alasan='wrong document')),('review',dict(penguasaan='belum_jelas',tanggal_penguasaan='',referensi_review='new uncertainty'))]:
   with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,action,data,2)
  self.assertEqual(ledger_fingerprint(self.connect),before);self.assertEqual(self.state(order,proof)['audit']['revisi'],2)
 def test_05_reversal_then_review_new_version_preserves_original_fk(self):
  order,asset,proof=self.ready();invoice=event_data('akui',penerimaan_id=str(proof));event,key,fp=post_event(self.connect,order,'akui',invoice)
  with self.connect(A)as c:old_audit=c.execute('SELECT penerimaan_audit_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(event,)).fetchone()[0]
  post_event(self.connect,order,'balik',event_data('balik'),source=event)
  evidence_action(self.connect,order,proof,'review',dict(penguasaan='terverifikasi_skenario',tanggal_penguasaan='2026-02-17',referensi_review='Audited corrected control after reversal'),2)
  new=post_event(self.connect,order,'akui',invoice|dict(tanggal='2026-02-18',bukti='RECOGNITION-CORRECT-'+str(uuid4())))[0]
  with self.connect(A)as c:
   self.assertEqual(c.execute('SELECT penerimaan_audit_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(event,)).fetchone(),(old_audit,))
   self.assertNotEqual(c.execute('SELECT penerimaan_audit_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(new,)).fetchone(),(old_audit,))
   self.assertEqual(c.execute('SELECT revisi FROM lajur.audit_penerimaan_aset_kandidat WHERE id=%s',(old_audit,)).fetchone(),(2,))
 def test_06_document_replacement_requires_revoked_or_rejected_source(self):
  order,asset,proof=self.ready();old=self.state(order,proof)['bukti'];newid=uuid4()
  with self.assertRaises(psycopg.Error):record_document(self.connect,order,ident=newid,mengganti=str(proof))
  evidence_action(self.connect,order,proof,'cabut',dict(alasan='Source document corrected'),2)
  new,_,_,_=record_document(self.connect,order,ident=newid,mengganti=str(proof));accept_document(self.connect,order,new)
  self.assertEqual(self.state(order,proof)['bukti'],old);self.assertEqual(self.state(order,new)['bukti']['mengganti_id'],str(proof))
 def test_07_duplicate_digest_and_request_retry_do_not_duplicate_evidence(self):
  order,asset=self.order();proof,data,event,key=record_document(self.connect,order);before=ledger_fingerprint(self.connect)
  self.assertEqual(evidence_action(self.connect,order,proof,'catat',data,event=event,key=key)[0],event)
  with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,'catat',data|dict(nomor='changed'),event=event,key=key)
  with self.assertRaises(psycopg.Error):record_document(self.connect,order,digest=data['digest'])
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_08_wrong_acquisition_and_two_tenant_evidence_denied(self):
  order,asset,proof=self.ready();other,_=self.order();b,basset=acquisition(self.connect,role=B,arrived=True)
  for source_order,source_proof in ((other,proof),(order,evidence_id(b))):
   with self.assertRaises(psycopg.Error):self.recognize(source_order,source_proof)
  with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,'cabut',dict(alasan='tenant B'),2,role=B)
  with self.connect(B)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.bukti_penerimaan_aset_kandidat WHERE id=%s',(proof,)).fetchone(),(0,))
 def test_09_stale_preview_after_review_is_held(self):
  order,asset,proof=self.ready();data=event_data('akui',penerimaan_id=str(proof));event,snap,fp=preview_event(self.connect,order,'akui',data)
  evidence_action(self.connect,order,proof,'review',dict(penguasaan='terverifikasi_skenario',tanggal_penguasaan='2026-02-12',referensi_review='New source review version'),2)
  with self.assertRaises(psycopg.Error):post_event(self.connect,order,'akui',data,event=event,fp=fp)
  self.recognize(order,proof)
 def test_10_concurrent_recognition_and_revoke_one_safe_result(self):
  order,asset,proof=self.ready();data=event_data('akui',penerimaan_id=str(proof));event,snap,fp=preview_event(self.connect,order,'akui',data);barrier=Barrier(2)
  def run(financial):
   barrier.wait()
   try:
    if financial:post_event(self.connect,order,'akui',data,event=event,fp=fp)
    else:evidence_action(self.connect,order,proof,'cabut',dict(alasan='race'),2)
    return 'saved'
   except psycopg.Error:return 'held'
  with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(run,(0,1))),['saved','held'])
  with self.connect(A)as c:
   active=c.execute("SELECT count(*)FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s AND jenis='akui'",(order,)).fetchone()[0]
   self.assertEqual(self.state(order,proof)['audit']['status'],'diterima'if active else'dicabut')
 def test_11_concurrent_two_acceptances_only_one_active(self):
  order,asset=self.order();a,*_=record_document(self.connect,order);b,*_=record_document(self.connect,order);barrier=Barrier(2)
  def run(proof):
   barrier.wait()
   try:accept_document(self.connect,order,proof);return 'saved'
   except psycopg.Error:return 'held'
  with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(run,(a,b))),['saved','held'])
 def test_12_cross_route_request_cannot_be_reused_for_evidence_or_cash(self):
  order,asset=self.order();proof,data,event,key=record_document(self.connect,order)
  with self.assertRaises(psycopg.Error):post_event(self.connect,order,'dp',event_data('dp'),key=key)
  dp,otherkey,fp=post_event(self.connect,order,'dp',event_data('dp'))
  with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,'terima',dict(penguasaan='belum_jelas',tanggal_penguasaan='',referensi_review='unknown'),1,key=otherkey)
 def test_13_closed_period_does_not_shift_dates_or_bypass_proof(self):
  order,asset=self.order();proof,_,_,_=record_document(self.connect,order)
  with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
  try:
   before=ledger_fingerprint(self.connect);accept_document(self.connect,order,proof)
   with self.assertRaises(psycopg.Error):self.recognize(order,proof)
   self.assertEqual(ledger_fingerprint(self.connect),before)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
 def test_14_invalid_fact_dates_and_implicit_control_date_rejected(self):
  order,asset=self.order()
  for change in ({'tanggal_serah_terima':'2099-01-01'},{'tanggal_diterima':'2026-02-01'},{'tanggal_mulai':'2026-02-12'}):
   with self.assertRaises(psycopg.Error):record_document(self.connect,order,**change)
  proof,_,_,_=record_document(self.connect,order)
  for data in (dict(penguasaan='belum_jelas',tanggal_penguasaan='2026-02-12',referensi_review='unknown'),dict(penguasaan='terverifikasi_skenario',tanggal_penguasaan='',referensi_review='missing explicit date')):
   with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,'terima',data,1)
 def test_15_runtime_cannot_mutate_evidence_or_audit(self):
  for table in ('bukti_penerimaan_aset_kandidat','audit_penerimaan_aset_kandidat'):
   with self.connect(A)as c:
    with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('DELETE FROM lajur.'+table)

 def test_16_uuid_text_variants_cannot_bypass_active_typed_proof_guard(self):
  for variant in ('upper','braced','hex'):
   order,asset,proof=self.ready();text=str(proof).upper()if variant=='upper'else'{'+str(proof)+'}'if variant=='braced'else proof.hex
   event=post_event(self.connect,order,'akui',event_data('akui',penerimaan_id=text))[0]
   with self.connect(A)as c:self.assertEqual(c.execute('SELECT penerimaan_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(event,)).fetchone(),(proof,))
   before=ledger_fingerprint(self.connect)
   for action,data in [('cabut',dict(alasan='must still reject typed source')),('review',dict(penguasaan='belum_jelas',tanggal_penguasaan='',referensi_review='must still reject typed source'))]:
    with self.assertRaises(psycopg.Error):evidence_action(self.connect,order,proof,action,data,2)
   self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_17_same_file_digest_metadata_correction_preserves_document_lineage(self):
  order,asset=self.order();proof,data,_,_=record_document(self.connect,order,tanggal_serah_terima='2026-02-11')
  before=self.state(order,proof)['bukti'];evidence_action(self.connect,order,proof,'tolak',dict(alasan='Wrong handover metadata; original file unchanged'),1)
  corrected,_,_,_=record_document(self.connect,order,digest=data['digest'],mengganti=str(proof),tanggal_serah_terima='2026-02-12')
  accept_document(self.connect,order,corrected);self.recognize(order,corrected)
  self.assertEqual(self.state(order,proof)['bukti'],before)
  new=self.state(order,corrected)['bukti'];self.assertEqual((new['digest'],new['dokumen_akar_id'],new['mengganti_id']),(data['digest'],str(proof),str(proof)))

if __name__=='__main__':unittest.main(verbosity=2)
