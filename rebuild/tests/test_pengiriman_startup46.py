"""Read-only46 startup rejects partial installs and lost prerequisite evidence."""
from pathlib import Path
import asyncio
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman_startup46 as bridge,pengiriman_gate as gate


PIN_NAMES=('MIGRATION_SHA','EXPECTED','ORDER_AFTER','STOCK_AFTER','NUMBER_AFTER','SYSTEM_AFTER')


class Result:
    def __init__(self,value):self.value=value
    def fetchone(self):return self.value


class Read:
    def __init__(self,bad=None,present=True):self.bad=bad;self.present=present;self.seen=[]
    def execute(self,query,params=None):
        self.seen.append((query,params))
        if query==bridge.FOOTPRINT:return Result((self.present,))
        if query.startswith('SELECT sha256'):
            markers={bridge.QUOTE_VERSION:bridge.QUOTE_MIGRATION_SHA,bridge.ORDER_VERSION:bridge.ORDER_MIGRATION_SHA,
                bridge.DP_VERSION:bridge.DP_MIGRATION_SHA,bridge.VERSION:bridge.MIGRATION_SHA}
            return Result(None if self.bad==params[0]else(markers[params[0]],))
        catalogues=dict(bridge.catalogue_checks())
        return Result(('altered'if self.bad==query else catalogues[query],))


class Startup46(unittest.TestCase):
    def test_absent46_preserves45_without_reading46_markers(self):
        conn=Read(present=False)
        self.assertIsNone(bridge.expected_system_catalogue(conn))
        self.assertEqual(conn.seen,[(bridge.FOOTPRINT,None)])

    def test_unknown_footprint_cannot_fall_back_to45(self):
        with self.assertRaises(ValueError):bridge.expected_system_catalogue(Read(present=None))

    def test_every_unverified_delta_pin_blocks_before_marker_reads(self):
        good={name:'a'*64 for name in PIN_NAMES}
        with patch.multiple(bridge,**good):
            for name in PIN_NAMES:
                for value in('0'*64,'invalid','A'*64):
                    with self.subTest(pin=name,value=value[:8]),patch.object(bridge,name,value):
                        conn=Read()
                        with self.assertRaises(ValueError):bridge.expected_system_catalogue(conn)
                        self.assertEqual(len(conn.seen),1)

    def test_exact46_requires_all_four_registry_markers(self):
        with patch.multiple(bridge,**{name:'a'*64 for name in PIN_NAMES}):
            for version in(bridge.QUOTE_VERSION,bridge.ORDER_VERSION,bridge.DP_VERSION,bridge.VERSION):
                with self.subTest(version=version),self.assertRaises(ValueError):
                    bridge.expected_system_catalogue(Read(bad=version))

    def test_each_catalogue_is_required_including_unchanged_dp_and_system(self):
        with patch.multiple(bridge,**{name:'a'*64 for name in PIN_NAMES}):
            for query,_ in bridge.catalogue_checks():
                with self.subTest(catalogue=query[:80]),self.assertRaises(ValueError):
                    bridge.expected_system_catalogue(Read(bad=query))
            conn=Read()
            self.assertEqual(bridge.expected_system_catalogue(conn),bridge.SYSTEM_AFTER)
            self.assertEqual(len(conn.seen),1+4+7)

    def test_partial46_marker_is_a_footprint_and_never_a45_fallback(self):
        self.assertIn("versi='0046_pengiriman'",bridge.FOOTPRINT)
        for relation in bridge.RELATIONS:self.assertIn("to_regclass('lajur."+relation+"')",bridge.FOOTPRINT)
        for function in bridge.FUNCTIONS:self.assertIn("'"+function+"'",bridge.FOOTPRINT)
        with patch.multiple(bridge,**{name:'a'*64 for name in PIN_NAMES}),self.assertRaises(ValueError):
            bridge.expected_system_catalogue(Read(bad=bridge.CATALOG))

    def test_unpinned_runtime_gate_performs_no_queries_sync_or_async(self):
        conn=Read()
        with patch.object(gate,'EXPECTED','0'*64):
            self.assertFalse(gate.ready(conn))
            self.assertFalse(asyncio.run(gate.async_ready(conn)))
        self.assertEqual(conn.seen,[])

    def test_runtime46_reuses_prior_checks_without_calling_prior_ready(self):
        from app import pemesanan_gate as order,formula_opsional_gate as stock,otomasi_perusahaan_gate as automation,nomor_jurnal_gate as numbers
        baseline=[('unchanged',None,'kept'),(gate.prior.CATALOG,None,gate.prior.EXPECTED),
            (order.CATALOG,None,'old-order'),(stock.CATALOG,None,'old-stock'),
            (automation.CATALOG,None,'old-system'),(numbers.CATALOG,None,'old-number')]
        with patch.object(gate.prior,'checks',return_value=baseline),patch.object(gate.prior,'ready',side_effect=AssertionError('recursive predecessor ready')):
            actual=gate.checks()
        self.assertEqual(actual[:2],baseline[:2])
        self.assertEqual([value for _,_,value in actual[2:6]],
            [gate.ORDER44_AFTER,gate.STOCK34_AFTER,gate.AUTOMATION41_AFTER,gate.NUMBER37_AFTER])
        self.assertEqual(actual[-3:],[(gate.FOOTPRINT,None,True),(gate.CATALOG,None,gate.EXPECTED),(gate.REGISTRY,None,gate.MIGRATION_SHA)])


class RuntimeFootprintPrivilege(unittest.TestCase):
    def test_runtime_probe_does_not_read_private_registry(self):
        from app import pengiriman_gate as runtime
        from app import pengiriman_startup46 as frozen
        self.assertNotIn('FROM lajur.migrasi_modul',runtime.FOOTPRINT)
        self.assertIn('FROM lajur.migrasi_modul',frozen.FOOTPRINT)
        for name in runtime.RELATIONS:self.assertIn(name,runtime.FOOTPRINT)
        for name in runtime.FUNCTIONS:self.assertIn(name,runtime.FOOTPRINT)

if __name__=='__main__':unittest.main()
