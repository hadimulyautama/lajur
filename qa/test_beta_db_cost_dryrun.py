"""Verify static cost arithmetic and the non-executing scope."""
from decimal import Decimal
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from beta_db_cost_dryrun import maximum_30_day_usage,plan

class CostPlanTests(unittest.TestCase):
    def test_bound_and_no_action(self):
        self.assertEqual(maximum_30_day_usage(),Decimal('15.75'))
        self.assertEqual(plan()['mode'],'REVIEW_ONLY_NO_ACTION')
        self.assertIn('HOLD',plan()['activation'])
    def test_reject_bad_values(self):
        with self.assertRaises(ValueError):maximum_30_day_usage(Decimal('-1'))
        with self.assertRaises(ValueError):maximum_30_day_usage(0.5)

if __name__=='__main__':unittest.main()
