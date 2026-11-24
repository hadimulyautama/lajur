"""Offline bootstrap dispatch; no DB, network or actual secrets."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
import bootstrap_first as entry
import django
import django.conf
import install_draft_migrations as migrations
import seed_demo_identity as seed
import allocate_qa as allocation

class Tests(unittest.TestCase):
    def setUp(self):
        self.values={'LAJUR_QA_MIGRATOR_PASSWORD':'synthetic-password-000','LAJUR_QA_DEMO_0_EMAIL':'a@fixture.invalid',
            'LAJUR_QA_DEMO_0_PASSWORD':'synthetic-password-a','LAJUR_QA_DEMO_1_EMAIL':'b@fixture.invalid',
            'LAJUR_QA_DEMO_1_PASSWORD':'synthetic-password-b'}
    def test_reject_before_django_on_wrong_actor_or_action(self):
        with patch.object(entry.os,'geteuid',return_value=0),patch.object(entry.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)),patch.object(django,'setup') as setup:
            with self.assertRaises(ValueError):entry.main('first-migrate',self.values)
            setup.assert_not_called()
        with self.assertRaises(ValueError):entry.main('activate',self.values)
    def test_allocate_calls_guarded_component_without_migrator_password(self):
        with patch.object(entry.os,'geteuid',return_value=999),patch.object(entry.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)), \
             patch.object(allocation,'allocate') as allocate,patch('builtins.print'):
            entry.main('first-allocate',{})
        allocate.assert_called_once()
    def test_migrate_uses_fixed_socket_and_verified_component(self):
        settings=SimpleNamespace(configured=False,configure=Mock())
        with patch.object(entry.os,'geteuid',return_value=999),patch.object(entry.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)), \
             patch.object(django.conf,'settings',settings),patch.object(django,'setup'),patch.object(migrations,'install_first') as install,patch('builtins.print'):
            entry.main('first-migrate',self.values)
        install.assert_called_once();cfg=settings.configure.call_args.kwargs['DATABASES']['default']
        self.assertEqual((cfg['HOST'],cfg['PORT'],cfg['NAME'],cfg['USER']),('/var/run/postgresql','5432','lajur_pilot_qa','lajur_qa_migrator'))
    def test_seed_passes_only_two_credentials_to_guarded_component(self):
        settings=SimpleNamespace(configured=False,configure=Mock())
        with patch.object(entry.os,'geteuid',return_value=999),patch.object(entry.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=999)), \
             patch.object(django.conf,'settings',settings),patch.object(django,'setup'),patch.object(seed,'seed_first') as seed_first,patch('builtins.print'):
            entry.main('first-seed',self.values)
        seed_first.assert_called_once_with((('a@fixture.invalid','synthetic-password-a'),('b@fixture.invalid','synthetic-password-b')))

if __name__=='__main__':unittest.main()
