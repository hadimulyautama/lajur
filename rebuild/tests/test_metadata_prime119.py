"""Owned-snapshot priming must not replace any ready verdict or write boundary."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from psycopg.pq import TransactionStatus
from app import catalogue_reads118 as product,catalogue_projection111 as projection,next110_startup as current
from app.read_snapshot95 import ReadSnapshot
from app.health_catalogue import _key
CONTEXT="SELECT current_setting('transaction_isolation')='repeatable read'AND current_setting('transaction_read_only')='on'"
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchone(self):return self.rows[0]if self.rows else None
 def fetchall(self):return self.rows
class Raw:
 def __init__(self):self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS);self.calls=[];self.present=(True,);self.context=(True,);self.bad_projection=False;self.value='a'*64;self.selected={}
 def __enter__(self):return self
 def __exit__(self,*args):return None
 def execute(self,q,p=None,**kw):
  self.calls.append(q)
  if q==CONTEXT:return Cursor([self.context])
  if q==current.FOOTPRINT:return Cursor([self.present])
  if q==product.QUERY:
   rows=[(key,self.value)for key in self.selected]
   return Cursor(rows[:-1]if self.bad_projection else rows)
  if q.startswith('SET LOCAL'):return Cursor([])
  raise AssertionError(q[:100])
class Prime(unittest.TestCase):
 def context(self):
  raw=Raw();snapshot=ReadSnapshot(raw)
  raw.selected=projection.spec(tuple(sorted(snapshot.allowed)))[0]
  return raw,snapshot
 def test_first_prime_batches_rows_once_then_reuses_owned_snapshot(self):
  raw,c=self.context()
  with patch('app.public_probes116.fill'),c:
   self.assertTrue(product.prime_current(c));self.assertTrue(product.prime_current(c))
   self.assertEqual(raw.calls.count(product.QUERY),1)
   self.assertEqual(len(c.rows),len(raw.selected)+1)
  self.assertEqual(c.rows,{})
 def test_false_footprint_preserves_original_legacy_path(self):
  raw,c=self.context();raw.present=(False,)
  with patch('app.public_probes116.fill'),c:
   self.assertFalse(product.prime_current(c));self.assertNotIn(product.QUERY,raw.calls)
 def test_no_read_or_promotion_for_writer_preview_or_unentered_scope(self):
  raw,c=self.context();self.assertFalse(product.prime_current(c));self.assertEqual(raw.calls,[])
  self.assertFalse(product.prime_current(raw));self.assertEqual(raw.calls,[])
 def test_wrong_transaction_and_malformed_presence_fail_closed(self):
  for target in('transaction','presence'):
   raw,c=self.context()
   if target=='transaction':raw.context=(False,)
   else:raw.present=(1,)
   with patch('app.public_probes116.fill'),c:
    self.assertRaises(ValueError,product.prime_current,c)
    self.assertFalse(c._reusable);self.assertEqual(c.rows,{})
 def test_partial_projection_clears_reuse_instead_of_creating_ready_verdict(self):
  raw,c=self.context();raw.bad_projection=True
  with patch('app.public_probes116.fill'),c:
   self.assertRaises(ValueError,product.prime_current,c)
   self.assertEqual(c.rows,{});self.assertFalse(c._reusable)
 def test_priming_retains_actual_wrong_hash_for_original_validator_to_reject(self):
  raw,c=self.context();raw.value='f'*64
  with patch('app.public_probes116.fill'),c:
   self.assertTrue(product.prime_current(c))
   key=next(iter(raw.selected.values()))
   self.assertEqual(c.execute(key[0]).fetchone(),('f'*64,))
   self.assertNotEqual(c.execute(key[0]).fetchone(),('a'*64,))
 def test_transaction_escape_disables_and_next_request_reads_again(self):
  raw,c=self.context()
  with patch('app.public_probes116.fill'),c:
   self.assertTrue(product.prime_current(c));c.execute("SET LOCAL statement_timeout='3s'")
   self.assertFalse(product.prime_current(c));self.assertFalse(c._reusable)
  raw2,c2=self.context()
  with patch('app.public_probes116.fill'),c2:self.assertTrue(product.prime_current(c2))
  self.assertEqual(raw2.calls.count(product.QUERY),1)
if __name__=='__main__':unittest.main()
