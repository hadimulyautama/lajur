"""Startup44 must retain exact prerequisite markers, not just catalogue structure."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pemesanan_startup44 as bridge,penawaran_startup43 as prior
class Result:
 def __init__(self,value):self.value=value
 def fetchone(self):return self.value
class Read:
 def __init__(self,**changes):self.changes=changes;self.seen=[]
 def execute(self,q,p=None):
  self.seen.append((q,p))
  if q==bridge.FOOTPRINT:return Result((self.changes.get('present',True),))
  if q.startswith('SELECT to_regclass'):return Result((self.changes.get('whole',True),))
  if q==bridge.CATALOG:return Result((self.changes.get('catalogue',bridge.EXPECTED),))
  if q==bridge.QUOTE_CATALOG:return Result((self.changes.get('quote_catalogue',bridge.QUOTE_AFTER),))
  if q.startswith('SELECT sha256'):
   return Result(self.changes.get('quote_marker',(prior.MIGRATION_SHA,))if p==(prior.VERSION,)else self.changes.get('marker',(bridge.MIGRATION_SHA,)))
  raise AssertionError(q)
class Startup(unittest.TestCase):
 def test_absent44_delegates_to_frozen43(self):
  c=Read(present=False);self.assertIsNone(bridge.expected_system_catalogue(c));self.assertEqual(len(c.seen),1)
 def test_whole44_checks_registry43_as_well_as_both_catalogues(self):
  c=Read();self.assertEqual(bridge.expected_system_catalogue(c),bridge.SYSTEM_AFTER);self.assertIn(("SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s",(prior.VERSION,)),c.seen)
 def test_missing_wrong_or_incomplete_dependency_fails_closed(self):
  for change in[dict(whole=False),dict(marker=None),dict(marker=('bad',)),dict(quote_marker=None),dict(quote_marker=('bad',)),dict(catalogue='bad'),dict(quote_catalogue='bad')]:
   with self.subTest(change=change),self.assertRaises(ValueError):bridge.expected_system_catalogue(Read(**change))
class BrowserTransportScope(unittest.TestCase):
 def test_order_origin_path_is_explicit_and_unknown_scope_stays_denied(self):
  from qa.penawaran.browser_pg import allowed_fixture_path
  self.assertFalse(allowed_fixture_path('/penjualan/pemesanan'))
  for path in('/penjualan/pemesanan','/penjualan/pemesanan/baru','/penjualan/penawaran'):
   self.assertTrue(allowed_fixture_path(path,'pemesanan'))
  for path in('/penjualan/pemesanan-evil','/pembelian','https://example.com','/penjualan/pengiriman'):
   self.assertFalse(allowed_fixture_path(path,'pemesanan'))
  with self.assertRaises(AssertionError):allowed_fixture_path('/','unknown')
if __name__=='__main__':unittest.main()
