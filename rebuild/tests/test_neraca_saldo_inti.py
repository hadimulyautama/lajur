"""Synthetic, stdlib-only report-core contract; no network or database I/O."""
from datetime import date
from decimal import Decimal
import random
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import neraca_saldo_baseline_qa as baseline
from app import neraca_saldo as candidate

class Connection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, statement, params=None):
        self.calls.append((statement, params))
        return self

    def fetchall(self):
        return self.rows

def period(mod):
    return mod.Period(date(2026,1,1),date(2026,1,31),True)

def result(report):
    return (tuple((row.code,row.name,row.active,row.parent,row.opening,row.debit,row.credit,row.closing,row.columns)
                  for row in report.rows),report.totals)

class TrialBalanceCore(unittest.TestCase):
    def test_closed_ledger_oracle_and_account_order(self):
        rows = [('110', 'Kas', True, None, 1000, 100, 60, 1040),
                ('120', 'Piutang', True, None, 200, 540, 400, 340),
                ('310', 'Ekuitas', True, None, -1200, 0, 180, -1380),
                ('410', 'Pendapatan', True, None, 0, 540, 540, 0),
                ('510', 'Beban', False, None, 0, 60, 60, 0)]
        report = candidate.read(Connection(rows), period(candidate))
        self.assertEqual(report.totals, (1200,1200,1240,1240,1380,1380))
        self.assertEqual([x.code for x in report.rows],['110','120','310','410','510'])
        self.assertFalse(report.rows[-1].active)

    def test_prior_implementation_matches_mixed_signs_huge_decimal_values_and_exact_sql(self):
        rng = random.Random(69)
        rows=[]
        for i in range(1500):
            o,d,k = (Decimal(n) for n in (rng.randint(-10**30,10**30),rng.randint(0,10**24),rng.randint(0,10**24)))
            close = Decimal(int(o)+int(d)-int(k))
            rows.extend([(f'{i:04}a','A',i%2==0,None,o,d,k,close),
                         (f'{i:04}b','B',True,'ROOT',o.copy_negate(),k,d,close.copy_negate())])
        before, after = Connection(rows),Connection(rows)
        self.assertEqual(result(baseline.read(before,period(baseline))),result(candidate.read(after,period(candidate))))
        self.assertEqual(before.calls,after.calls)

    def test_rejects_unbalanced_invalid_fraction_negative_and_inconsistent_rows(self):
        for o,d,k,c in [(0,1,0,1),(0,1,0,2),(0,Decimal('1.1'),0,0),(0,-1,0,-1)]:
            for mod in (baseline,candidate):
                with self.subTest(row=(o,d,k,c),mod=mod.__name__), self.assertRaises(ValueError):
                    mod.read(Connection([('A','A',True,None,o,d,k,c)]),period(mod))

    def test_zero_empty_and_one_day_period(self):
        self.assertEqual(candidate.read(Connection([]),period(candidate)).totals,(0,0,0,0,0,0))
        selected = candidate.period({'awal':'31-01-2026','akhir':'31-01-2026','nol':'1'},date(2026,9,1))
        self.assertEqual(selected,candidate.Period(date(2026,1,31),date(2026,1,31),True))

if __name__=='__main__':
    unittest.main()
