"""Offline ordering/refusal tests; no database or hosted acceptance."""
import unittest
import hashlib
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import disposable_allocate as a

class Admin:
    def __init__(self):self.autocommit=True;self.info=SimpleNamespace(host=a.disposable_target.SOCKET,port=5432);self.events=[]
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def transaction(self):self.events.append('transaction');return nullcontext()
    def execute(self,query,args=None):
        if 'pg_try_advisory_lock' in query:self.events.append('lock');value=(True,)
        elif 'pg_advisory_unlock' in query:self.events.append('unlock');value=(True,)
        elif query=='SET TRANSACTION READ ONLY':self.events.append('readonly');value=None
        else:raise AssertionError('unexpected query')
        return SimpleNamespace(fetchone=lambda:value)

class Tests(unittest.TestCase):
    def exercise(self,valid=True):
        admin=Admin();observed=SimpleNamespace(metadata_matches=True,cluster_matches=True)
        def verify(connection,receipt):
            self.assertIs(connection,admin);admin.events.append('verify')
            if not valid:raise ValueError('wrong target')
            return observed
        def allocate(registry,connection,open_target):
            self.assertIs(connection,admin);admin.events.append('allocate')
        with patch.object(a,'APPROVED_INSTALL_RECEIPT_SHA256',hashlib.sha256(b'fixture').hexdigest()),patch.object(a.os,'geteuid',return_value=99),patch.object(a.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=99)), \
             patch('manual_pilot_trusted_source.load_server_registry',return_value=object()),patch('manual_pilot_trusted_source._assert_qa_registry'), \
             patch.object(a.psycopg,'connect',return_value=admin),patch.object(a.disposable_binding,'verify_on_same_session',side_effect=verify), \
             patch.object(a.allocate_qa,'_allocate_verified',side_effect=allocate):
            if valid:a.allocate(b'fixture')
            else:
                with self.assertRaises(ValueError):a.allocate(b'fixture')
        return admin.events
    def test_valid_binding_precedes_allocator_on_same_session(self):
        self.assertEqual(self.exercise(),['lock','transaction','readonly','verify','allocate','unlock'])
    def test_wrong_target_never_reaches_allocator(self):
        self.assertEqual(self.exercise(False),['lock','transaction','readonly','verify','unlock'])
    def test_default_receipt_pins_reject_before_connection(self):
        import disposable_binding
        with self.assertRaises(ValueError):disposable_binding._check_receipt(b'{}',1)
    def test_missing_or_wrong_approval_pin_denies(self):
        with self.assertRaises(ValueError):a._check_install_approval(b'fixture')
        with patch.object(a,'APPROVED_INSTALL_RECEIPT_SHA256','a'*64),self.assertRaises(ValueError):a._check_install_approval(b'fixture')
    def test_wrong_os_user_cannot_start(self):
        with patch.object(a,'APPROVED_INSTALL_RECEIPT_SHA256',hashlib.sha256(b'fixture').hexdigest()),patch.object(a.os,'geteuid',return_value=100),patch.object(a.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=99)),patch.object(a.psycopg,'connect') as conn:
            with self.assertRaises(ValueError):a.allocate(b'fixture')
            conn.assert_not_called()
if __name__=='__main__':unittest.main()
