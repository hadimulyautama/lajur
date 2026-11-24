"""Offline synthetic contract checks; no real PostgreSQL or Railway."""
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import Mock,patch
import unittest
import psycopg
from psycopg.pq import TransactionStatus
import disposable_installer as installer

TARGET='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
REGISTRY=SimpleNamespace(target_id=TARGET,generation=1,target=SimpleNamespace(database='lajur_pilot_qa'),bindings=(SimpleNamespace(actor='a'),SimpleNamespace(actor='b')))
class Connection:
    def __init__(self,row,roles=8,public=0,runtime=0):
        self.info=SimpleNamespace(host=installer.disposable_target.SOCKET,port=5432,transaction_status=TransactionStatus.INTRANS)
        self.row=row;self.roles=roles;self.public=public;self.runtime=runtime;self.calls=[]
    def execute(self,sql,args=None):
        self.calls.append(sql)
        if 'current_database()' in sql:value=self.row
        elif 'FROM pg_catalog.pg_roles WHERE rolname LIKE' in sql:value=(self.roles,)
        elif 'x.grantee=0' in sql:value=(self.public,)
        elif 'CROSS JOIN unnest' in sql:value=(self.runtime,)
        else:raise AssertionError('unexpected SQL')
        return SimpleNamespace(fetchone=lambda:value)

def row():
    return ('postgres','postgres','postgres',True,'180007','',str(installer.disposable_target.PGDATA),'12345',0,'lajur_qa_migrator','lajur-qa-db-v1:'+TARGET+':1')

class Tests(unittest.TestCase):
    def inspect(self,conn,roles_ok=True):
        specs=tuple((str(i),i<3) for i in range(8))
        with patch.object(psycopg,'Connection',Connection),patch.object(installer.disposable_binding,'_check_receipt',return_value={'system_identifier':'12345'}),patch.object(installer.disposable_target,'_validate_environment'),patch.object(installer.allocation,'_specs',return_value=specs),patch.object(installer.allocation,'_role_state',return_value=roles_ok),patch.object(installer.allocation,'_external_connect_denied') as deny:
            result=installer._admin_scope(conn,REGISTRY,b'fixture')
            deny.assert_called_once();return result
    def test_matching_fixture_is_read_only(self):
        conn=Connection(row());self.assertEqual(self.inspect(conn)['system_identifier'],'12345')
        self.assertTrue(all(q.lstrip().startswith('SELECT ') for q in conn.calls))
    def test_wrong_database_cluster_or_role_is_rejected(self):
        for index,bad in ((0,'other'),(1,'web'),(2,'web'),(3,False),(4,'180006'),(5,'*'),(6,'/wrong'),(7,'999'),(8,1),(9,'postgres'),(10,'wrong')):
            values=list(row());values[index]=bad
            with self.subTest(index=index),self.assertRaises(ValueError):self.inspect(Connection(tuple(values)))
        for conn in (Connection(row(),roles=9),Connection(row(),public=1),Connection(row(),runtime=1)):
            with self.assertRaises(ValueError):self.inspect(conn)
        with self.assertRaises(ValueError):self.inspect(Connection(row()),roles_ok=False)
    def test_authority_cannot_run_when_guard_rejects(self):
        @contextmanager
        def denied(receipt):raise ValueError('fixture denied');yield
        with patch.object(installer,'_guarded',denied),patch('install_draft_authority._install_verified') as apply:
            with self.assertRaises(ValueError):installer.run('authority',b'fixture',{})
            apply.assert_not_called()
    def test_authority_calls_existing_engine_only_inside_guard(self):
        @contextmanager
        def approved(receipt):yield REGISTRY,'synthetic-admin'
        with patch.object(installer,'_guarded',approved),patch('install_draft_authority._sql_files',return_value=('fixture',)),patch('install_draft_authority._install_verified') as apply:
            installer.run('authority',b'fixture',{})
            apply.assert_called_once_with(REGISTRY,'synthetic-admin',installer._open_target,('fixture',))
    def test_seed_rejects_non_synthetic_email_before_seed(self):
        @contextmanager
        def approved(receipt):yield REGISTRY,'synthetic-admin'
        data={'LAJUR_QA_DEMO_0_EMAIL':'real@example.com','LAJUR_QA_DEMO_0_PASSWORD':'synthetic-long-password','LAJUR_QA_DEMO_1_EMAIL':'b@fixture.invalid','LAJUR_QA_DEMO_1_PASSWORD':'synthetic-long-password'}
        with patch.object(installer,'_guarded',approved),patch.object(installer,'_setup_django'),patch('seed_demo_identity._seed_verified') as seed:
            with self.assertRaises(ValueError):installer.run('seed',b'fixture',data)
            seed.assert_not_called()
    def test_guard_checks_same_cluster_and_releases_lock(self):
        events=[]
        class Session:
            def __init__(self,kind):self.kind=kind;self.info=SimpleNamespace(host=installer.disposable_target.SOCKET,port=5432);self.autocommit=True
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def close(self):events.append('target_close')
            def transaction(self):return nullcontext()
            def execute(self,query,args=None):
                if 'pg_try_advisory_lock' in query:events.append('lock');return SimpleNamespace(fetchone=lambda:(True,))
                if 'pg_advisory_unlock' in query:events.append('unlock');return SimpleNamespace(fetchone=lambda:(True,))
                if query=='SET TRANSACTION READ ONLY':events.append(self.kind+'_readonly');return SimpleNamespace()
                if 'pg_control_system' in query:
                    return SimpleNamespace(fetchone=lambda:('lajur_pilot_qa','postgres','postgres',True,'180007','',str(installer.disposable_target.PGDATA),'12345'))
                raise AssertionError('unexpected query')
        admin=Session('admin');target=Session('target')
        with patch('manual_pilot_trusted_source.load_server_registry',return_value=REGISTRY),patch('manual_pilot_trusted_source._assert_qa_registry'),patch.object(installer,'_postgres_user'),patch.object(installer.psycopg,'connect',return_value=admin),patch.object(installer,'_open_target',return_value=target),patch.object(installer.disposable_allocate,'_check_install_approval'),patch.object(installer.disposable_binding,'_check_receipt'),patch.object(installer,'_admin_scope',return_value={'system_identifier':'12345'}),patch.object(installer.allocation,'_verify_initialized') as marker:
            with installer._guarded(b'fixture') as (reg,locked):
                self.assertIs(reg,REGISTRY);self.assertIs(locked,admin);events.append('phase')
            marker.assert_called_once_with(target,REGISTRY)
        self.assertEqual(events,['lock','admin_readonly','target_readonly','target_close','phase','unlock'])
    def test_seed_for_two_synthetic_tenants_uses_existing_engine(self):
        @contextmanager
        def approved(receipt):yield REGISTRY,'synthetic-admin'
        data={'LAJUR_QA_DEMO_0_EMAIL':'a@fixture.invalid','LAJUR_QA_DEMO_0_PASSWORD':'synthetic-long-password','LAJUR_QA_DEMO_1_EMAIL':'b@fixture.invalid','LAJUR_QA_DEMO_1_PASSWORD':'synthetic-long-password'}
        with patch.object(installer,'_guarded',approved),patch.object(installer,'_setup_django'),patch('seed_demo_identity._seed_verified') as seed:
            installer.run('seed',b'fixture',data)
            seed.assert_called_once_with(REGISTRY,{'a':('a@fixture.invalid','synthetic-long-password'),'b':('b@fixture.invalid','synthetic-long-password')})
    def test_cli_parses_receipt_and_invokes_only_requested_phase(self):
        import base64,io,sys
        from contextlib import redirect_stdout
        env={'LAJUR_DISPOSABLE_INSTALL_RECEIPT_B64':base64.b64encode(b'fixture').decode()}
        out=io.StringIO()
        with patch.object(sys,'argv',['disposable_installer.py','migrate']),patch.dict(installer.os.environ,env,clear=True),patch.object(installer,'run') as run,redirect_stdout(out):
            installer.main()
        run.assert_called_once_with('migrate',b'fixture',env)
        self.assertEqual(out.getvalue().strip(),'DISPOSABLE_PHASE_PASSED')
    def test_unknown_action_never_uses_guard(self):
        with patch.object(installer,'_guarded') as guard,self.assertRaises(ValueError):installer.run('other',b'fixture',{})
        guard.assert_not_called()
if __name__=='__main__':unittest.main()
