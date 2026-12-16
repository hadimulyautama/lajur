"""Independent invariants for bounded bank proof selection; no posting tests."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import rekonsiliasi_bank_api as api
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchall(self):return self.rows
class Read:
 def __init__(self,allocations,bank=200,journal=180,used_bank=10,used_journal=20,valid=True):
  self.calls=[];self.bank=bank;self.journal=journal;self.used_bank=used_bank;self.used_journal=used_journal;self.valid=valid;self.day=date(2026,12,16)
  self.banks=list(dict.fromkeys(p['baris_bank']for p in allocations));self.journals=list(dict.fromkeys((p['jurnal'],p['urutan'])for p in allocations))
 def execute(self,q,args):
  self.calls.append((q,args))
  if q.startswith('SELECT id,tanggal'):return Cursor([(v,self.day,'reference','bank',self.bank)for v in self.banks])
  if q.startswith('SELECT b.jurnal_id'):return Cursor([(v,o,self.day,'journal',self.journal)for v,o in self.journals])
  if q.startswith('SELECT day,'):return Cursor([(self.day,self.valid)])
  if q.startswith('SELECT x.baris_bank_id'):return Cursor([(v,self.used_bank)for v in self.banks])
  if q.startswith('SELECT x.jurnal_id'):return Cursor([(v,o,self.used_journal)for v,o in self.journals])
  raise AssertionError('Unrecognized or unbounded read: '+q)
class BankRead(unittest.TestCase):
 def setUp(self):
  self.a=patch.object(api.reader,'require_snapshot').start();self.b=patch.object(api.reader,'read',return_value=dict(aktif=True,revisi=3)).start()
  self.addCleanup(patch.stopall)
 def selection(self,n=1,amount=30):
  return[dict(baris_bank=str(uuid4()),jurnal=str(uuid4()),urutan=1,jumlah_minor=amount)for _ in range(n)]
 def test_fifty_pairs_have_constant_five_reads_and_correct_remainders(self):
  p=self.selection(50);c=Read(p);rows=api.review(c,'1110',3,p)
  self.assertEqual(len(c.calls),5);self.assertEqual(len(rows),50)
  self.assertTrue(all(r['bank_sisa_sebelum']==190 and r['bank_sisa_sesudah']==160 and r['jurnal_sisa_sebelum']==160 and r['jurnal_sisa_sesudah']==130 for r in rows))
  self.a.assert_called_once_with(c)
 def test_shared_bank_capacity_is_subtracted_for_total_selection_once(self):
  p=self.selection(2,amount=40);p[1]['baris_bank']=p[0]['baris_bank'];c=Read(p)
  rows=api.review(c,'1110',3,p)
  self.assertTrue(all(r['bank_sisa_sesudah']==110 for r in rows));self.assertEqual(len(c.calls),5)
  self.assertEqual(len(c.calls[0][1][1]),1)
 def test_shared_journal_line_capacity_cannot_be_exceeded(self):
  p=self.selection(2,amount=90);p[1]['jurnal']=p[0]['jurnal'];c=Read(p)
  with self.assertRaisesRegex(ValueError,'melebihi'):api.review(c,'1110',3,p)
 def test_duplicate_edge_rejected_before_evidence_queries(self):
  p=self.selection();p.append(dict(p[0]));c=Read(p)
  with self.assertRaisesRegex(ValueError,'berulang'):api.review(c,'1110',3,p)
  self.assertEqual(c.calls,[])
 def test_foreign_archived_or_missing_bank_is_not_recoverable_from_client_ids(self):
  p=self.selection();c=Read(p);c.banks=[]
  with self.assertRaisesRegex(ValueError,'tidak tersedia'):api.review(c,'1110',3,p)
  self.assertEqual(len(c.calls),2)
 def test_mismatched_direction_or_zero_journal_is_refused(self):
  for amount in(-180,0):
   p=self.selection();c=Read(p,journal=amount)
   with self.assertRaisesRegex(ValueError,'arah'):api.review(c,'1110',3,p)
 def test_closed_period_refused_before_capacity_queries(self):
  p=self.selection();c=Read(p,valid=False)
  with self.assertRaisesRegex(ValueError,'periode'):api.review(c,'1110',3,p)
  self.assertEqual(len(c.calls),3)
 def test_revision_and_inactive_account_are_still_authoritative(self):
  p=self.selection();c=Read(p)
  for context in(dict(aktif=True,revisi=4),dict(aktif=False,revisi=3)):
   self.b.return_value=context
   with self.assertRaises(ValueError):api.review(c,'1110',3,p)
  self.assertEqual(c.calls,[])
 def test_negative_evidence_uses_absolute_remaining_capacity(self):
  p=self.selection();c=Read(p,bank=-200,journal=-180)
  rows=api.review(c,'1110',3,p);self.assertEqual(rows[0]['jurnal_sisa_sesudah'],130)
if __name__=='__main__':unittest.main()
