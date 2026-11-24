"""Offline contract tests; no PostgreSQL, roles or migrations are created."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from contextlib import contextmanager
from django.conf import settings
settings.configure(SECRET_KEY='fixture',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime'],AUTH_USER_MODEL='django_runtime.User',DATABASES={})
import django
django.setup()
import install_draft_migrations as subject
import manual_pilot_trusted_source as trusted
import pilot_registry_installation as proof
import phase_evidence as phases

REGISTRY=SimpleNamespace(target=SimpleNamespace(database='lajur_pilot_qa'),target_id='synthetic-id',generation=1)
ROW=('lajur_pilot_qa','lajur_qa_migrator','lajur_qa_migrator',True,'180007','','lajur_identity',False,False,False,False,False,'lajur_qa_migrator')
class Cursor:
    def __init__(self,row,marker):self.row,self.marker,self.calls=row,marker,[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def execute(self,sql,*args):self.calls.append(sql)
    def fetchone(self):return self.row
    def fetchall(self):return self.marker
class Connection:
    vendor='postgresql';in_atomic_block=True
    def __init__(self,row=ROW,marker=None):
        self.c=Cursor(row,[('synthetic-id',1,'r',False,False,True,False,False,False,False,False,False)] if marker is None else marker)
        self.connection=SimpleNamespace(info=SimpleNamespace(host=subject.SOCKET,port=subject.PORT))
        self.settings_dict={'HOST':subject.SOCKET,'PORT':str(subject.PORT)}
    def cursor(self):return self.c
class Tests(unittest.TestCase):
    def test_pinned_graph_uses_no_connection(self):self.assertEqual(len(subject.check_graph()),28)
    def test_bad_graph_refused_before_registry(self):
        with patch.object(subject,'GRAPH_SHA','0'*64),patch.object(trusted,'load_server_registry') as registry:
            with self.assertRaises(ValueError):subject.install()
            registry.assert_not_called()
    def test_missing_recovery_refuses_before_sql(self):
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True),patch.object(proof,'verify_recovery_proofs',return_value=False):
            with self.assertRaises(ValueError):subject.install()
    def test_forward_plan_only_runs_inside_transaction(self):
        import django.db
        from django.db import transaction
        nodes=subject.check_graph();c=Connection();c.in_atomic_block=False
        state=[]
        @contextmanager
        def atomic():
            c.in_atomic_block=True
            try:
                yield
                state.append('commit')
            except Exception:
                state.append('rollback')
                raise
            finally:c.in_atomic_block=False
        migration=SimpleNamespace(app_label='django_runtime',name='0013_manualjournaldraft_archived_at')
        first=SimpleNamespace(loader=SimpleNamespace(applied_migrations={}),migration_plan=lambda roots:[(migration,False)],migrate=Mock())
        final=SimpleNamespace(loader=SimpleNamespace(applied_migrations={n:None for n in nodes}))
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True),patch.object(proof,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(django.db,'connection',c),patch.object(transaction,'atomic',atomic),patch('django.db.migrations.executor.MigrationExecutor',side_effect=[first,final]):
            subject.install()
        first.migrate.assert_called_once_with(subject.ROOTS)
        self.assertEqual(state,['commit'])
        state.clear();first.migration_plan=lambda roots:[(migration,True)];first.migrate.reset_mock()
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True),patch.object(proof,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(django.db,'connection',c),patch.object(transaction,'atomic',atomic),patch('django.db.migrations.executor.MigrationExecutor',return_value=first):
            with self.assertRaises(ValueError):subject.install()
        first.migrate.assert_not_called();self.assertEqual(state,['rollback'])
    def test_first_install_requires_preproof_before_migrating(self):
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True), \
             patch.object(phases,'verify_preinstall',side_effect=ValueError),patch.object(subject,'_install_verified') as apply:
            with self.assertRaises(ValueError):subject.install_first()
            apply.assert_not_called()
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True), \
             patch.object(phases,'verify_preinstall',return_value='synthetic'),patch.object(subject,'_install_verified') as apply:
            subject.install_first();apply.assert_called_once()
    def test_upgrade_requires_postproof_before_migrating(self):
        with patch.object(trusted,'load_server_registry',return_value=REGISTRY),patch.object(trusted,'_assert_qa_registry',create=True), \
             patch.object(proof,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall',side_effect=ValueError), \
             patch.object(subject,'_install_verified') as apply:
            with self.assertRaises(ValueError):subject.install()
            apply.assert_not_called()
    def test_target_requires_exact_identity_and_marker(self):
        c=Connection();subject._target(c,REGISTRY);self.assertEqual(len(c.c.calls),2)
        self.assertNotIn('data_directory',c.c.calls[0])
        for row in [ROW[:1]+('wrong_role',)+ROW[2:],ROW[:3]+(False,)+ROW[4:],ROW[:5]+('0.0.0.0',)+ROW[6:],ROW[:-1]+('other',)]:
            with self.assertRaises(ValueError):subject._target(Connection(row=row),REGISTRY)
        wrong_socket=Connection();wrong_socket.connection.info.host='/unexpected'
        with self.assertRaises(ValueError):subject._target(wrong_socket,REGISTRY)
        wrong_port=Connection();wrong_port.connection.info.port=5433
        with self.assertRaises(ValueError):subject._target(wrong_port,REGISTRY)
        wrong_settings=Connection();wrong_settings.settings_dict['HOST']='/unexpected'
        with self.assertRaises(ValueError):subject._target(wrong_settings,REGISTRY)
        with self.assertRaises(ValueError):subject._target(Connection(marker=[]),REGISTRY)
        with self.assertRaises(ValueError):subject._target(Connection(marker=[('synthetic-id',1,'r',False,False,True,True,False,False,False,False,False)]),REGISTRY)
        with self.assertRaises(ValueError):subject._target(Connection(),SimpleNamespace(target=SimpleNamespace(database='other')))

if __name__=='__main__':unittest.main()
