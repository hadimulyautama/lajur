"""Successor72 readiness wiring with synthetic observations, no DB or RBAC edits."""
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import lot_startup72 as lot, supplier_money_startup71 as money, aset_gate62 as assets


class Cursor:
    def __init__(self, value): self.value = value
    def fetchone(self): return self.value


class Connection:
    def __init__(self, successor):
        self.successor = successor
        self.calls = []

    def execute(self, query, params=None):
        from app import payment_correction_startup73 as successor,financial_startup74 as financial
        if query in (successor.FOOTPRINT,financial.FOOTPRINT): return Cursor((False,))
        self.calls.append((query, params))
        if query == lot.FOOTPRINT: return Cursor((self.successor,))
        if query in (money.FOOTPRINT, money.STARTUP_FOOTPRINT, money.AVAILABLE, lot.AVAILABLE, assets.FOOTPRINT):
            return Cursor((True,))
        checks = lot.catalogue_checks() if self.successor else money.catalogue_checks()
        for q, p, expected in checks:
            if (q, p) == (query, params): return Cursor((expected,))
        raise AssertionError('Unexpected metadata query')


class AsyncCursor:
    def __init__(self, cursor): self.cursor = cursor
    async def fetchone(self): return self.cursor.fetchone()


class AsyncConnection(Connection):
    async def execute(self, query, params=None):
        return AsyncCursor(super().execute(query, params))


def seal():
    # Local control-flow fixture, never calibration evidence or persisted pins.
    key = hashlib.sha256(money.CATALOG.encode()).hexdigest()
    return patch.multiple(lot, MIGRATION_SHA='a' * 64, EXPECTED='b' * 64,
        SYSTEM_AFTER='c' * 64, CORE_AFTER='d' * 64,
        PRIOR_BEFORE={key: money.EXPECTED}, PRIOR_AFTER={key: 'e' * 64})


class Wiring(unittest.TestCase):
    def test_pure71_pin_and_catalogue_contract_do_not_delegate(self):
        with patch.object(lot, 'present', side_effect=AssertionError('Pure contract must not query successor')):
            self.assertTrue(money.pinned())
            checks = list(money.catalogue_checks())
        self.assertIn((money.REGISTRY, None, money.MIGRATION_SHA), checks)
        self.assertNotIn((lot.REGISTRY, None, lot.MIGRATION_SHA), checks)

    def test_absent72_keeps_exact71_readiness_and_system_digest(self):
        connection = Connection(False)
        self.assertTrue(money.ready(connection))
        self.assertEqual(money.expected_system_catalogue(connection), money.SYSTEM_AFTER)
        self.assertNotIn((lot.REGISTRY, None), connection.calls)

    def test_partial72_cannot_fall_back_to_a_valid71(self):
        connection = Connection(True)
        with patch.object(lot, 'pinned', return_value=False):
            self.assertFalse(money.ready(connection))
            with self.assertRaisesRegex(ValueError, 'belum terverifikasi'):
                money.expected_system_catalogue(connection)
        self.assertNotIn((money.AVAILABLE, None), connection.calls)

    def test_complete72_delegates_once_without_ready_recursion(self):
        with seal(), patch.object(lot, 'ready', wraps=lot.ready) as delegated:
            connection = Connection(True)
            self.assertTrue(money.ready(connection))
            self.assertEqual(delegated.call_count, 1)
            self.assertEqual(money.expected_system_catalogue(connection), lot.SYSTEM_AFTER)
            self.assertIn((lot.REGISTRY, None), connection.calls)
            self.assertIn((lot.CATALOG, None), connection.calls)

    def test_asset_contract_uses72_catalogue_system_and_worker_capability(self):
        with seal(), patch.object(assets.settlements, 'installed', side_effect=AssertionError('No predecessor fallback')):
            connection = Connection(True)
            selected = assets.contract(connection)
            self.assertIs(selected, lot)
            self.assertIn((lot.CATALOG, None, lot.EXPECTED), list(selected.catalogue_checks()))
            self.assertEqual(assets.system_catalogue(connection), lot.SYSTEM_AFTER)
            self.assertTrue(assets.automatic_ready(connection))
            self.assertTrue(assets.worker_ready(connection))
            self.assertEqual(assets.health_readiness(connection), (True, True, True))

    def test_asset_partial72_rejects_before_legacy_contract(self):
        with patch.object(lot, 'pinned', return_value=False), patch.object(assets.settlements, 'installed', side_effect=AssertionError('No fallback')):
            with self.assertRaisesRegex(ValueError, 'belum terverifikasi'):
                assets.contract(Connection(True))

    def test_absent72_retains_legacy_contract_and_worker_semantics(self):
        with patch.object(assets.settlements, 'installed', return_value=True), patch.object(assets.settlements, 'ready', return_value=True):
            self.assertIs(assets.contract(Connection(False)), assets.settlements)
            self.assertTrue(assets.worker_ready(Connection(False)))
        with patch.object(assets, 'contract', return_value=assets.spec):
            self.assertFalse(assets.automatic_ready(None))
            self.assertFalse(assets.worker_ready(None))
        with patch.object(assets, 'contract', return_value=assets.automation), patch.object(assets.automation, 'ready', return_value=True):
            self.assertTrue(assets.automatic_ready(None))
            self.assertFalse(assets.worker_ready(None))

    def test_readiness_does_not_depend_on_login_or_feature_environment(self):
        with seal(), patch.dict(os.environ, {}, clear=True):
            self.assertFalse(assets.enabled())
            self.assertTrue(money.ready(Connection(True)))
            self.assertTrue(assets.worker_ready(Connection(True)))


class AsyncWiring(unittest.IsolatedAsyncioTestCase):
    async def test_absent72_uses_legacy71(self):
        connection = AsyncConnection(False)
        self.assertTrue(await money.async_ready(connection))
        self.assertNotIn((lot.REGISTRY, None), connection.calls)

    async def test_partial72_stays_closed_for_money_and_assets(self):
        with patch.object(lot, 'pinned', return_value=False):
            self.assertFalse(await money.async_ready(AsyncConnection(True)))
            self.assertFalse(await assets.async_ready(AsyncConnection(True)))

    async def test_complete72_uses_successor_without_recursion(self):
        with seal():
            for consumer in (money, assets):
                connection = AsyncConnection(True)
                self.assertTrue(await consumer.async_ready(connection))
                self.assertIn((lot.CATALOG, None), connection.calls)

    async def test_malformed_successor_presence_is_not_legacy_absence(self):
        class Malformed:
            async def execute(self, query, params=None): return AsyncCursor(Cursor((None,)))
        for consumer in (money, assets):
            with self.assertRaisesRegex(ValueError, 'belum dapat diverifikasi'):
                await consumer.async_ready(Malformed())


if __name__ == '__main__':
    unittest.main()
