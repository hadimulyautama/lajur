"""Independent lifetime/failure oracles for exact-query reuse in read-only snapshots."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from psycopg.pq import TransactionStatus
from app.read_snapshot95 import ReadSnapshot
from app import financial_startup74 as f,aset_gate62 as asset
from test_financial_startup74 import Connection

class Raw(Connection):
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw);self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS);self.closed=False
 def execute(self,q,p=None):
  from app import public_probes116 as probes
  if q==probes._SQL:
   self.calls.append((q,p));rows=[]
   for index,query in enumerate(probes.QUERIES):
    if query in self.overrides:row=self.overrides[query]
    else:
     try:row=Connection.execute(self,query,None).fetchone()
     except AssertionError:row=(False,) # Explicitly absent legacy discovery only.
    if row is None:continue
    # Preserve malformed fake result types instead of coercing them into a bool.
    rows.append((index,row[0] if type(row)is tuple and len(row)==1 else None))
   return SimpleNamespace(fetchall=lambda:rows)
  return super().execute(q,p)
 def __enter__(self):return self
 def __exit__(self,*args):self.closed=True
 def close(self):self.closed=True
 def commit(self):self.info.transaction_status=TransactionStatus.IDLE
 def rollback(self):self.info.transaction_status=TransactionStatus.IDLE
 def cursor(self):return object()
 def transaction(self):return object()

class Contract(unittest.TestCase):
 def test_same_snapshot_reuses_exact_existing_sql_and_repeated_gate(self):
  raw=Raw()
  with ReadSnapshot(raw)as c:
   self.assertTrue(asset.ready(c));n=len(raw.calls)
   self.assertTrue(asset.ready(c));self.assertEqual(len(raw.calls),n)
   for q,p,e in f.catalogue_checks():self.assertEqual(c.execute(q,p).fetchone(),(e,))
   self.assertEqual(len(raw.calls),n)
  self.assertTrue(raw.closed);self.assertEqual(c.rows,{})
 def test_each_original_drift_still_rejects(self):
  for q,p,e in f.catalogue_checks():
   with self.subTest(query=q[:70]):
    with ReadSnapshot(Raw(overrides={q:((not e)if type(e)is bool else None,)}))as c:self.assertFalse(f.ready(c))
 def test_connections_and_companies_never_share_results(self):
  q,p,e=next(iter(f.catalogue_checks()))
  with ReadSnapshot(Raw())as a:self.assertTrue(f.ready(a))
  with ReadSnapshot(Raw(overrides={q:((not e)if type(e)is bool else None,)}))as b:self.assertFalse(f.ready(b))
 def test_repeated_new_snapshots_revalidate(self):
  a,b=Raw(),Raw()
  with ReadSnapshot(a)as c:self.assertTrue(asset.ready(c))
  with ReadSnapshot(b)as c:self.assertTrue(asset.ready(c))
  self.assertEqual(a.calls,b.calls)
 def test_unknown_sql_disables_reuse_including_combined_transaction_control(self):
  for sql in ['COMMIT; BEGIN','SET ROLE example',"SELECT set_config('role','example',true)"]:
   raw=Raw(overrides={sql:(123,)})
   with ReadSnapshot(raw)as c:
    self.assertTrue(f.ready(c));c.execute(sql)
    self.assertEqual(c.rows,{})
    n=len(raw.calls);self.assertTrue(f.ready(c));self.assertTrue(f.ready(c))
    self.assertGreaterEqual(len(raw.calls)-n,142)
 def test_semicolon_is_text_only_when_the_server_forbids_a_second_command(self):
  sql="SELECT EXISTS(SELECT FROM pg_proc WHERE oid=to_regprocedure(%s) AND strpos(prosrc,'PERFORM x(a);')>0)"
  for params,kept in ((('lajur.x()',),True),((),False),(None,False)):
   with ReadSnapshot(Raw(overrides={sql:(True,)}))as c:
    self.assertTrue(f.ready(c));c.execute(sql,params)
    self.assertEqual(bool(c.rows),kept)
 def test_ordinary_data_reads_are_never_cached_and_metadata_snapshot_remains(self):
  sql='SELECT 123';raw=Raw(overrides={sql:(123,)})
  with ReadSnapshot(raw)as c:
   self.assertTrue(f.ready(c));n=len(raw.calls)
   self.assertEqual(c.execute(sql).fetchone(),(123,));self.assertEqual(c.execute(sql).fetchone(),(123,))
   self.assertTrue(f.ready(c));self.assertEqual(len(raw.calls),n+2)
 def test_cursor_commit_rollback_and_close_escape_clears_and_disables(self):
  for method in ['commit','rollback','close']:
   raw=Raw()
   with ReadSnapshot(raw)as c:
    self.assertTrue(f.ready(c));getattr(c,method)()
    self.assertEqual(c.rows,{});self.assertFalse(c._reusable)
 def test_cursor_keeps_reuse_for_plain_reads_only(self):
  for use,kept in((lambda c:c.execute('SELECT 7').fetchall(),True),(lambda c:c.execute("SET LOCAL lock_timeout='500ms'"),True),(lambda c:c.execute("SET ROLE other"),False),(lambda c:c.execute('SELECT 1; COMMIT'),False),(lambda c:c.execute("SELECT set_config('a','b',true)"),False),(lambda c:c.executemany,False)):
   raw=Raw();inner=SimpleNamespace(execute=lambda q,p=None:None,fetchall=lambda:[],executemany=None);raw.cursor=lambda **kw:inner
   with ReadSnapshot(raw)as c:
    c.rows[('verified','null')]=(True,);use(c.cursor(row_factory=dict));self.assertEqual(c._reusable,kept)
  raw=Raw();raw.cursor=lambda *a,**kw:object()
  with ReadSnapshot(raw)as c:c.cursor(name='export');self.assertFalse(c._reusable)
 def test_failed_savepoint_returns_to_the_verified_metadata_of_the_same_snapshot(self):
  for lost in (False,True):
   raw=Raw()
   class Savepoint:
    def __enter__(self):return self
    def __exit__(self,*args):
     if lost:raw.info.transaction_status=TransactionStatus.IDLE
     return False
   raw.transaction=lambda:Savepoint()
   with ReadSnapshot(raw)as c:
    c.rows[('verified','null')]=(True,)
    with self.assertRaises(ValueError):
     with c.transaction():
      c._invalidate(permanent=True);raise ValueError('Preview refused')
    self.assertEqual((c._reusable,bool(c.rows)),(not lost,not lost))
   raw.info.transaction_status=TransactionStatus.INTRANS
 def test_outside_context_does_not_cache(self):
  raw=Raw();c=ReadSnapshot(raw);self.assertTrue(f.ready(c));n=len(raw.calls)
  self.assertTrue(f.ready(c));self.assertEqual(len(raw.calls),2*n);self.assertEqual(c.rows,{})
 def test_non_transaction_status_disables_cache(self):
  raw=Raw()
  with ReadSnapshot(raw)as c:
   self.assertTrue(f.ready(c));raw.info.transaction_status=TransactionStatus.IDLE
   self.assertTrue(f.ready(c));self.assertEqual(c.rows,{})
 def test_nested_enter_is_rejected(self):
  with ReadSnapshot(Raw())as c:
   with self.assertRaises(RuntimeError):c.__enter__()
 def test_missing_row_not_cached_and_wrong_types_not_coerced(self):
  q,p,e=next(iter(f.catalogue_checks()))
  for bad in [None,(),[e],(None,)]:
   with ReadSnapshot(Raw(overrides={q:bad}))as c:
    try:ready=f.ready(c)
    except ValueError:ready=False # Malformed batched discovery is fail-closed.
    self.assertFalse(ready)
 def test_metadata_error_propagates_and_context_closes(self):
  class Broken(Raw):
   def execute(self,*a,**kw):raise PermissionError('test')
  raw=Broken()
  with self.assertRaises(PermissionError):
   with ReadSnapshot(raw)as c:f.ready(c)
  self.assertTrue(raw.closed);self.assertEqual(c.rows,{})
class Wiring(unittest.TestCase):
 def test_only_read_snapshot_is_wrapped_never_writer_or_preview(self):
  from app import web
  from test_financial_startup74 import Cursor
  actor,company=uuid4(),uuid4()
  class Identity:
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def execute(self,q,p):return Cursor(('lajur_pilot_a',))
  class Bound(Raw):
   def execute(self,q,p=None):
    if q.startswith('SET TRANSACTION'):return Cursor(None)
    if q=='SELECT pengguna_id,perusahaan_id FROM lajur.konteks()':return Cursor((actor,company))
    return super().execute(q,p)
  for options,wrapped in [({},False),({'preview_snapshot':True},False),({'read_snapshot':True},True)]:
   raw=Bound()
   with patch.object(web.identity_stream116,'lease',return_value=Identity()),patch.object(web.db,'perusahaan',return_value=raw):
    result=web._principal((actor,company,'unused'),**options)
    self.assertEqual(isinstance(result,ReadSnapshot),wrapped)
    result.close()

if __name__=='__main__':unittest.main()
