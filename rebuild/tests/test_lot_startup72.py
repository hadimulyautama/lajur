"""Readiness control-flow tests with synthetic metadata, no DB/network/writes.

Patched digests below are test fixtures only, never native calibration evidence.
"""
import hashlib
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import lot_startup72 as gate


class Cursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class Connection:
    def __init__(self, *, present=True, available=True, overrides=None):
        self.presence = present
        self.available = available
        self.overrides = overrides or {}
        self.calls = []

    def execute(self, query, params=None):
        from app import payment_correction_startup73 as successor
        if query == successor.FOOTPRINT: return Cursor((False,))
        self.calls.append((query, params))
        if 'FROM lajur.migrasi_modul' in query:
            raise AssertionError('Public readiness must not read private marker rows')
        if query in self.overrides:
            return Cursor(self.overrides[query])
        if query == gate.FOOTPRINT:
            return Cursor((self.presence,))
        if query == gate.AVAILABLE:
            return Cursor((self.available,))
        for q, p, expected in gate.catalogue_checks():
            if (q, p) == (query, params):
                return Cursor((expected,))
        raise AssertionError('Unexpected metadata query')


class AsyncCursor:
    def __init__(self, row):
        self.row = row

    async def fetchone(self):
        return self.row


class AsyncConnection:
    def __init__(self, **kwargs):
        self.inner = Connection(**kwargs)

    async def execute(self, query, params=None):
        return AsyncCursor(self.inner.execute(query, params).fetchone())


def synthetic_seal():
    # A real seal must come from complete native installation/recovery. This
    # one altered predecessor catalogue demonstrates exact before/after binding.
    key = hashlib.sha256(gate.prior.CATALOG.encode()).hexdigest()
    return patch.multiple(
        gate, MIGRATION_SHA='e' * 64, EXPECTED='a' * 64, SYSTEM_AFTER='b' * 64, CORE_AFTER='c' * 64,
        PRIOR_BEFORE={key: gate.prior.EXPECTED}, PRIOR_AFTER={key: 'd' * 64},
    )


class Pins(unittest.TestCase):
    def test_rust_api_registry_matches_reviewed_final_migration(self):
        # A stale API seal blocked every picker despite healthy Python startup.
        import re
        root=Path(__file__).resolve().parents[2]
        rust=(root/'backend/src/persistence/dao/lot_conversion.rs').read_text()
        expected=re.search(r'REGISTRY_SHA: Option<&str> = Some\("([0-9a-f]{64})"\)',rust)
        self.assertIsNotNone(expected)
        self.assertEqual(expected.group(1),gate.MIGRATION_SHA)
        self.assertTrue(gate.pinned())

    def test_missing_source_seal_stays_closed_and_environment_cannot_supply_metadata(self):
        with patch.object(gate, 'MIGRATION_SHA', None):
            self.assertFalse(gate.pinned())
            with patch.dict(os.environ, {'LAJUR_LOT_REGISTRY': 'a' * 64}):
                self.assertFalse(gate.pinned())
            connection = Connection()
            self.assertFalse(gate.ready(connection))
            self.assertEqual(connection.calls, [])

    def test_synthetic_seal_requires_real_predecessor_and_matching_delta_keys(self):
        with synthetic_seal():
            self.assertTrue(gate.pinned())
            with patch.object(gate, 'PRIOR_MIGRATION_SHA', 'f' * 64):
                self.assertFalse(gate.pinned())
            with patch.object(gate, 'PRIOR_AFTER', {'f' * 64: 'e' * 64}):
                self.assertFalse(gate.pinned())
            with patch.object(gate, 'PRIOR_BEFORE', {'f' * 64: 'e' * 64}), patch.object(gate, 'PRIOR_AFTER', {'f' * 64: 'd' * 64}):
                self.assertFalse(gate.pinned())

    def test_each_missing_after_seal_stays_closed(self):
        with synthetic_seal():
            for name in ('MIGRATION_SHA', 'EXPECTED', 'SYSTEM_AFTER', 'CORE_AFTER'):
                with self.subTest(name=name), patch.object(gate, name, None):
                    self.assertFalse(gate.pinned())

    def test_prior_query_identity_and_registry_override_cannot_be_ambiguous(self):
        with synthetic_seal():
            checks = list(gate.prior.catalogue_checks())
            with patch.object(gate.prior, 'catalogue_checks', return_value=checks + [checks[0]]):
                self.assertFalse(gate.pinned())
            with patch.object(gate, 'PRIOR_BEFORE', {gate.PRIOR_REGISTRY_SHA: gate.PRIOR_MIGRATION_SHA}), patch.object(gate, 'PRIOR_AFTER', {gate.PRIOR_REGISTRY_SHA: 'd' * 64}):
                self.assertFalse(gate.pinned())

    def test_catalogue_covers_lot_tables_sources_private_tails_roles_and_acls(self):
        self.assertEqual(len(gate.NEW_TABLES), 7)
        self.assertTrue({'nomor_transfer_stok', 'konversi_produk', 'profil_persediaan', 'antrean_lot72'} <= set(gate.TABLES))
        self.assertTrue({'_catat_aksi_konversi_lot72', '_pin_instalasi_lot72', 'registri_lot_fisik72', 'simpan_aksi_konversi33', 'klaim_request_aset_kandidat'} <= set(gate.FUNCTIONS))
        for term in ('aclexplode', 'proacl', 'relacl', 'proowner', 'policies', 'triggers'):
            self.assertTrue(term in gate.CATALOG, term)
        self.assertNotIn('migrasi_modul', gate.FOOTPRINT)
        self.assertEqual(gate.STARTUP_FOOTPRINT, gate.FOOTPRINT)

    def test_catalogue_checks_have_one_exact72_and_one_exact71_registry(self):
        with synthetic_seal():
            checks = list(gate.catalogue_checks())
            queries = [q for q, _, _ in checks]
            self.assertEqual(len(queries), len(set(queries)))
            self.assertEqual(queries.count(gate.REGISTRY), 1)
            self.assertEqual(queries.count(gate.COMPAT_REGISTRY), 1)
            self.assertIn((gate.COMPAT_REGISTRY, None, gate.PRIOR_MIGRATION_SHA), checks)


class SyncReadiness(unittest.TestCase):
    def test_clean71_has_no72_install_or_system_override(self):
        connection = Connection(present=False)
        self.assertFalse(gate.installed(connection))
        self.assertIsNone(gate.expected_system_catalogue(connection))
        self.assertEqual([q for q, _ in connection.calls], [gate.FOOTPRINT, gate.FOOTPRINT])

    def test_partial_or_unsealed72_never_falls_back_to71(self):
        connection = Connection()
        with patch.object(gate, 'MIGRATION_SHA', None), patch.object(gate.prior, 'ready', side_effect=AssertionError('No fallback')):
            with self.assertRaisesRegex(ValueError, 'belum terverifikasi'):
                gate.installed(connection)
            with self.assertRaisesRegex(ValueError, 'belum terverifikasi'):
                gate.expected_system_catalogue(connection)

    def test_malformed_presence_is_an_error_not_clean_predecessor(self):
        for row in (None, (), (None,), (1,), [True], (True, False)):
            with self.subTest(row=row):
                with self.assertRaisesRegex(ValueError, 'belum dapat diverifikasi'):
                    gate.present(Connection(overrides={gate.FOOTPRINT: row}))

    def test_complete_mocked_metadata_and_compatibility_registry_are_checked(self):
        with synthetic_seal():
            connection = Connection()
            self.assertTrue(gate.ready(connection))
            self.assertTrue(gate.installed(connection))
            self.assertEqual(gate.expected_system_catalogue(connection), gate.SYSTEM_AFTER)
            queries = [q for q, _ in connection.calls]
            self.assertIn(gate.REGISTRY, queries)
            self.assertIn(gate.COMPAT_REGISTRY, queries)
            self.assertIn(gate.CATALOG, queries)

    def test_bad_registry_compatibility_or_acl_catalogue_stays_closed(self):
        with synthetic_seal(), patch.object(gate.prior, 'ready', side_effect=AssertionError('No fallback')):
            for query in (gate.REGISTRY, gate.COMPAT_REGISTRY, gate.CATALOG):
                for row in ((None,), ('f' * 64,)):
                    with self.subTest(query=query[:45], row=row):
                        self.assertFalse(gate.ready(Connection(overrides={query: row})))
            self.assertFalse(gate.ready(Connection(available=False)))

    def test_inherited_role_contract_cannot_be_skipped(self):
        query = next(q for q, _, expected in gate.prior.catalogue_checks() if 'FROM pg_roles' in q and expected is True)
        with synthetic_seal():
            self.assertFalse(gate.ready(Connection(overrides={query: (False,)})))
            self.assertFalse(gate.ready(Connection(overrides={query: (1,)})))


class AsyncReadiness(unittest.IsolatedAsyncioTestCase):
    async def test_unsealed_async_performs_no_database_queries(self):
        connection = AsyncConnection()
        with patch.object(gate, 'MIGRATION_SHA', None):
            self.assertFalse(await gate.async_ready(connection))
        self.assertEqual(connection.inner.calls, [])

    async def test_clean_or_unavailable72_is_not_ready(self):
        with synthetic_seal():
            self.assertFalse(await gate.async_ready(AsyncConnection(present=False)))
            self.assertFalse(await gate.async_ready(AsyncConnection(available=False)))

    async def test_async_checks_same_registry_catalogue_and_delegation(self):
        with synthetic_seal():
            self.assertTrue(await gate.async_ready(AsyncConnection()))
            for query in (gate.REGISTRY, gate.COMPAT_REGISTRY, gate.CATALOG):
                self.assertFalse(await gate.async_ready(AsyncConnection(overrides={query: (None,)})))


class Calibration(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[2] / 'tests/supplier_money71/calibrate_lot72_catalogue.py'
        spec = importlib.util.spec_from_file_location('lot72_calibration_test', source)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.key = 'a' * 64
        rows = [dict(key=gate.PRIOR_REGISTRY_SHA, expected=gate.PRIOR_MIGRATION_SHA),
                dict(key=self.key, expected='b' * 64),
                dict(key='role', expected=True), dict(key='core', expected='c' * 64)]
        self.spec = dict(module=[gate.VERSION, 'e' * 64],
            predecessor=[gate.prior.VERSION, gate.PRIOR_MIGRATION_SHA],
            source_input_sha256='f' * 64, pin_receipt_sha256='d' * 64,
            catalogue_query_sha256='9' * 64, system_query_key=self.key,
            before=rows, after=rows + [dict(key='new_catalogue'), dict(key='new_registry')])
        common = dict(source_input_sha256='f' * 64, pin_receipt_sha256='d' * 64)
        self.before = dict(common, module=self.spec['predecessor'], values={r['key']: r['expected'] for r in rows})
        self.after = dict(common, module=self.spec['module'], values=self.before['values'] | {
            self.key: '8' * 64, 'new_catalogue': '7' * 64, 'new_registry': 'e' * 64})

    def test_comparison_is_review_evidence_never_a_seal_or_db_operation(self):
        result = self.module.compare(self.spec, self.before, self.after)
        self.assertEqual(result['status'], 'PASS_READONLY_METADATA_REVIEW_REQUIRED')
        self.assertFalse(result['sealed'])
        self.assertEqual(result['database_connections'], 0)
        self.assertEqual(result['proposed_metadata']['SYSTEM_AFTER'], '8' * 64)
        self.assertEqual(result['proposed_metadata']['PRIOR_BEFORE'], {self.key: 'b' * 64})

    def test_stale_source_and_mismatched_predecessor_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.module.compare(self.spec, self.before, self.after | {'pin_receipt_sha256': '0' * 64})
        self.before['values']['role'] = 1
        with self.assertRaisesRegex(ValueError, 'Predecessor'):
            self.module.compare(self.spec, self.before, self.after)

    def test_changed_role_and_wrong_new_registry_cannot_be_calibrated_away(self):
        self.after['values']['role'] = False
        with self.assertRaisesRegex(ValueError, 'Role/boolean'):
            self.module.compare(self.spec, self.before, self.after)
        self.after['values']['role'] = True
        self.after['values']['new_registry'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'assembled source'):
            self.module.compare(self.spec, self.before, self.after)

    def test_changed_canonical_core_needs_explicit_review(self):
        self.after['values']['core'] = '6' * 64
        result = self.module.compare(self.spec, self.before, self.after)
        self.assertEqual(result['status'], 'REVIEW_REQUIRED_CANONICAL_CORE_CHANGED')
        self.assertFalse(result['sealed'])


if __name__ == '__main__':
    unittest.main()
