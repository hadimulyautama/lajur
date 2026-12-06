"""DP startup must reject partial metadata and lost prerequisite markers."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dp_pemesanan_startup45 as bridge,pemesanan_startup44 as order,penawaran_startup43 as quote
from unittest.mock import patch
class Result:
 def __init__(self,value):self.value=value
 def fetchone(self):return self.value
class Read:
 def __init__(self,bad=None):self.bad=bad;self.seen=[]
 def execute(self,q,p=None):
  self.seen.append((q,p))
  if q==bridge.FOOTPRINT:return Result((self.bad!='absent',))
  if q.startswith('SELECT sha256'):
   vals={bridge.VERSION:bridge.MIGRATION_SHA,order.VERSION:order.MIGRATION_SHA,quote.VERSION:quote.MIGRATION_SHA}
   return Result(None if self.bad==p[0]else(vals[p[0]],))
  vals={bridge.CATALOG:bridge.EXPECTED,order.CATALOG:bridge.ORDER_AFTER,order.QUOTE_CATALOG:order.QUOTE_AFTER,bridge.STOCK_CATALOG:bridge.STOCK_AFTER,bridge.NUMBER_CATALOG:bridge.NUMBER_AFTER}
  return Result(('bad'if self.bad==q else vals[q],))
class Startup(unittest.TestCase):
 def test_absent45_keeps_prior44(self):
  c=Read('absent');self.assertIsNone(bridge.expected_system_catalogue(c));self.assertEqual(len(c.seen),1)
 def test_unpinned45_cannot_start(self):
  with patch.object(bridge,'EXPECTED','0'*64),self.assertRaises(ValueError):bridge.expected_system_catalogue(Read())
 def test_exact_markers_and_catalogues_required(self):
  constants={k:'a'*64 for k in('MIGRATION_SHA','EXPECTED','ORDER_AFTER','STOCK_AFTER','NUMBER_AFTER','SYSTEM_AFTER')}
  with patch.multiple(bridge,**constants):
   self.assertEqual(bridge.expected_system_catalogue(Read()),bridge.SYSTEM_AFTER)
   for bad in(bridge.VERSION,order.VERSION,quote.VERSION,bridge.CATALOG,order.CATALOG,order.QUOTE_CATALOG,bridge.STOCK_CATALOG,bridge.NUMBER_CATALOG):
    with self.subTest(bad=bad[:60]),self.assertRaises(ValueError):bridge.expected_system_catalogue(Read(bad))
if __name__=='__main__':unittest.main()
