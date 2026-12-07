"""Security contracts for the legacy readiness exception, without database DML."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import role_login_gate as gate, rekonsiliasi_bank_gate as successor,pembelian_ppn60_startup as reader60

QUERY = "SELECT table_safe, writer_safe, bool_and(__LOGIN_REQUIREMENT__ AND privilege_safe) FROM roles r"
PARAMS = ("unchanged-bound-parameter",)


class Connection:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if sql in(successor.FOOTPRINT,reader60.FOOTPRINT):return SimpleNamespace(fetchone=lambda:(False,))
        if not self.answers:
            raise AssertionError("Unexpected extra catalogue query")
        answer = self.answers.pop(0)
        return SimpleNamespace(fetchone=lambda: answer)


class LoginReadiness(unittest.TestCase):
    def test_normal_logins_keep_original_query_without_extra_reads(self):
        c = Connection([(True, True, True)])
        self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), (True, True, True))
        self.assertEqual(c.calls, [(QUERY.replace(gate.TOKEN, gate.STRICT), PARAMS)])

    def test_owner_or_writer_failure_never_enters_login_exception(self):
        for row in [(False, True, False), (True, False, False)]:
            c = Connection([row])
            self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), row)
            self.assertEqual(len(c.calls), 1)

    def test_schema40_does_not_parse_or_call_missing_registry41(self):
        c = Connection([(True, True, False), (False,)])
        self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), (True, True, False))
        self.assertEqual(c.calls[-1][0], gate.REGISTRY_EXISTS)
        self.assertNotIn(gate.REGISTRY, [sql for sql, _ in c.calls])

    def test_partial_or_acl_drift_is_rejected_before_registry_execution(self):
        c = Connection([(True, True, False), (True,), ("wrong-catalogue",)])
        self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), (True, True, False))
        self.assertNotIn(gate.REGISTRY, [sql for sql, _ in c.calls])

    def test_wrong_migration_marker_does_not_relax_logins(self):
        c = Connection([(True, True, False), (True,), (gate.contract.EXPECTED,), ("wrong-marker",)])
        self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), (True, True, False))
        self.assertEqual(len(c.calls), 6)

    def test_exact41_rechecks_all_original_predicates_and_bound_parameters(self):
        for final in [(True, True, True), (True, True, False)]:
            c = Connection([(True, True, False), (True,), (gate.contract.EXPECTED,), (gate.contract.MIGRATION_SHA,), final])
            self.assertEqual(gate.catalog_row(c, QUERY, PARAMS), final)
            self.assertEqual(c.calls[-1], (QUERY.replace(gate.TOKEN, gate.COMPANY), PARAMS))
            self.assertIn("privilege_safe", c.calls[-1][0])
            self.assertNotIn("lajur_pilot_identity", gate.COMPANY)

    def test_missing_placeholder_never_executes_sql(self):
        c = Connection([])
        with self.assertRaises(ValueError):
            gate.catalog_row(c, "SELECT true")
        self.assertEqual(c.calls, [])


if __name__ == "__main__":
    unittest.main()
