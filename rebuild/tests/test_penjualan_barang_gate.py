"""Successor readiness never falls back past a damaged installed goods schema."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import konversi_gate,konversi_samping_gate,penjualan_barang_gate as gate

class SuccessorReadiness(unittest.TestCase):
    def test_installed31_paused_writes_still_uses_current_reader(self):
        with patch.object(gate,'installed',return_value=True),patch.object(gate,'configured',return_value=False),patch.object(gate,'ready',return_value=True) as current,patch.object(konversi_samping_gate,'ready',side_effect=AssertionError('old reader fallback')):
            self.assertTrue(konversi_gate.ready(None));current.assert_called_once_with(None)

    def test_damaged31_never_falls_back_to_healthy30(self):
        with patch.object(gate,'installed',return_value=True),patch.object(gate,'ready',return_value=False),patch.object(konversi_samping_gate,'ready',return_value=True) as old:
            self.assertFalse(konversi_gate.ready(None));old.assert_not_called()

    def test_enabled31_without_schema_is_not_ready_even_if30_is_healthy(self):
        with patch.object(gate,'installed',return_value=False),patch.object(gate,'configured',return_value=True),patch.object(konversi_samping_gate,'ready',return_value=True) as old:
            self.assertFalse(konversi_gate.ready(None));old.assert_not_called()

    def test_reader31_before_migration_preserves_schema30_readiness(self):
        with patch.object(gate,'installed',return_value=False),patch.object(gate,'configured',return_value=False),patch.object(konversi_samping_gate,'installed',return_value=True),patch.object(konversi_samping_gate,'ready',return_value=True) as old:
            self.assertTrue(konversi_gate.ready(None));old.assert_called_once_with(None)

    def test_unpinned_catalogue_fails_closed_without_issuing_queries(self):
        with patch.object(gate,'EXPECTED','0'*64):self.assertFalse(gate.ready(None))

if __name__=='__main__':unittest.main()
