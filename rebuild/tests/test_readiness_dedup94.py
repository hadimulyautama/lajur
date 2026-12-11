"""Independent failure oracle: every pinned74 predicate remains mandatory per call."""
import hashlib,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_gate62 as asset,financial_startup74 as financial,catalogue_batch95
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_financial_startup74 import Connection

class ReadinessDedup(unittest.TestCase):
 def test_every_expected_sql_still_runs_once_on_the_same_connection(self):
  for fn in (asset.ready,asset.worker_ready,asset.automatic_ready,asset.health_readiness,asset.system_catalogue):
   with self.subTest(fn=fn.__name__):
    c=Connection();result=fn(c);self.assertTrue(result)
    plan=catalogue_batch95._plan(tuple(financial.catalogue_checks()))
    self.assertEqual(c.calls.count(plan[0]),1)
    for q,p,e in financial.catalogue_checks():
     self.assertEqual(c.calls.count((q,p)),0 if q in plan[1]else 1,hashlib.sha256(q.encode()).hexdigest())
 def test_each_drift_predicate_still_rejects_without_legacy_fallback(self):
  for q,p,e in financial.catalogue_checks():
   with self.subTest(query=hashlib.sha256(q.encode()).hexdigest()):
    c=Connection(overrides={q:(not e if type(e)is bool else None,)})
    with self.assertRaises(ValueError):asset.ready(c)
 def test_repeated_calls_revalidate_instead_of_sharing_a_process_cache(self):
  c=Connection();self.assertTrue(asset.ready(c));n=len(c.calls);self.assertTrue(asset.ready(c));self.assertEqual(len(c.calls),n*2)
  q,p,e=next(iter(financial.catalogue_checks()));c.overrides[q]=(None,)
  with self.assertRaises(ValueError):asset.ready(c)
 def test_other_roles_connections_are_validated_independently(self):
  a,b=Connection(),Connection();self.assertTrue(asset.ready(a));self.assertTrue(asset.ready(b));self.assertEqual(a.calls,b.calls)
 def test_partial_installation_is_not_treated_as_no_new_schema(self):
  from unittest.mock import patch
  with patch.object(financial,'MIGRATION_SHA',None):
   with self.assertRaises(ValueError):asset.ready(Connection())
if __name__=='__main__':unittest.main()
