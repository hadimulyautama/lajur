"""Mocked role-update contract; no live database, passwords or Railway."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from psycopg import sql
from psycopg.pq import TransactionStatus
import dedicated_role_provision as provision

class Ctx:
    def __init__(self,registry):self.registry=registry;self.target=SimpleNamespace(receipt=b'synthetic')
    def roles_for(self,registry):return ('lajur_identity_web','lajur_a','lajur_b')
    def recheck(self,receipt):return True
class Admin:
    def __init__(self,fail_at=None,bad_logging=False,already=False):
        self.autocommit=True;self.info=SimpleNamespace(host='/var/run/postgresql',port=5432,transaction_status=TransactionStatus.IDLE)
        self.pgconn=SimpleNamespace(encrypt_password=lambda *_:b'SCRAM-SHA-256$4096:c2FsdA==$c3RvcmVk:a2V5')
        self.fail_at=fail_at;self.bad_logging=bad_logging;self.already=already;self.events=[];self.writes=0
    @contextmanager
    def transaction(self):
        try:yield
        except Exception:self.events.append('rollback');raise
        else:self.events.append('commit')
    def execute(self,query,args=None):
        if isinstance(query,sql.Composable):
            self.writes+=1
            # The fake verifier is allowed, the synthetic cleartext is not.
            assert 'fixture-secret' not in query.as_string()
            if self.writes==self.fail_at:raise ValueError('simulated failure')
            return SimpleNamespace()
        if query.startswith('SET LOCAL'):return SimpleNamespace()
        if "current_setting('log_statement')" in query:
            row=('all' if self.bad_logging else 'none','-1','-1','0','off','panic','','','')
        elif 'pg_extension' in query:row=(0,)
        elif 'rolpassword IS NULL' in query:
            roles=('lajur_qa_migrator','lajur_identity_web','lajur_a','lajur_b')
            rows=[(name,True,False,False,False,False,False,False,False,not self.already) for name in roles]
            return SimpleNamespace(fetchall=lambda:rows)
        elif "rolpassword LIKE 'SCRAM" in query:row=(4,)
        else:raise AssertionError('unexpected query')
        return SimpleNamespace(fetchone=lambda:row)

def inputs():
    registry=SimpleNamespace(bindings=(SimpleNamespace(secret=lambda:'fixture-secret-aaaaaaaaaa'),SimpleNamespace(secret=lambda:'fixture-secret-bbbbbbbbbb')))
    values={'LAJUR_QA_MIGRATOR_PASSWORD':'fixture-secret-cccccccccc','LAJUR_PILOT_IDENTITY_PASSWORD':'fixture-secret-dddddddddd'}
    return registry,values
class Tests(unittest.TestCase):
    def call(self,admin):
        registry,values=inputs();ctx=Ctx(registry)
        with patch.object(provision,'DedicatedContext',Ctx):return provision.provision(admin,registry,ctx,values)
    def test_four_roles_success_atomic(self):
        admin=Admin();self.assertTrue(self.call(admin));self.assertEqual(admin.writes,4);self.assertEqual(admin.events,['commit'])
    def test_error_rolls_back(self):
        admin=Admin(fail_at=2)
        with self.assertRaises(ValueError):self.call(admin)
        self.assertEqual(admin.events,['rollback'])
    def test_bad_logging_and_existing_password_rejected_before_updates(self):
        for kwargs in ({'bad_logging':True},{'already':True}):
            admin=Admin(**kwargs)
            with self.assertRaises(ValueError):self.call(admin)
            self.assertEqual(admin.writes,0);self.assertEqual(admin.events,['rollback'])
if __name__=='__main__':unittest.main()
