"""Only fake observations, no PostgreSQL, network, application user or RLS probes."""
import unittest
from dataclasses import replace
from django_runtime.hosted_ledger_observations_nov16 import LedgerObservation, LedgerObservationGuard, TableObservation


class HostedLedgerObservationTest(unittest.TestCase):
    def test_two_companies_fresh_borrows_and_incomplete_evidence(self):
        a = '11111111-1111-4111-8111-111111111111'
        b = '22222222-2222-4222-8222-222222222222'
        table = TableObservation(True, True, True, True)
        guard = LedgerObservationGuard(frozenset({'documents', 'journal_entries'}))
        first = LedgerObservation(101, 'synthetic-start-a', a, 'lajur_ledger_app', False, False, False,
                                  {'documents': table, 'journal_entries': table})
        second = LedgerObservation(102, 'synthetic-start-b', b, 'lajur_ledger_app', False, False, False,
                                   {'documents': table, 'journal_entries': table})
        lease_a = guard.borrow(a, first)
        lease_a.before_transaction(first)
        lease_a.before_transaction(first)
        lease_a.close()
        lease_b = guard.borrow(b, second)
        lease_b.before_transaction(second)
        lease_b.close()
        with self.assertRaisesRegex(ValueError, '^Pooled or repeated backend is unsupported$'):
            guard.borrow(b, second)
        missing = replace(second, backend_pid=103, tables={'documents': table})
        with self.assertRaisesRegex(ValueError, '^Ledger table observation incomplete$'):
            guard.borrow(b, missing)
        partial = replace(second, backend_pid=104, tables={'documents': table,
                          'journal_entries': TableObservation(True, False, True, True)})
        with self.assertRaisesRegex(ValueError, '^Ledger policy observation incomplete$'):
            guard.borrow(b, partial)
        role_missing = replace(second, backend_pid=105, bypass_rls=None)
        with self.assertRaisesRegex(ValueError, '^Ledger role observation incomplete$'):
            guard.borrow(b, role_missing)
        incomplete_at_start = replace(second, backend_pid=106, backend_start='synthetic-start-c')
        lease_c = guard.borrow(b, incomplete_at_start)
        missing_at_transaction = replace(incomplete_at_start, tables={'documents': table})
        with self.assertRaisesRegex(ValueError, '^Ledger table observation incomplete$'):
            lease_c.before_transaction(missing_at_transaction)
        with self.assertRaisesRegex(ValueError, '^Lease is closed$'):
            lease_c.before_transaction(incomplete_at_start)
