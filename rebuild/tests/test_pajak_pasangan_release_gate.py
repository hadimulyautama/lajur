"""Only new separation of sealed-schema acceptance and UI/write enable."""
import asyncio,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_pajak_pasangan_seal import Connection,AsyncConnection
from app import pajak_pasangan_startup as pair
class ReleaseGate(unittest.TestCase):
 def setUp(self):
  self.enterContext(patch.dict(os.environ,{},clear=True))
 def test_unsealed_host_rejects_even_fixture_flag(self):
  with patch.object(pair,'RELEASE_SEALED',False),patch.dict(os.environ,{'RAILWAY_ENVIRONMENT_ID':'synthetic-negative','LAJUR_PPN_PASANGAN_FIXTURE':'1'}):
   c=Connection()
   with self.assertRaises(ValueError):pair.expected_system_catalogue(c)
   self.assertEqual(c.calls,[])
   self.assertFalse(asyncio.run(pair.async_ready(AsyncConnection())))
   self.assertFalse(pair.fixture_enabled())
 def test_unsealed_fixture_off_rejects_without_database_read(self):
  with patch.object(pair,'RELEASE_SEALED',False),patch.dict(os.environ,{'LAJUR_PPN_PASANGAN_FIXTURE':'0'}):
   c=Connection()
   with self.assertRaises(ValueError):pair.expected_system_catalogue(c)
   self.assertEqual(c.calls,[])
   self.assertFalse(asyncio.run(pair.async_ready(AsyncConnection())))
 def test_sealed_schema_survives_writer_off_and_still_rejects_drift(self):
  with patch.object(pair,'RELEASE_SEALED',True),patch.dict(os.environ,{'RAILWAY_ENVIRONMENT_ID':'synthetic-contract','LAJUR_PPN_PASANGAN_ENABLED':'0'}):
   self.assertTrue(pair.ready(Connection()))
   self.assertEqual(pair.expected_system_catalogue(Connection()),pair.SYSTEM_AFTER)
   self.assertTrue(asyncio.run(pair.async_ready(AsyncConnection())))
   self.assertFalse(pair.feature_ready(Connection()))
   self.assertFalse(pair.ready(Connection({pair.CATALOG:('tampered',)})))
if __name__=='__main__':unittest.main()
