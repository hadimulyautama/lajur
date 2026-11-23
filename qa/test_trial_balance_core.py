"""Local synthetic arithmetic parity, not an RLS or PostgreSQL test."""
from pathlib import Path
import sqlite3
import sys
import unittest
root=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(root),str(root/'runtime')]
from lajur.accounting import trial_balance, ValidationError
from hosted_profile.trial_balance_core import _trial_balance_for_verified_reader

class Adapter:
    def __init__(self,db): self.db=db
    def execute(self,query,params):
        return self.db.execute(query.replace('ledger.','').replace('%s','?'),params)

class TrialBalanceParity(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE accounts(company_id TEXT,id TEXT,code TEXT,name TEXT,kind TEXT);
        CREATE TABLE journal_entries(company_id TEXT,id TEXT,effective_date TEXT,state TEXT);
        CREATE TABLE journal_lines(company_id TEXT,id TEXT,entry_id TEXT,account_id TEXT,debit_minor INTEGER,credit_minor INTEGER);''')
        for company,amount in [('A',125000),('B',250000)]:
            self.db.executemany('INSERT INTO accounts VALUES(?,?,?,?,?)',[(company,'cash','100','Kas','asset'),(company,'expense','500','Beban','expense')])
            for e,date,state,value in [('opening','2025-12-31','posted',10000),('period','2026-01-02','posted',amount),('draft','2026-01-03','draft',900000)]:
                self.db.execute('INSERT INTO journal_entries VALUES(?,?,?,?)',(company,e,date,state))
                self.db.executemany('INSERT INTO journal_lines VALUES(?,?,?,?,?,?)',[(company,e+'1',e,'expense',value,0),(company,e+'2',e,'cash',0,value)])
    def tearDown(self): self.db.close()
    def test_two_tenants_match_original_posted_only(self):
        values=[]
        for company in ('A','B'):
            original=sqlite3.connect(':memory:');original.row_factory=sqlite3.Row
            original.executescript('CREATE TABLE accounts(id TEXT,code TEXT,name TEXT,kind TEXT);CREATE TABLE journal_entries(id TEXT,effective_date TEXT,state TEXT);CREATE TABLE journal_lines(id TEXT,entry_id TEXT,account_id TEXT,debit_minor INTEGER,credit_minor INTEGER);')
            for table,cols in [('accounts','id,code,name,kind'),('journal_entries','id,effective_date,state'),('journal_lines','id,entry_id,account_id,debit_minor,credit_minor')]:
                data=self.db.execute('SELECT '+cols+' FROM '+table+' WHERE company_id=?',(company,)).fetchall()
                placeholders=','.join('?' for _ in cols.split(','));original.executemany('INSERT INTO '+table+' VALUES('+placeholders+')',data)
            expected=trial_balance(original,'2026-01-01','2026-01-31')
            actual=_trial_balance_for_verified_reader(Adapter(self.db),company,'2026-01-01','2026-01-31')
            self.assertEqual(actual,expected);values.append(actual);original.close()
        self.assertNotEqual(values[0],values[1])
        self.assertEqual(values[0][1]['debit'],125000)
        self.assertEqual(values[1][1]['debit'],250000)
    def test_reversed_period_is_rejected(self):
        with self.assertRaises(ValidationError):_trial_balance_for_verified_reader(Adapter(self.db),'A','2026-02-01','2026-01-01')
        with self.assertRaises(ValidationError):_trial_balance_for_verified_reader(Adapter(self.db),'A','not-a-date','2026-01-01')

if __name__=='__main__':unittest.main()
