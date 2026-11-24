"""Static checks; PostgreSQL behavior is tested by the separate build."""
import ast
from contextlib import redirect_stdout
import io
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4
from canonical_post_authority_fixture import _binding_matches, _diagnostic_status, _diagnose_authority

ROOT = Path(__file__).resolve().parent


class AuthorityFixtureContract(unittest.TestCase):
    def test_diagnostics_output_fixed_markers_and_rollback(self):
        instances = []
        class Connection:
            def __init__(self): self.rolled_back = False; instances.append(self)
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def execute(self, *args): return self
            def fetchall(self): return [(1,)]
            def rollback(self): self.rolled_back = True
        actor, company = uuid4(), uuid4()
        output = io.StringIO()
        with patch('canonical_post_authority_fixture.psycopg.connect', side_effect=lambda **kwargs: Connection()), redirect_stdout(output):
            _diagnose_authority({'host':'synthetic-private'}, 'fixture_post_a', actor, company)
        self.assertEqual(len(instances), 7)
        self.assertTrue(all(conn.rolled_back for conn in instances))
        self.assertEqual(len(output.getvalue().splitlines()), 7)
        self.assertNotIn(str(actor), output.getvalue())
        self.assertNotIn(str(company), output.getvalue())
        self.assertNotIn('synthetic-private', output.getvalue())

    def test_diagnostics_do_not_expose_exception_text(self):
        class Error(Exception):
            sqlstate = '42501'
        class BadError(Exception):
            sqlstate = 'secret values'
        self.assertEqual(_diagnostic_status(rows=[(1,)]), 'ok')
        self.assertEqual(_diagnostic_status(rows=[]), 'missing')
        self.assertEqual(_diagnostic_status(error=Error('private details')), 'sqlstate_42501')
        self.assertEqual(_diagnostic_status(error=BadError('private details')), 'error')

    def test_uuid_representation_and_bound_identity(self):
        actor, company, other = uuid4(), uuid4(), uuid4()
        row = (actor, company, 'fixture_post_a', 123, True)
        self.assertTrue(_binding_matches(row, actor, str(company), 'fixture_post_a', 123))
        self.assertTrue(_binding_matches(row, str(actor), company, 'fixture_post_a', 123))
        self.assertFalse(_binding_matches(row, other, company, 'fixture_post_a', 123))
        self.assertFalse(_binding_matches(row, actor, other, 'fixture_post_a', 123))
        self.assertFalse(_binding_matches(row, actor, company, 'fixture_post_b', 123))
        self.assertFalse(_binding_matches(row, actor, company, 'fixture_post_a', 124))
        self.assertFalse(_binding_matches((actor, company, 'fixture_post_a', 123, 1), actor, company, 'fixture_post_a', 123))
        self.assertFalse(_binding_matches((actor, str(company), 'fixture_post_a', 123, True), actor, company, 'fixture_post_a', 123))
        self.assertFalse(_binding_matches(row, actor, 'invalid', 'fixture_post_a', 123))

    def test_writer_hold_is_retained(self):
        source = (ROOT / 'post_writer_held.sql').read_text()
        self.assertIn("RAISE EXCEPTION 'manual writer awaiting authority and ACL acceptance'", source)
        self.assertIn('SECURITY INVOKER', source)
        self.assertIn('lajur_private.assert_manual_isolated(company)', source)

    def test_real_authority_requires_bound_principal_and_accounting(self):
        source = (ROOT / 'post_authority_candidate.sql').read_text()
        for required in ('reg.principal=SESSION_USER', 'reg.principal_oid',
                         'django_runtime_hostedadminadmission', "v_permissions->'write'",
                         'pg_advisory_xact_lock', 'REVOKE ALL ON FUNCTION'):
            self.assertIn(required, source)

    def test_fixture_never_executes_writer_or_grants_ledger_dml(self):
        source = (ROOT / 'canonical_post_authority_fixture.py').read_text()
        ast.parse(source)
        self.assertNotIn('post_writer_held.sql', source)
        self.assertNotIn('GRANT INSERT', source)
        self.assertNotIn('GRANT UPDATE ON ledger', source)
        self.assertIn('fixture_post_viewer', source)
        self.assertIn('has_table_privilege', source)
        self.assertIn("pg_catalog.to_regclass('ledger.journal_entries')::oid", source)
        self.assertIn("has_table_privilege(current_user,%s::oid", source)
        self.assertNotIn("has_table_privilege(current_user,'ledger.journal_entries'", source)


if __name__ == '__main__':
    unittest.main()
