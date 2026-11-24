"""Offline session-selection contract; no PostgreSQL is contacted."""
from contextlib import nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_staff_readiness  # Synthetic Django settings, no DB connection.
from django.core.exceptions import PermissionDenied
from hosted_profile import trial_balance_reader as reader

class SessionBindingTests(unittest.TestCase):
    def test_switch_uses_server_membership_and_distinct_signed_roles(self):
        members=[SimpleNamespace(user_id='actor',company_id='company-a'),SimpleNamespace(user_id='actor',company_id='company-b')]
        bindings=[SimpleNamespace(actor='actor',company='company-a',role='reader_a',secret=lambda:'fixture-a'),SimpleNamespace(actor='actor',company='company-b',role='reader_b',secret=lambda:'fixture-b')]
        registry=SimpleNamespace(identity_role='identity',target=object(),reader_bindings=bindings)
        seen=[];connections=[]
        def make_role(target,role,secret):
            conn=Mock();conn.info=SimpleNamespace(backend_pid=42);conn.transaction.return_value=nullcontext()
            selected='company-a' if role=='reader_a' else 'company-b'
            conn.execute.side_effect=lambda statement,*args:SimpleNamespace(fetchall=lambda:[('actor',selected,role,42,True)])
            connections.append(conn);seen.append(role);return SimpleNamespace(open_connection=lambda:conn)
        with patch.object(reader,'active_membership',side_effect=members),patch.object(reader,'draft_access',return_value=(True,True)),patch('hosted_profile.registry.current_registry',return_value=registry),patch('hosted_profile.identity_target.verify_identity_registry'),patch('verified_standalone._validate'),patch('standalone_target_registry.server_role',side_effect=make_role),patch.object(reader,'_reader_guard'),patch.object(reader,'_trial_balance_for_verified_reader',side_effect=lambda conn,company,start,end:company):
            self.assertEqual(reader.read_for_session(object(),'2026-01-01','2026-01-31'),'company-a')
            self.assertEqual(reader.read_for_session(object(),'2026-01-01','2026-01-31'),'company-b')
        self.assertEqual(seen,['reader_a','reader_b'])
        for conn in connections:
            statements=[call.args[0] for call in conn.execute.call_args_list]
            self.assertEqual(statements[0],'SET TRANSACTION READ ONLY')
            self.assertTrue(all('INSERT' not in s.upper() and 'UPDATE' not in s.upper() and 'DELETE' not in s.upper() for s in statements))
            conn.close.assert_called_once()

    def test_viewer_and_missing_reader_refuse_without_ledger_write(self):
        with patch.object(reader,'active_membership',return_value=SimpleNamespace(user_id='actor',company_id='company')),patch.object(reader,'draft_access',return_value=(True,False)),patch('hosted_profile.registry.current_registry') as registry:
            with self.assertRaises(PermissionDenied):reader.read_for_session(object(),'2026-01-01','2026-01-31')
            registry.assert_not_called()
        registry=SimpleNamespace(identity_role='identity',target=object(),reader_bindings=())
        with patch.object(reader,'active_membership',return_value=SimpleNamespace(user_id='actor',company_id='company')),patch.object(reader,'draft_access',return_value=(True,True)),patch('hosted_profile.registry.current_registry',return_value=registry),patch('hosted_profile.identity_target.verify_identity_registry'),patch('verified_standalone._validate'),patch('standalone_target_registry.server_role') as role:
            with self.assertRaises(PermissionDenied):reader.read_for_session(object(),'2026-01-01','2026-01-31')
            role.assert_not_called()

if __name__=='__main__':unittest.main()
