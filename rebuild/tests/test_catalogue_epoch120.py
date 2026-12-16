"""Delta security/capacity tests for conservative catalogue-only reuse."""
import asyncio,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace
from unittest.mock import patch
from app import catalogue_epoch120 as m
from psycopg.pq import TransactionStatus
K=('catalogue_hash','null');V=('a'*64,)
def row(**changes):
 r=['postgres','role_a','role_a','boot','10:10:','0/ABC',True,'repeatable read',True,True,True,'public','off','on','UTF8','ISO, MDY','1','{pg_catalog,public}','config','180007',True,'UTC','postgres','hex','C','C']
 for k,v in changes.items():r[int(k)]=v
 return tuple(r)
class Raw:
 def __init__(self,rows=None):
  self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS,host='owned',port=5432,dbname='postgres',user='role_a')
  self.rows=list(rows or[row()]);self.calls=0
 def execute(self,q,p=None):
  assert q==m.STAMP;self.calls+=1
  r=self.rows.pop(0)if len(self.rows)>1 else self.rows[0]
  return SimpleNamespace(fetchone=lambda:r)
class Checks(unittest.TestCase):
 def setUp(self):
  m.clear();self.p=patch.object(m,'_expected',return_value={K:V[0]});self.p.start()
 def tearDown(self):self.p.stop();m.clear()
 def cat(self,rows=None):return SimpleNamespace(connection=Raw(rows),_reusable=True)
 def prime(self):
  c=self.cat();s,_=m.lookup(c,[K]);m.publish(c,s,{K:V});return s
 def test_same_marker_reuses_only_pinned_hash(self):
  self.prime();c=self.cat();s,v=m.lookup(c,[K]);self.assertEqual(v,{K:V});self.assertEqual(c.connection.calls,2)
 def test_changed_wal_misses(self):
  self.prime();self.assertIsNone(m.lookup(self.cat([row(**{'5':'0/ABD'})]),[K])[1])
 def test_changed_snapshot_misses(self):
  self.prime();self.assertIsNone(m.lookup(self.cat([row(**{'4':'11:11:'})]),[K])[1])
 def test_wrong_or_incomplete_hash_never_stored(self):
  c=self.cat();s,_=m.lookup(c,[K]);m.publish(c,s,{K:('b'*64,)});self.assertIsNone(m.lookup(c,[K])[1])
 def test_unpinned_or_business_query_never_stored(self):
  s=self.prime();m.publish(self.cat(),s,{('SELECT saldo','null'):('secret',)});self.assertIsNone(m._get(s,[('SELECT saldo','null')]))
 def test_inflight_prepared_writer_disables_reuse(self):
  self.prime();self.assertEqual(m.lookup(self.cat([row(**{'4':'9:11:9'})]),[K]),(None,None))
 def test_mutable_recovery_temp_or_assigned_xid_disables_reuse(self):
  self.prime()
  for i,v in((6,False),(7,'read committed'),(8,False),(9,False),(10,False),(20,False)):
   self.assertEqual(m.lookup(self.cat([row(**{str(i):v})]),[K]),(None,None))
 def test_session_role_searchpath_and_server_are_separate(self):
  self.prime()
  for i in(0,1,2,3,11,12,13,14,15,16,17,18,19,21,22,23,24,25):
   self.assertIsNone(m.lookup(self.cat([row(**{str(i):'different'})]),[K])[1])
 def test_missing_shape_or_marker_disables_reuse(self):
  for r in((1,),None,row(**{'5':'bad'}),row(**{'4':'invalid'})):
   self.assertEqual(m.lookup(self.cat([r]),[K]),(None,None))
 def test_expired_hash_does_not_survive(self):
  with patch.object(m.time,'monotonic',return_value=1):s=self.prime()
  with patch.object(m.time,'monotonic',return_value=62):self.assertIsNone(m._get(s,[K]))
 def test_wal_change_during_publication_is_not_cached(self):
  c=self.cat([row(),row(**{'5':'0/ABD'})]);s,_=m.lookup(c,[K]);m.publish(c,s,{K:V});self.assertIsNone(m.lookup(self.cat(),[K])[1])
 def test_wal_change_during_hit_is_not_reused(self):
  self.prime();c=self.cat([row(),row(**{'5':'0/ABD'})]);self.assertIsNone(m.lookup(c,[K])[1])
 def test_after_transaction_or_escape_never_reads_cache(self):
  c=self.cat();c._reusable=False;self.assertEqual(m.lookup(c,[K]),(None,None));self.assertEqual(c.connection.calls,0)
  c=self.cat();c.connection.info.transaction_status=TransactionStatus.IDLE;self.assertEqual(m.lookup(c,[K]),(None,None))
 def test_bound_is_process_global_not_per_tenant(self):
  for i in range(40):
   c=self.cat([row(**{'5':f'0/{i:X}'})]);s,_=m.lookup(c,[K]);m.publish(c,s,{K:V})
  self.assertLessEqual(len(m._ENTRIES),16)
 def test_writable_preview_never_probes_global_change_marker(self):
  from app.penjualan47_preview import _Preview
  raw=Raw();preview=_Preview(raw)
  self.assertEqual(m.lookup(preview._catalogue,[K]),(None,None))
  self.assertEqual(raw.calls,0)
 def test_fork_never_reuses_parent_entries(self):
  self.prime()
  with patch.object(m.os,'getpid',return_value=m._PID+1):self.assertEqual(m.lookup(self.cat(),[K]),(None,None))
 def test_async_has_same_race_and_role_boundaries(self):
  self.prime()
  class AsyncRaw(Raw):
   async def execute(self,q,p=None):
    cur=super().execute(q,p)
    async def one():return cur.fetchone()
    return SimpleNamespace(fetchone=one)
  async def check():
   cat=SimpleNamespace(connection=AsyncRaw(),_reusable=True)
   self.assertEqual((await m.async_lookup(cat,[K]))[1],{K:V})
   cat.connection=AsyncRaw([row(),row(**{'5':'0/ABD'})])
   self.assertIsNone((await m.async_lookup(cat,[K]))[1])
  asyncio.run(check())
if __name__=='__main__':unittest.main()
