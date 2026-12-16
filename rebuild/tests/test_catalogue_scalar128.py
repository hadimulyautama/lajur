"""Only new exact schema76 scalar metadata path; epoch120 guards reused."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import catalogue_reads118 as m,catalogue_epoch120 as reuse,next110_startup as current
from app.health_catalogue import _key
from test_catalogue_epoch120 import Raw,row
K=_key(current.REGISTRY_SQL,None);V=(current.REGISTRY_SHA,)
class Scalar(unittest.TestCase):
 def setUp(self):
  reuse.clear();self.calls=0
  self.expected=patch.object(reuse,'_expected',return_value={K:V[0]});self.expected.start()
  self.request=patch.object(m.prior,'request',return_value=None);self.request.start()
 def tearDown(self):
  self.request.stop();self.expected.stop();reuse.clear()
 def cat(self,rows=None,value=V,allowed=True,disabled=False):
  owner=self
  class Connection(Raw):
   def execute(self,q,p=None):
    if q==current.REGISTRY_SQL:
     owner.calls+=1
     if isinstance(value,Exception):raise value
     return SimpleNamespace(fetchone=lambda:value)
    return super().execute(q,p)
  return SimpleNamespace(connection=Connection(rows),_reusable=True,_global_catalogue_reuse_disabled=disabled,rows={},allowed={K}if allowed else set())
 def test_exact_success_reuses_only_hash_with_owned_row_dicts(self):
  a,b=self.cat(),self.cat();m.fill(a,K);m.fill(b,K)
  self.assertEqual(self.calls,1);self.assertEqual(a.rows,{K:V});self.assertEqual(b.rows,{K:V});self.assertIsNot(a.rows,b.rows)
 def test_other_or_unallowed_queries_remain_unhandled(self):
  a,b=self.cat(),self.cat(allowed=False);m.fill(a,('SELECT business balance','null'));m.fill(b,K)
  self.assertEqual(self.calls,0);self.assertEqual(a.rows,{});self.assertEqual(b.rows,{})
 def test_mismatched_or_null_hash_is_not_published(self):
  for v in((None,),('0'*64,)):
   a,b=self.cat(value=v),self.cat(value=v);m.fill(a,K);m.fill(b,K)
   self.assertEqual(a.rows,{K:v});self.assertEqual(b.rows,{K:v});self.assertEqual(len(reuse._ENTRIES),0)
  self.assertEqual(self.calls,4)
 def test_incomplete_result_fails_without_caching(self):
  a=self.cat(value=None)
  self.assertRaises(ValueError,m.fill,a,K);self.assertEqual(a.rows,{});self.assertEqual(len(reuse._ENTRIES),0)
 def test_failure_releases_cohort_and_recovers_by_full_query(self):
  self.assertRaises(ValueError,m.fill,self.cat(value=ValueError('owned fault')),K)
  a=self.cat();m.fill(a,K);self.assertEqual(a.rows,{K:V});self.assertEqual(self.calls,2)
 def test_role_and_wal_changes_are_separate(self):
  for c in(self.cat(),self.cat([row(**{'1':'role_b','2':'role_b'})]),self.cat([row(**{'5':'0/ABD'})])):m.fill(c,K);self.assertEqual(c.rows,{K:V})
  self.assertEqual(self.calls,3)
 def test_mutable_preview_optout_still_reads_every_time(self):
  a,b=self.cat(disabled=True),self.cat(disabled=True);m.fill(a,K);m.fill(b,K)
  self.assertEqual(self.calls,2);self.assertEqual(len(reuse._ENTRIES),0)
if __name__=='__main__':unittest.main()
