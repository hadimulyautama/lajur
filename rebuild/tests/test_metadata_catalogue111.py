"""Delta only: current76 query coverage without weakening snapshot boundaries."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from psycopg.pq import TransactionStatus
from app import metadata_catalogue as m, next110_startup as v76, pajak_pasangan_startup as v75, financial_startup74 as v74, aset_gate62, jadwal_runner
from app.read_snapshot95 import ReadSnapshot
from app.health_catalogue import _key
class Cursor:
 def __init__(self,row): self.row=row
 def fetchone(self): return self.row
 def fetchall(self): return self.row
class Raw:
 def __init__(self,bad=None):
  self.calls=[]; self.bad=bad; self.closed=False
  self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS)
  self.values={_key(q,p):(e,)for q,p,e in v76.catalogue_checks()}
  for q in (v74.FOOTPRINT,v74.AVAILABLE,v75.FOOTPRINT,v76.FOOTPRINT,aset_gate62.FOOTPRINT):self.values[_key(q,None)]=(True,)
  from app import public_probes116 as public
  from app import combined77_startup435 as v77
  self.values[_key(v77.FOOTPRINT,None)]=(False,)
  # Synthetic fully installed successor; never a real database verdict.
  for key in public.KEYS:self.values.setdefault(key,(True,))
 def execute(self,q,p=None,**kw):
  self.calls.append(_key(q,p))
  from app import catalogue_projection111 as projection, catalogue_reads118 as reads, public_probes116 as public
  def value(key):
   if key[0]==self.bad:return(False,)if type(self.values.get(key,(None,))[0])is bool else('changed',)
   return self.values.get(key,(123,))
  if q==public._SQL:
   return Cursor([(index,value(key)[0])for index,key in enumerate(public.KEYS)])
  if q in(projection.QUERY,reads.QUERY):
   return Cursor([(s['key'],next(value(key)[0]for key in self.values if projection.hashlib.sha256(key[0].encode()).hexdigest()==s['key']))for s in projection.json.loads(p[0])])
  registry=reads.registry_spec(tuple(sorted(_key(query,params)for query,params,_ in m.checks()+public.checks())))
  if registry is not None and q==registry[2]:
   return Cursor([(index,value(key)[0])for index,(key,query)in enumerate(registry[1])])
  return Cursor(value(_key(q,p)))
 def __enter__(self):return self
 def __exit__(self,*a):self.close()
 def close(self):self.closed=True
 def rollback(self):self.info.transaction_status=TransactionStatus.IDLE
class Delta(unittest.TestCase):
 def test_current76_query_keys_present_and_unique(self):
  keys=[_key(q,p)for q,p,e in m.checks()]
  self.assertEqual(len(keys),len(set(keys)))
  self.assertTrue(set(_key(q,p)for q,p,e in v76.catalogue_checks())<=set(keys))
  self.assertEqual(m.checks(),jadwal_runner.catalogue_checks())
 def test_every_validator_runs_and_successor_reads_reuse_only_inside_snapshot(self):
  raw=Raw()
  with ReadSnapshot(raw)as c:
   self.assertTrue(v76.ready(c));n=len(raw.calls)
   self.assertTrue(v76.ready(c));self.assertTrue(v76.feature_ready(c))
   self.assertEqual(n,len(raw.calls))
  self.assertTrue(raw.closed);self.assertEqual(c.rows,{})
 def test_new_catalogue_drift_is_rejected_in_fresh_request(self):
  for q in (v75.CATALOG,v76.REGISTRY_SQL):
   with ReadSnapshot(Raw(bad=q))as c:self.assertFalse(v76.ready(c))
 def test_projection_is_only_for_exact_shape_and_current_discovered_schema(self):
  from app import catalogue_projection111 as p
  keys=tuple(sorted(_key(q,params)for q,params,e in m.checks()))
  spec=p.spec(keys)
  self.assertIsNotNone(spec);self.assertGreaterEqual(len(spec[0]),6)
  key=next(iter(spec[0].values()));raw=Raw();catalogue=ReadSnapshot(raw)
  self.assertIsNone(p.request(catalogue,key))
  catalogue.rows[_key(v76.FOOTPRINT,None)]=(True,)
  self.assertIsNotNone(p.request(catalogue,key))
  self.assertIsNone(p._scope(key[0]+' '))
 def test_input_bound_never_discards_a_supported_scope(self):
  from app import catalogue_projection111 as p
  keys=tuple((p.SHAPE.replace('__RELATIONS__',"'synthetic_"+str(i)+"'").replace('__FUNCTIONS__',"'f'"),'null')for i in range(33))
  self.assertIsNone(p.spec(keys))
  self.assertIn(' LIMIT 32)',p.QUERY)
 def test_projection_partial_duplicate_and_invalid_hash_fail_closed(self):
  from app import catalogue_projection111 as p
  selected={'a':('query-a','null'),'b':('query-b','null')}
  for rows in [[],[('a','0'*64),('a','0'*64)],[('a','0'*64),('b','wrong')]]:
   with self.assertRaises(ValueError):p.decoded(selected,rows)
  self.assertEqual(p.decoded(selected,[('a','0'*64),('b','1'*64)]),{('query-a','null'):('0'*64,),('query-b','null'):('1'*64,)})
 def test_unknown_sql_and_parameters_are_never_added_to_cache(self):
  raw=Raw()
  with ReadSnapshot(raw)as c:
   c.execute('SELECT 123');c.execute('SELECT 123')
   self.assertEqual(raw.calls.count(_key('SELECT 123',None)),2)
   self.assertNotIn(_key('SELECT 123',None),c.rows)
 def test_role_boundary_clears_reuse_and_does_not_transfer_verdict(self):
  with ReadSnapshot(Raw())as c:
   self.assertTrue(v76.ready(c));c.rollback()
   self.assertEqual(c.rows,{})
  with ReadSnapshot(Raw(bad=v76.REGISTRY_SQL))as c:self.assertFalse(v76.ready(c))
if __name__=='__main__':unittest.main()
