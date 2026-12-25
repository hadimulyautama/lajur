"""New metadata-cohort behavior only; existing120 boundary proofs are reused."""
import sys,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import catalogue_reads118 as m,catalogue_epoch120 as reuse
from test_catalogue_epoch120 import Raw,row,K,V

class Cohort(unittest.TestCase):
 def setUp(self):
  reuse.clear();self.count=0;self.guard=threading.Lock()
  self.expected=patch.object(reuse,'_expected',return_value={K:frozenset({V[0]})});self.expected.start()
  self.request=patch.object(m.prior,'request',return_value=({'scope':K},('owned',)));self.request.start()
 def tearDown(self):
  self.request.stop();self.expected.stop();reuse.clear()
 def cat(self,rows=None,fail=False):
  owner=self
  class Connection(Raw):
   def execute(self,q,p=None):
    if q==m.QUERY:
     with owner.guard:owner.count+=1
     time.sleep(.03)
     if fail:raise ValueError('Owned test hash failure')
     return SimpleNamespace(fetchall=lambda:[('scope',V[0])])
    return super().execute(q,p)
  return SimpleNamespace(connection=Connection(rows),_reusable=True,rows={},allowed={K})
 def load(self,c):m.fill(c,K);return c.rows
 def test_one_fill_serves_simultaneous_same_marker_without_sharing_row_dict(self):
  cats=[self.cat()for _ in range(5)]
  with ThreadPoolExecutor(max_workers=5)as pool:values=list(pool.map(self.load,cats))
  self.assertEqual(self.count,1);self.assertTrue(all(v=={K:V}for v in values))
  self.assertEqual(len({id(v)for v in values}),5)
 def test_role_and_catalogue_change_still_require_their_own_full_hash(self):
  a,b,c=self.cat(),self.cat([row(**{'1':'role_b','2':'role_b'})]),self.cat([row(**{'4':'b'*64})])
  with ThreadPoolExecutor(max_workers=3)as pool:values=list(pool.map(self.load,[a,b,c]))
  self.assertEqual(self.count,3);self.assertTrue(all(v=={K:V}for v in values))
 def test_failed_leader_releases_lock_and_does_not_publish_failure(self):
  failed=self.cat(fail=True)
  self.assertRaises(ValueError,self.load,failed);self.assertEqual(failed.rows,{})
  self.assertEqual(self.load(self.cat()),{K:V});self.assertEqual(self.count,2)
 def test_bounded_wait_falls_back_to_complete_original_validation(self):
  class Busy:
   def acquire(self,**kw):return False
   def release(self):raise AssertionError('Never release an unowned lock')
  with patch.object(m,'_COHORT_LOCK',Busy()):self.assertEqual(self.load(self.cat()),{K:V})
  self.assertEqual(self.count,1)
 def test_fork_does_not_wait_on_a_parent_lock_or_reuse_parent_hash(self):
  class Parent:
   def acquire(self,**kw):raise AssertionError('Inherited lock must be ignored')
  with patch.object(m,'_COHORT_LOCK',Parent()),patch.object(m.os,'getpid',return_value=m._COHORT_PID+1):
   self.assertEqual(self.load(self.cat()),{K:V});self.assertEqual(len(reuse._ENTRIES),0)
  self.assertEqual(self.count,1)
class Successor(unittest.TestCase):
 def test_successor_hash_is_reused_only_beside_fresh_matching_registries(self):
  key,query,footprint=m._successor();pin=next(iter(reuse._expected()[key]))
  good=('8c13fc2bf552e9daf54c79d2bd7653fe604ea1a73db35cfcd1c03f3043686442','71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206')
  def load(registries):
   seen=[]
   class Connection(Raw):
    def execute(self,q,p=None):
     seen.append(q)
     if q==m._SUCCESSOR_REGISTRIES:return SimpleNamespace(fetchone=lambda:registries)
     if q==query:return SimpleNamespace(fetchone=lambda:(pin,))
     return super().execute(q,p)
   cat=SimpleNamespace(connection=Connection(),_reusable=True,rows={footprint:(True,)},allowed={key})
   m.fill(cat,key);return cat.rows.get(key),query in seen
  reuse.clear()
  self.assertEqual(load(good),((pin,),True));self.assertEqual(load(good),((pin,),False))
  self.assertEqual(load(('0'*64,good[1])),(None,False));reuse.clear()
if __name__=='__main__':unittest.main()
