"""Schema68/69 public readiness regression; no role/database mutation."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import purchasing_startup69 as after,receiving_startup68 as before,advances_startup70 as successor

class Cursor:
 def __init__(self,row):self.row=row
 async def fetchone(self):return self.row

class PublicConnection:
 def __init__(self,version,*,registry_valid=True):self.version=version;self.registry_valid=registry_valid;self.calls=[]
 async def execute(self,q,p=None):
  self.calls.append(q)
  if q==successor.FOOTPRINT:return Cursor((False,))
  if 'FROM lajur.migrasi_modul'in q:raise PermissionError('Public reader must not select private migration table')
  if q==after.FOOTPRINT:return Cursor((self.version==69,))
  if q==before.FOOTPRINT:return Cursor((True,))
  if q==after.AVAILABLE:return Cursor((self.version==69,))
  if q==before.AVAILABLE:return Cursor((True,))
  selected=after if self.version==69 else before
  for query,params,expected in selected.catalogue_checks():
   if(q,p)==(query,params):return Cursor((expected if self.registry_valid or query!=selected.REGISTRY else None,))
  raise AssertionError('Unexpected metadata query')

class AsyncRollout(unittest.IsolatedAsyncioTestCase):
 async def test_reader69_on_schema68_uses_no_private_marker_select(self):
  c=PublicConnection(68);self.assertTrue(await before.async_ready(c));self.assertIn(after.FOOTPRINT,c.calls);self.assertNotIn(after.STARTUP_FOOTPRINT,c.calls)
 async def test_installed69_uses_successor_catalogue_without_recursion(self):
  c=PublicConnection(69);self.assertTrue(await before.async_ready(c));self.assertEqual(c.calls.count(after.FOOTPRINT),2);self.assertIn(after.REGISTRY,c.calls)
 async def test_extra_or_invalid_marker_never_causes_old_schema_fallback(self):
  for version in(68,69):
   with self.subTest(version=version):self.assertFalse(await before.async_ready(PublicConnection(version,registry_valid=False)))
 async def test_uncalibrated_successor_stays_closed_even_flag_is_off(self):
  c=PublicConnection(69)
  with patch.object(after,'EXPECTED',None):self.assertFalse(await before.async_ready(c))

class Pins(unittest.TestCase):
 def test_shared_footprint_and_helpers_are_in_target_manifest(self):
  self.assertTrue(after.pinned());self.assertNotIn('migrasi_modul',after.FOOTPRINT)
  self.assertTrue({'pembelian_barang_stok','dokumen_biaya_stok','dokumen_fisik_stok','peristiwa_stok'}<=set(after.TABLES))
  self.assertTrue({'jaga_nomor_vendor69','jaga_bukti_penyelesaian69','jaga_dokumen_biaya29'}<=set(after.FUNCTIONS))

if __name__=='__main__':unittest.main()
