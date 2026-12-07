"""Successor60 fail-closed boundaries; native migration evidence is separate."""
from pathlib import Path
import hashlib,sys,unittest,os
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_ppn60_startup as c,pembelian_ppn60_gate as gate,biaya_berulang59_gate as prior
class Row:
 def __init__(self,value):self.value=value
 def fetchone(self):return self.value
class Read:
 def __init__(self,*,present=True,wrong=None):self.present=present;self.wrong=wrong;self.seen=[]
 def execute(self,q,p=None):
  self.seen.append((q,p))
  if q in(c.FOOTPRINT,c.STARTUP_FOOTPRINT):return Row((self.present,))
  if q.startswith('SELECT sha256 FROM lajur.migrasi_modul'):return Row((c.MIGRATION_SHA,))
  for query,args,want in c.catalogue_checks():
   if(q,p)==(query,args):return Row(('0'*64 if self.wrong==q else want,))
  raise AssertionError('Unexpected query')
class Boundaries(unittest.TestCase):
 def test_exact_native_pins_bind_migration_file_and_do_not_change_old_catalogue(self):
  raw=Path(__file__).resolve().parents[1]/'migrations/0060_ppn_pembelian.sql'
  self.assertEqual(hashlib.sha256(raw.read_bytes()).hexdigest(),c.MIGRATION_SHA);self.assertTrue(c.pinned());self.assertEqual(len(c.BEFORE_BODIES),7)
 def test_absent60_returns_no_system_override(self):
  conn=Read(present=False);self.assertIsNone(c.expected_system_catalogue(conn));self.assertEqual(len(conn.seen),1)
 def test_one_wrong_predecessor_hash_fails_even_if_own_catalogue_and_registry_match(self):
  q=next(iter(c.catalogue_checks()))[0]
  with self.assertRaises(ValueError):c.expected_system_catalogue(Read(wrong=q))
  self.assertFalse(c.ready(Read(wrong=q)))
 def test_own_catalogue_failure_never_falls_back_to59(self):
  with self.assertRaises(ValueError):c.expected_system_catalogue(Read(wrong=c.CATALOG))
 def test_flag_off_keeps_installed60_reader_and_registry_enforced(self):
  with patch.dict(os.environ,{'LAJUR_PPN_PEMBELIAN_ENABLED':'0'}),patch.object(gate,'installed',return_value=True),patch.object(gate,'ready',return_value=True)as successor:
   self.assertTrue(prior.ready(object()));successor.assert_called_once()
 def test_flag_on_without_installation_fails_closed(self):
  with patch.dict(os.environ,{'LAJUR_PPN_PEMBELIAN_ENABLED':'1'}),patch.object(gate,'installed',return_value=False):self.assertFalse(prior.ready(object()))
 def test_old59_without60_and_flagoff_uses_frozen59(self):
  with patch.dict(os.environ,{'LAJUR_PPN_PEMBELIAN_ENABLED':'0'}),patch.object(gate,'installed',return_value=False),patch.object(prior.frozen,'ready',return_value=True)as old:
   self.assertTrue(prior.ready(object()));old.assert_called_once()
if __name__=='__main__':unittest.main()
