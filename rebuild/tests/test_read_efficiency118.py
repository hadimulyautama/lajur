"""Impacted reader projection and bounded identity lease tests only."""
import hashlib
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import catalogue_reads118 as projection, identity_pool118 as pool
from psycopg.pq import TransactionStatus

class Raw:
    def __init__(self):
        self.closed = False
        self.autocommit = False
        self.info = SimpleNamespace(transaction_status=TransactionStatus.IDLE)
        self.fail = False
    def execute(self, q, p=None):
        if self.fail:
            raise OSError('Synthetic disconnect')
        if q != 'SELECT 1':
            raise AssertionError(q)
        return SimpleNamespace(fetchone=lambda: (1,))
    def close(self):
        self.closed = True

class Projection(TestCase):
    def test_canonical_element_text_hash(self):
        selected = {'abc': ('query', 'null'), 'empty': ('other', 'null')}
        inputs = [{'key': 'abc', 'relations': ['r'], 'functions': []}, {'key': 'empty', 'relations': [], 'functions': []}]
        rows = [('__layout__', 0, ['abc', 'empty'], 'true'),
                ('columns', 1, ['r'], '["x", 1]'),
                ('relations', 1, ['r'], '{"a": true}')]
        result = projection.decoded(selected, rows, inputs)
        body = '{"columns": [["x", 1]], "indexes": null, "policies": null, "triggers": null, "functions": null, "relations": [{"a": true}], "constraints": null}'
        self.assertEqual(result[('query', 'null')], (hashlib.sha256(body.encode()).hexdigest(),))
        self.assertNotEqual(result[('query', 'null')], result[('other', 'null')])
    def test_invalid_or_incomplete_shape_rejected(self):
        for rows in ([], [('__layout__', 0, [], 'true')],
                     [('__layout__', 0, ['a'], 'true'), ('columns', 1, ['other'], '[]')],
                     [('__layout__', 0, ['a'], 'true'), ('columns', 1, ['a'], '"bad"')],
                     [('__layout__', 0, ['a'], 'true'), ('columns', 1, ['a'], '[]'), ('columns', 1, ['a'], '[]')]):
            with self.assertRaises(ValueError):
                projection.decoded({'a': ('q', 'null')}, rows, [{'key':'a','relations':['a'],'functions':[]}])
    def test_projection_reuses_exact_metadata_prefix(self):
        self.assertIn(projection.prior.QUERY.split(',\n metadata AS(', 1)[0], projection.QUERY)
        self.assertNotIn('lajur.', projection.QUERY)

class Pool(TestCase):
    def setUp(self):
        pool.close_idle()
        self.items = []
        def connect():
            raw = Raw()
            self.items.append(raw)
            return raw
        self.connect = patch.object(pool.db, 'identitas', side_effect=connect)
        self.key = patch.object(pool, '_config_key', return_value=b'one')
        self.connect.start()
        self.key.start()
    def tearDown(self):
        pool.close_idle()
        self.connect.stop()
        self.key.stop()
        self.assertEqual(pool._ACTIVE, 0)
        self.assertFalse(pool._IDLE)
        self.assertTrue(all(c.closed for c in self.items))
    def test_warm_reuse_is_autocommit(self):
        with pool.lease() as first:
            self.assertTrue(first.autocommit)
        with pool.lease() as second:
            self.assertIs(first, second)
        self.assertEqual(len(self.items), 1)
    def test_exception_discards_lease(self):
        with self.assertRaises(ValueError):
            with pool.lease() as first:
                raise ValueError('Synthetic failure')
        with pool.lease() as second:
            self.assertIsNot(first, second)
        self.assertTrue(first.closed)
    def test_rotation_and_expiry_retire_connection(self):
        with pool.lease() as first:
            pass
        with patch.object(pool, '_config_key', return_value=b'two'):
            with pool.lease() as second:
                self.assertIsNot(first, second)
        with patch.object(pool, '_MAX_AGE', -1):
            with pool.lease() as third:
                pass
        self.assertTrue(first.closed)
        self.assertTrue(third.closed)
    def test_idle_transaction_and_disconnect_not_reused(self):
        with pool.lease() as first:
            pass
        first.info.transaction_status = TransactionStatus.INTRANS
        with pool.lease() as second:
            pass
        second.fail = True
        with pool.lease() as third:
            self.assertIsNot(second, third)
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)
    def test_capacity_has_finite_wait_without_new_connection(self):
        with pool.lease(), pool.lease():
            with patch.object(pool, '_WAIT_SECONDS', 0):
                with self.assertRaises(TimeoutError):
                    with pool.lease():
                        pass
            self.assertEqual(len(self.items), 2)
    def test_configuration_failure_closes_returned_connection(self):
        changed = patch.object(pool, '_config_key', side_effect=ValueError('rotation'))
        try:
            with self.assertRaises(ValueError):
                with pool.lease() as raw:
                    changed.start()
        finally:
            changed.stop()
        self.assertTrue(raw.closed)

if __name__ == '__main__':
    main()
