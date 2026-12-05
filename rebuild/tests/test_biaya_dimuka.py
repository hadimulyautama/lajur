"""Independent accounting/finance plan oracles; not proof of SQL posting."""
import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.biaya_dimuka import Plan, Invalid

class PlanOracle(unittest.TestCase):
    def test_annual_insurance_cash_once_asset_runs_out(self):
        plan = Plan(date(2027, 1, 1), date(2027, 1, 31), 12, 1_200_000_000)
        rows = plan.preview()
        self.assertEqual([r.day for r in rows[:3]], [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)])
        self.assertTrue(all(r.minor == 100_000_000 for r in rows))
        self.assertEqual((rows[0].remaining_minor, rows[-1].remaining_minor), (1_100_000_000, 0))
        self.assertEqual(sum(r.minor for r in rows), plan.total_minor)
        self.assertIsNone(plan.next_date(12))
    def test_last_period_absorbs_all_remainder(self):
        plan = Plan(date(2027, 1, 15), date(2027, 1, 31), 3, 100_000_001)
        rows = plan.preview()
        self.assertEqual([r.minor for r in rows], [33_333_333, 33_333_333, 33_333_335])
        self.assertEqual([r.remaining_minor for r in rows], [66_666_668, 33_333_335, 0])
    def test_small_oracle_in_minor_units(self):
        self.assertEqual([r.minor for r in Plan(date(2027, 1, 1), date(2027, 1, 31), 3, 10_001).preview()], [3333, 3333, 3335])
    def test_leap_and_non_end_of_month_anchor(self):
        self.assertEqual(Plan(date(2028, 1, 1), date(2028, 1, 31), 3, 300).recognition(2).day, date(2028, 2, 29))
        self.assertEqual(Plan(date(2027, 4, 1), date(2027, 4, 30), 2, 200).recognition(2).day, date(2027, 5, 30))
    def test_blocked_oldest_is_not_skipped_by_clock(self):
        plan = Plan(date(2027, 1, 1), date(2027, 1, 31), 12, 1200)
        self.assertEqual(plan.next_date(1), date(2027, 2, 28))
        self.assertEqual(plan.remaining(1), 1100)
        self.assertEqual(plan.next_date(2), date(2027, 3, 31))
    def test_no_zero_or_extra_recognition(self):
        for total, months in ((0, 1), (2, 3), (100, 0), (100, 121), (True, 1), (100, True)):
            with self.subTest(total=total, months=months), self.assertRaises(Invalid):
                Plan(date(2027, 1, 1), date(2027, 1, 1), months, total)
        plan = Plan(date(2027, 1, 1), date(2027, 1, 1), 1, 1)
        self.assertEqual(plan.recognition(1).minor, 1)
        for value in (0, 2, True):
            with self.assertRaises(Invalid): plan.recognition(value)
    def test_boundaries_and_invalid_dates(self):
        with self.assertRaises(Invalid): Plan(date(2027, 1, 2), date(2027, 1, 1), 1, 100)
        with self.assertRaises(Invalid): Plan(date(9999, 12, 1), date(9999, 12, 31), 2, 100)
        plan = Plan(date(9999, 12, 1), date(9999, 12, 31), 1, 100)
        self.assertEqual(plan.recognition(1).day, date(9999, 12, 31))
    def test_reconciliation_across_varied_balances(self):
        for total in (120, 121, 10001, 100_000_001):
            for months in (1, 2, 3, 12, 120):
                plan = Plan(date(2027, 1, 1), date(2027, 1, 31), months, total)
                recognized = 0
                for row in plan.preview():
                    recognized += row.minor
                    self.assertGreater(row.minor, 0)
                    self.assertEqual(total, recognized + row.remaining_minor)
                    self.assertEqual(row.remaining_minor, plan.remaining(row.ordinal))
                self.assertEqual(recognized, total)

if __name__ == '__main__': unittest.main()
