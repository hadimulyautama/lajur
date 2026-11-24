"""Synthetic 0.27 source-schema lineage; SQLite only, not PG/RLS acceptance."""
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT),str(ROOT/'runtime')]
from lajur import accounting
from lajur.db import initialize,connect
from hosted_profile.trial_balance_core import _trial_balance_for_verified_reader

class SQLiteTwoCompanyAdapter:
    def __init__(self,connection):self.connection=connection
    def execute(self,query,params):
        return self.connection.execute(query.replace('ledger.','').replace('%s','?'),params)

class CanonicalReportLineage(unittest.TestCase):
    def test_exact_migrations_post_replay_and_nonposting(self):
        with TemporaryDirectory(prefix='lajur-lineage-synthetic-') as folder:
            paths=[]; originals=[]
            for company,amount in (('A','125000'),('B','250000')):
                path=Path(folder)/(company+'.sqlite3');initialize(path);paths.append(path)
                with connect(path) as conn:
                    conn.execute("INSERT INTO company(id,name,currency,inventory_method,created_at) VALUES(1,?,'IDR','AVERAGING','2026-01-01')",('Contoh '+company,))
                    conn.execute("INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES('actor','fixture@example.invalid','Contoh','unused','owner',1,'2026-01-01')")
                    conn.execute("INSERT INTO accounts(id,code,name,kind,created_at) VALUES('cash','100','Kas Contoh','asset','2026-01-01')")
                    conn.execute("INSERT INTO accounts(id,code,name,kind,created_at) VALUES('expense','500','Beban Contoh','expense','2026-01-01')")
                    actor=conn.execute("SELECT * FROM users WHERE id='actor'").fetchone()
                    payload={'date':'2026-01-02','description':'Sintetis','lines':[{'account_id':'expense','debit':amount,'credit':'0','description':'beban'},{'account_id':'cash','debit':'0','credit':amount,'description':'kas'}]}
                    key='fixture_manual_key_'+company
                    identity=accounting.create_manual(conn,actor,payload,key)
                    self.assertEqual(accounting.create_manual(conn,actor,payload,key),identity)
                    self.assertEqual(conn.execute('SELECT count(*) FROM journal_entries').fetchone()[0],1)
                    before=accounting.trial_balance(conn,'2026-01-01','2026-01-31')
                    # A separate unposted canonical journal is a negative case;
                    # this is not the hosted manual-draft table.
                    conn.execute("INSERT INTO documents(id,kind,number,effective_date,description,total_minor,status,created_at,created_by) VALUES('unposted-doc','manual','JRN-PENDING','2026-01-03','synthetic',900000,'posted','2026-01-03','actor')")
                    conn.execute("INSERT INTO journal_entries(id,document_id,effective_date,state,description,created_at) VALUES('unposted','unposted-doc','2026-01-03','draft','synthetic','2026-01-03')")
                    conn.execute("INSERT INTO journal_lines VALUES('unposted-a','unposted','expense',900000,0,'synthetic')")
                    conn.execute("INSERT INTO journal_lines VALUES('unposted-b','unposted','cash',0,900000,'synthetic')")
                    self.assertEqual(accounting.trial_balance(conn,'2026-01-01','2026-01-31'),before)
                    originals.append(before)
            merged=sqlite3.connect(':memory:');merged.row_factory=sqlite3.Row
            try:
                merged.execute('ATTACH DATABASE ? AS a',(str(paths[0]),))
                merged.execute('ATTACH DATABASE ? AS b',(str(paths[1]),))
                for table in ('accounts','journal_entries','journal_lines'):
                    # Explicit literals are synthetic tenant labels, never runtime authority.
                    merged.execute('CREATE TEMP VIEW '+table+' AS SELECT \'A\' AS company_id,* FROM a.'+table+' UNION ALL SELECT \'B\' AS company_id,* FROM b.'+table)
                for company,expected in zip(('A','B'),originals):
                    actual=_trial_balance_for_verified_reader(SQLiteTwoCompanyAdapter(merged),company,'2026-01-01','2026-01-31')
                    self.assertEqual(actual,expected)
                self.assertEqual(originals[0][1]['debit'],12500000)
                self.assertEqual(originals[1][1]['debit'],25000000)
            finally:merged.close()

if __name__=='__main__':unittest.main()
