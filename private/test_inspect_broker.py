"""Synthetic broker/child controls; no PostgreSQL or network access."""
import unittest
from types import SimpleNamespace
from contextlib import nullcontext
from unittest.mock import patch
from pathlib import Path
import inspect_broker as broker
import inspect_child as child

class Tests(unittest.TestCase):
    def test_default_dispatch_keeps_socket_only(self):
        script=Path(__file__).with_name('entrypoint.sh').read_text()
        self.assertIn('0:) exec /usr/local/bin/lajur-socket-bootstrap',script)
        self.assertIn('1:--dry-run)',script)
        self.assertNotIn('--activate',script)
        self.assertNotIn('listen_addresses',script)
    def test_nonroot_never_spawns_child(self):
        with patch.object(broker.os,'geteuid',return_value=123),patch.object(broker.subprocess,'run') as run:
            with self.assertRaises(ValueError):broker.run({})
            run.assert_not_called()
    def test_root_check_and_filtered_inputs(self):
        values={'LAJUR_LEDGER_0_PASSWORD':'synthetic','LAJUR_LEDGER_999_PASSWORD':'reject',
                'LAJUR_CONFIG_JSON_B64':'synthetic','LAJUR_QA_MIGRATOR_PASSWORD':'do-not-forward',
                'LAJUR_QA_DEMO_0_PASSWORD':'do-not-forward','PGHOST':'reject','DATABASE_URL':'reject'}
        with patch.object(broker.os,'geteuid',return_value=0),patch.object(broker,'inspect_local_target',return_value=SimpleNamespace(local_checks_passed=True)), \
             patch.object(broker.subprocess,'run',return_value=SimpleNamespace(stdout=b'QA_PRIVATE_PREFLIGHT_PASSED\n')) as run:
            self.assertTrue(broker.run(values))
        args,kwargs=run.call_args
        self.assertEqual(args[0],broker._CHILD)
        self.assertEqual(kwargs['env']['LAJUR_LEDGER_0_PASSWORD'],'synthetic')
        for name in ('LAJUR_LEDGER_999_PASSWORD','LAJUR_QA_MIGRATOR_PASSWORD','LAJUR_QA_DEMO_0_PASSWORD','PGHOST','DATABASE_URL'):self.assertNotIn(name,kwargs['env'])
    def test_incorrect_child_result_fails(self):
        with patch.object(broker.os,'geteuid',return_value=0),patch.object(broker,'inspect_local_target',return_value=SimpleNamespace(local_checks_passed=True)), \
             patch.object(broker.subprocess,'run',return_value=SimpleNamespace(stdout=b'unexpected')):
            with self.assertRaises(ValueError):broker.run({})
    def test_first_install_actions_use_fixed_broker_and_filtered_proofs(self):
        values={'LAJUR_QA_PREINSTALL_APPROVAL_B64':'synthetic','LAJUR_QA_MIGRATOR_PASSWORD':'synthetic',
                'LAJUR_QA_DEMO_0_PASSWORD':'synthetic','PGHOST':'not-allowed'}
        with patch.object(broker.os,'geteuid',return_value=0),patch.object(broker,'inspect_local_target',return_value=SimpleNamespace(local_checks_passed=True)), \
             patch.object(broker.subprocess,'run',return_value=SimpleNamespace(stdout=b'QA_FIRST_MIGRATE_PASSED\n')) as run:
            self.assertTrue(broker.run(values,'first-migrate'))
        args,kwargs=run.call_args
        self.assertEqual(args[0],broker._BOOTSTRAP+['first-migrate'])
        self.assertEqual(kwargs['env']['LAJUR_QA_PREINSTALL_APPROVAL_B64'],'synthetic')
        self.assertNotIn('PGHOST',kwargs['env'])
        self.assertNotIn('LAJUR_QA_DEMO_0_PASSWORD',kwargs['env'])
        with self.assertRaises(ValueError):broker.run(values,'anything-else')
    def test_child_rejects_wrong_os_user_before_connect(self):
        with patch.object(child.os,'geteuid',return_value=999),patch.object(child.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=998)), \
             patch.object(child.psycopg,'connect') as connect:
            with self.assertRaises(ValueError):child.main()
            connect.assert_not_called()
    def test_child_uses_two_fixed_sockets_and_does_not_authorize(self):
        seen=[]
        def connect(**kwargs):seen.append(kwargs);return nullcontext(SimpleNamespace())
        with patch.object(child.os,'geteuid',return_value=999),patch.object(child.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)), \
             patch.object(child.psycopg,'connect',side_effect=connect),patch.object(child,'prepare',return_value=SimpleNamespace(apply_allowed=False)), \
             patch('builtins.print') as output:
            child.main()
        self.assertEqual([x['dbname'] for x in seen],['postgres','lajur_pilot_qa'])
        self.assertTrue(all(x['host']=='/var/run/postgresql' and x['user']=='postgres' for x in seen))
        output.assert_called_once_with('QA_PRIVATE_PREFLIGHT_PASSED')
        with patch.object(child.os,'geteuid',return_value=999),patch.object(child.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)), \
             patch.object(child.psycopg,'connect',side_effect=connect),patch.object(child,'prepare',return_value=SimpleNamespace(apply_allowed=True)):
            with self.assertRaises(ValueError):child.main()

if __name__=='__main__':unittest.main()
