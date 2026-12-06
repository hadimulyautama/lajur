"""Pure official-tool contract tests. All connections/SQL builders are fake."""
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import UUID

PATH=Path(__file__).resolve().parents[1]/'tools/provision_eksekutor_perusahaan.py'
COMPANY=UUID('12345678-1234-4234-8234-123456789abc')
PASSWORD='synthetic-password-not-for-any-real-account-'+'x'*16

class SQL:
    def __init__(self,value):self.value=value
    def format(self,*parts):return SQL(self.value.format(*(p.value for p in parts)))
    def __str__(self):return self.value
class Identifier(SQL):
    def __init__(self,value):super().__init__('"'+value.replace('"','""')+'"')
class Literal(SQL):
    def __init__(self,value):super().__init__("'"+value.replace("'","''")+"'")

def load_tool():
    postgres=ModuleType('psycopg')
    postgres.sql=SimpleNamespace(SQL=SQL,Identifier=Identifier,Literal=Literal)
    spec=importlib.util.spec_from_file_location('provision_system_fixture_contract',PATH)
    mod=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'psycopg':postgres}):
        spec.loader.exec_module(mod)
    return mod

class Cursor:
    def __init__(self,value):self.value=value
    def fetchone(self):return self.value

class Connection:
    """No network, real DB, filesystem credential, or role mutation exists."""
    def __init__(self,*,database='postgres',session='postgres',current='postgres',unix=True,superuser=True,existing=None):
        self.claim=(session,current,database,unix,superuser)
        self.existing=existing;self.calls=[];self.transactions=0;self.rolled_back=False
        self.pgconn=SimpleNamespace(encrypt_password=Mock(return_value=b'SCRAM-SHA-256$SYNTHETIC-NONSECRET-VERIFIER'))
    def execute(self,query,args=()):
        query=str(query);self.calls.append((query,args))
        if query.startswith('SELECT session_user,'):
            s,c,d,u,a=self.claim
            return Cursor((s,c,d,u,a)if 'current_user,'in query else(s,d,u,a))
        if query.startswith('SELECT 1 FROM lajur.perusahaan'):return Cursor((1,))
        if query.startswith('SELECT pengguna_id,role_name,role_oid,aktif'):return Cursor(self.existing)
        if query.startswith('SELECT oid,rolcanlogin'):
            return Cursor((17000,True,False,False,False,False,False,True))
        if query.startswith('SELECT 1 FROM pg_roles')or query.startswith('SELECT 1 FROM lajur.pengguna'):return Cursor(None)
        if query.startswith('SELECT role_oid FROM lajur.eksekutor_perusahaan41'):return Cursor((17000,))
        return Cursor(None)
    @contextmanager
    def transaction(self):
        self.transactions+=1
        try:yield
        except BaseException:
            self.rolled_back=True
            raise

class OfficialFixtureProvision(unittest.TestCase):
    def setUp(self):
        self.tool=load_tool()
        env=patch.dict(os.environ,{},clear=True);env.start();self.addCleanup(env.stop)

    def assert_no_write_started(self,c):
        self.assertEqual(c.transactions,0)
        self.assertFalse(any(q.startswith(('CREATE ','GRANT ','INSERT ','UPDATE ','DELETE ','SET '))for q,p in c.calls))
        c.pgconn.encrypt_password.assert_not_called()

    def test_default_still_uses_exact_postgres_guard_and_connect(self):
        c=Connection();result=self.tool.provision(c,COMPANY,PASSWORD)
        self.assertTrue(result['created']);self.assertFalse(result['enabled'])
        self.assertEqual(c.calls[0][0],"SELECT session_user,current_database(),inet_server_addr()IS NULL,r.rolsuper FROM pg_roles r WHERE rolname=session_user")
        self.assertIn('GRANT CONNECT ON DATABASE "postgres" TO "lajur_sistem_'+COMPANY.hex+'"',[q for q,p in c.calls])
        self.assertEqual(c.transactions,1)

    def test_default_rejects_fixture_database_without_explicit_keyword(self):
        c=Connection(database='sales56_fixture')
        with self.assertRaises(ValueError):
            self.tool.provision(c,COMPANY,PASSWORD)
        self.assert_no_write_started(c)

    def test_explicit_fixture_requires_real_current_and_session_postgres(self):
        c=Connection(database='sales56_fixture')
        result=self.tool.provision(c,COMPANY,PASSWORD,enable=True,fixture_database='sales56_fixture')
        self.assertTrue(result['created']);self.assertTrue(result['enabled'])
        self.assertIn('session_user,current_user,current_database()',c.calls[0][0])
        connects=[q for q,p in c.calls if q.startswith('GRANT CONNECT')]
        self.assertEqual(connects,['GRANT CONNECT ON DATABASE "sales56_fixture" TO "lajur_sistem_'+COMPANY.hex+'"'])
        self.assertNotIn(PASSWORD,str(c.calls))
        self.assertNotIn(PASSWORD,str(result))

    def test_all_other_keyword_database_values_rejected_before_connection(self):
        for value in('postgres','other','sales56_fixture; DROP ROLE x','',False,123):
            with self.subTest(value=value):
                c=Connection(database='sales56_fixture')
                with self.assertRaises(ValueError):
                    self.tool.provision(c,COMPANY,PASSWORD,fixture_database=value)
                self.assertEqual(c.calls,[])
                self.assert_no_write_started(c)

    def test_fixture_denies_wrong_database_nonunix_nonsuperuser_or_either_identity(self):
        for change in(dict(database='postgres'),dict(unix=False),dict(superuser=False),
                      dict(session='another_admin'),dict(current='lajur_pilot_owner')):
            with self.subTest(change=change):
                c=Connection(**dict(database='sales56_fixture',**{k:v for k,v in change.items()if k!='database'})) if 'database'not in change else Connection(**change)
                with self.assertRaises(ValueError):
                    self.tool.provision(c,COMPANY,PASSWORD,fixture_database='sales56_fixture')
                self.assert_no_write_started(c)

    def test_railway_marker_even_empty_denies_fixture_before_connection(self):
        for name,value in(('RAILWAY_ENVIRONMENT_NAME','synthetic'),('RAILWAY_TOKEN','')):
            with self.subTest(name=name),patch.dict(os.environ,{name:value}):
                c=Connection(database='sales56_fixture')
                with self.assertRaisesRegex(ValueError,'environment Railway'):
                    self.tool.provision(c,COMPANY,PASSWORD,fixture_database='sales56_fixture')
                self.assertEqual(c.calls,[])
                self.assert_no_write_started(c)

    def test_default_none_path_not_changed_by_fixture_only_environment_rule(self):
        with patch.dict(os.environ,{'RAILWAY_ENVIRONMENT_NAME':'synthetic'}):
            c=Connection();self.tool.provision(c,COMPANY,PASSWORD,fixture_database=None)
        self.assertEqual(c.transactions,1)

    def test_existing_binding_replay_never_resets_password_or_grants(self):
        actor,role=self.tool.identity(COMPANY)
        for database,kwargs in(('postgres',{}),('sales56_fixture',dict(fixture_database='sales56_fixture'))):
            with self.subTest(database=database):
                c=Connection(database=database,existing=(actor,role,17000,True))
                result=self.tool.provision(c,COMPANY,PASSWORD,enable=True,**kwargs)
                self.assertFalse(result['created'])
                self.assertFalse(any(q.startswith(('CREATE ','GRANT ','INSERT ','UPDATE ','DELETE '))for q,p in c.calls))
                c.pgconn.encrypt_password.assert_not_called()

    def test_existing_inactive_binding_not_silently_enabled(self):
        actor,role=self.tool.identity(COMPANY)
        c=Connection(database='sales56_fixture',existing=(actor,role,17000,False))
        with self.assertRaisesRegex(ValueError,'keadaan berbeda'):
            self.tool.provision(c,COMPANY,PASSWORD,enable=True,fixture_database='sales56_fixture')
        self.assertTrue(c.rolled_back)
        self.assertFalse(any(q.startswith(('CREATE ','GRANT ','INSERT ','UPDATE '))for q,p in c.calls))

    def test_least_privilege_and_original_owner_bootstrap_unchanged(self):
        c=Connection(database='sales56_fixture')
        self.tool.provision(c,COMPANY,PASSWORD,fixture_database='sales56_fixture')
        text='\n'.join(q for q,p in c.calls)
        self.assertIn('LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 4',text)
        self.assertIn('WITH ADMIN FALSE, INHERIT TRUE, SET FALSE',text)
        self.assertEqual(text.count('SET LOCAL ROLE lajur_pilot_owner'),1)
        self.assertNotIn('SET SESSION AUTHORIZATION',text)
        self.assertNotIn('posting_draf',text)
        self.assertNotIn('simpan_draf_dokumen_biaya',text)
        self.assertIn("'!system-no-human-login',false,'sistem'",text)


if __name__=='__main__':
    unittest.main()
