"""Offline checks; synthetic roles only, no SQL connection."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from psycopg.pq import TransactionStatus
import dedicated_role_readiness as check

class Context:
    def __init__(self,registry):self.registry=registry;self.target=SimpleNamespace(receipt=b'fixture')
    def roles_for(self,registry):return ('lajur_identity_web','lajur_a','lajur_b')
    def check_session(self,*args,**kwargs):return True
    def recheck(self,*args):return True

class Admin:
    def __init__(self,rows):
        self.autocommit=True;self.info=SimpleNamespace(host='/var/run/postgresql',port=5432,transaction_status=TransactionStatus.IDLE);self.rows=rows;self.queries=[]
    def transaction(self):return nullcontext()
    def execute(self,query,args=None):
        self.queries.append(query)
        return SimpleNamespace(fetchall=lambda:self.rows)

def good():
    return [(name,True,False,False,False,False,False,False,False,True) for name in ('lajur_qa_migrator','lajur_identity_web','lajur_a','lajur_b')]

class Tests(unittest.TestCase):
    def run_check(self,rows):
        registry=object();ctx=Context(registry);admin=Admin(rows)
        with patch.object(check,'DedicatedContext',Context):result=check.check(admin,registry,ctx)
        return result,admin
    def test_all_roles_scram_and_nonprivileged(self):
        value,admin=self.run_check(good());self.assertTrue(value)
        self.assertEqual(admin.queries[0],'SET TRANSACTION READ ONLY')
        self.assertTrue(all(q.startswith(('SET TRANSACTION READ ONLY','SELECT ')) for q in admin.queries))
    def test_password_missing_superuser_and_unknown_role_rejected(self):
        for index,value in ((9,False),(3,True),(0,'wrong')):
            rows=good();row=list(rows[1]);row[index]=value;rows[1]=tuple(row)
            with self.subTest(index=index),self.assertRaises(ValueError):self.run_check(rows)
    def test_extra_or_missing_role_rejected(self):
        for rows in (good()[:-1],good()+[good()[0]]):
            with self.assertRaises(ValueError):self.run_check(rows)
if __name__=='__main__':unittest.main()
