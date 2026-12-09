"""Public readiness gates must distinguish a clean predecessor from partial70."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import advances_startup70 as after,purchasing_startup69 as before
class Cursor:
 def __init__(self,row):self.row=row
 async def fetchone(self):return self.row
class Connection:
 def __init__(self,version,valid=True):self.version=version;self.valid=valid;self.calls=[]
 async def execute(self,q,p=None):
  self.calls.append(q)
  if 'FROM lajur.migrasi_modul'in q:raise AssertionError('No direct private marker reads')
  if q==after.FOOTPRINT:return Cursor((self.version==70,))
  if q==before.FOOTPRINT:return Cursor((True,))
  if q in(after.AVAILABLE,before.AVAILABLE):return Cursor((True,))
  spec=after if self.version==70 else before
  for query,params,expected in spec.catalogue_checks():
   if(q,p)==(query,params):return Cursor((None if not self.valid and query==spec.REGISTRY else expected,))
  raise AssertionError('Unexpected query')
class Gates(unittest.IsolatedAsyncioTestCase):
 async def test_reader70_can_run_clean69_with_flag_off(self):
  c=Connection(69);self.assertTrue(await before.async_ready(c));self.assertNotIn(after.REGISTRY,c.calls)
 async def test_installed70_requires_exact_successor_checks(self):
  c=Connection(70);self.assertTrue(await before.async_ready(c));self.assertIn(after.REGISTRY,c.calls);self.assertIn(after.CATALOG,c.calls)
 async def test_partial70_never_falls_back_to_old69(self):
  c=Connection(70,valid=False);self.assertFalse(await before.async_ready(c));self.assertNotIn(before.REGISTRY,c.calls)
if __name__=='__main__':unittest.main()
