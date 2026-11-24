"""Static checks; PostgreSQL behavior is tested by the separate build."""
import ast
from pathlib import Path
import unittest
from uuid import uuid4
from canonical_post_authority_fixture import _binding_matches

ROOT = Path(__file__).resolve().parent


class AuthorityFixtureContract(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()
