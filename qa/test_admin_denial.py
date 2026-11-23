"""Offline checks for authentication-error classification; no database."""
import importlib.util
from pathlib import Path
import unittest
import psycopg


spec=importlib.util.spec_from_file_location('fixture_worker',Path(__file__).with_name('route_pg_worker.py'))
worker=importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class AdminDenialTests(unittest.TestCase):
    def test_sqlstate_or_exact_libpq_password_failure(self):
        self.assertTrue(worker.is_expected_password_denial(psycopg.errors.InvalidPassword('synthetic')))
        error=psycopg.OperationalError('connection failed: connection to server on socket /tmp/fixture failed: FATAL:  password authentication failed for user "lajur_fixture_admin"\n')
        self.assertIsNone(error.sqlstate)
        self.assertTrue(worker.is_expected_password_denial(error))

    def test_probe_classifies_denial_transport_and_unexpected_success(self):
        def fail(message):
            def connect(**kwargs):
                raise psycopg.OperationalError(message)
            return connect
        worker.ADMIN_DIAGNOSTIC='not_attempted'
        worker.verify_admin_denied(fail('FATAL:  password authentication failed for user "lajur_fixture_admin"\n'), Path('/tmp/fixture'), psycopg.OperationalError)
        self.assertEqual(worker.ADMIN_DIAGNOSTIC,'password_denied')
        with self.assertRaises(ValueError):
            worker.verify_admin_denied(fail('connection refused'), Path('/tmp/fixture'), psycopg.OperationalError)
        self.assertEqual(worker.ADMIN_DIAGNOSTIC,'unclassified_error')
        class Probe:
            closed=False
            def close(self): self.closed=True
        probe=Probe()
        with self.assertRaises(ValueError):
            worker.verify_admin_denied(lambda **kwargs: probe, Path('/tmp/fixture'), psycopg.OperationalError)
        self.assertTrue(probe.closed)
        self.assertEqual(worker.ADMIN_DIAGNOSTIC,'unexpected_success')

    def test_network_and_wrong_user_do_not_count_as_denial(self):
        for message in ('connection refused', 'FATAL:  password authentication failed for user "other"',
                        'FATAL:  role "lajur_fixture_admin" does not exist'):
            self.assertFalse(worker.is_expected_password_denial(psycopg.OperationalError(message)))


if __name__=='__main__':
    unittest.main()
