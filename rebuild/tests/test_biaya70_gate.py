"""Successor fails closed while preserving an untouched cold58 installation."""
import sys,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang58_gate as old,biaya_berulang59_gate as gate,biaya_berulang59_startup as frozen
class Gate(unittest.TestCase):
 def test_installed59_never_falls_back_even_when_entry_flag_off(self):
  with patch.object(gate,'installed',return_value=True),patch.object(gate,'ready',return_value=False),patch.object(gate,'configured',return_value=False),patch.object(old.frozen,'ready')as legacy:
   self.assertFalse(old.ready(Mock()));legacy.assert_not_called()
 def test_entry_flag_before_migration_blocks_partial_entry(self):
  with patch.object(gate,'installed',return_value=False),patch.object(gate,'configured',return_value=True),patch.object(old.frozen,'ready')as legacy:
   self.assertFalse(old.ready(Mock()));legacy.assert_not_called()
 def test_cold58_keeps_existing_readiness(self):
  conn=Mock()
  with patch.object(gate,'installed',return_value=False),patch.object(gate,'configured',return_value=False),patch.object(old.frozen,'ready',return_value=True)as legacy:
   self.assertTrue(old.ready(conn));legacy.assert_called_once_with(conn)
 def test_absent59_startup_needs_no_pins(self):
  conn=Mock();conn.execute.return_value.fetchone.return_value=(False,)
  with patch.object(frozen,'pinned',side_effect=AssertionError('No pin lookup for absent successor')):self.assertIsNone(frozen.expected_system_catalogue(conn))
 def test_present59_with_bad_pins_or_registry_blocks_startup(self):
  conn=Mock();conn.execute.return_value.fetchone.return_value=(True,)
  with patch.object(frozen,'pinned',return_value=False):
   with self.assertRaises(ValueError):frozen.expected_system_catalogue(conn)
  conn.execute.return_value.fetchone.side_effect=[(True,),('bad-registry',)]
  with patch.object(frozen,'pinned',return_value=True):
   with self.assertRaises(ValueError):frozen.expected_system_catalogue(conn)
if __name__=='__main__':unittest.main()
