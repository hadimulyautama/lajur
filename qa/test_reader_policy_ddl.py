"""SQL composition checks only: no grants or database changes are made."""
from pathlib import Path
import sys
import unittest
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
from hosted_profile.reader_policy_ddl import candidate_reader_policy

class PolicyTests(unittest.TestCase):
    def test_fixed_select_only_policy_per_table(self):
        result=candidate_reader_policy('reader_a')
        self.assertEqual(len(result),6)
        statements=[part.as_string() for part in result]
        self.assertEqual(sum('CREATE POLICY' in x for x in statements),3)
        self.assertTrue(all('FOR SELECT TO "reader_a"' in x and 'lajur_private.current_company()' in x for x in statements[3:]))
        self.assertTrue(all(' PUBLIC' not in x and 'INSERT' not in x and 'UPDATE' not in x and 'DELETE' not in x for x in statements))
        self.assertNotEqual(statements[3],candidate_reader_policy('reader_b')[3].as_string())
    def test_rejects_system_and_malformed_roles(self):
        for value in ('postgres','public','pg_monitor','name;DROP TABLE x','',None,'A'):
            with self.subTest(value=value),self.assertRaises(ValueError):candidate_reader_policy(value)

if __name__=='__main__':unittest.main()
