"""Synthetic PostgreSQL build fixture, not hosted or ledger-provider acceptance.

Uses Django migrations, login/session/CSRF, tenant and draft ORM against a
fresh build-owned cluster. Entitlement and ledger fence are fixture doubles;
account choices are read from tenant-scoped PostgreSQL fixture rows.
"""
import os
import pwd
import stat
import sys
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

SOCKET = '/tmp/lajur-pg-fixture/socket'
DATA = '/tmp/lajur-pg-fixture/data'
DB = 'lajur_draft_fixture'
MIGRATOR = 'lajur_fixture_migrator'
RUNTIME = 'lajur_fixture_runtime'


def check_tenant_lists(a_html, b_html):
    assert 'Synthetic A' in a_html and 'Draf unik perusahaan B' not in a_html
    assert 'Draf unik perusahaan B' in b_html and 'Synthetic A' not in b_html


def confirmation_value(html):
    class Inputs(HTMLParser):
        def __init__(self):
            super().__init__(); self.values=[]
        def handle_starttag(self, tag, attrs):
            attributes=dict(attrs)
            if tag=='input' and attributes.get('name')=='confirmation':
                self.values.append(attributes.get('value'))
    parser=Inputs(); parser.feed(html)
    if len(parser.values)!=1 or not parser.values[0]:
        raise AssertionError('confirmation missing or ambiguous')
    return parser.values[0]


def check_environment(env):
    required = {'PGHOST': SOCKET, 'PGPORT': '55432', 'PGDATABASE': DB,
                'LAJUR_QA_MIGRATOR': MIGRATOR, 'LAJUR_QA_RUNTIME': RUNTIME}
    if any(env.get(key) != value for key, value in required.items()):
        raise RuntimeError('fixture target refused')
    if any(key in env for key in ('PGSERVICE', 'PGSERVICEFILE', 'PGHOSTADDR', 'PGUSER', 'PGPASSWORD', 'PGPASSFILE', 'PGOPTIONS', 'DATABASE_URL')):
        raise RuntimeError('fixture environment refused')
    if str(Path(SOCKET).resolve()) != SOCKET or str(Path(DATA).resolve()) != DATA:
        raise RuntimeError('fixture paths refused')
    marker = Path('/tmp/lajur-pg-fixture/fixture-marker')
    info = marker.lstat()
    if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != pwd.getpwnam('postgres').pw_uid
            or marker.read_bytes() != b'lajur-draft-build-fixture-v1\n'):
        raise RuntimeError('fixture marker refused')


def main():
    check_environment(os.environ)
    import psycopg
    from django.conf import settings
    sys.path.insert(0, '/app')
    settings.configure(
        SECRET_KEY='synthetic-build-fixture-only', DEBUG=False, ALLOWED_HOSTS=['testserver'],
        ROOT_URLCONF='__main__', INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes',
        'django.contrib.sessions','django_runtime'],
        MIDDLEWARE=['django.contrib.sessions.middleware.SessionMiddleware',
                    'django.contrib.auth.middleware.AuthenticationMiddleware',
                    'django_runtime.middleware.CompanyBoundaryMiddleware',
                    'hosted_request_binding.HostedRequestBindingMiddleware',
                    'django.middleware.csrf.CsrfViewMiddleware'],
        AUTH_USER_MODEL='django_runtime.User', AUTHENTICATION_BACKENDS=['django_runtime.auth.EmailBackend'],
        DATABASES={'default': {'ENGINE':'django.db.backends.postgresql','NAME':DB,'USER':MIGRATOR,
                              'HOST':SOCKET,'PORT':'55432','OPTIONS':{'connect_timeout':5,'options':'-c search_path=lajur_identity,public'}}},
        LAJUR_HOSTED_ACCESS_ENFORCED=True,LAJUR_BOUND_DRAFT_FIXTURE=True,USE_TZ=True, DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',
        TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,
                    'OPTIONS':{'context_processors':['django.template.context_processors.request',
                                                      'django.contrib.auth.context_processors.auth']}}])
    import django
    django.setup()
    from django.core.management import call_command
    from django.db.migrations.executor import MigrationExecutor
    from django.db import connection, connections
    from django.http import HttpResponse
    from django.test import Client
    from django.urls import path
    from django_runtime import views, manual_draft_views
    import fixture_draft_views, bound_draft_store
    from django_runtime.models import AuditEvent, Company, CompanyRole, Membership, User, ManualJournalDraft

    with psycopg.connect(host=SOCKET, port=55432, dbname=DB, user=MIGRATOR, autocommit=True,
                         connect_timeout=5) as probe:
        row = probe.execute("SELECT current_database(), current_user, inet_server_addr() IS NULL, current_setting('listen_addresses'), current_setting('server_version_num')").fetchone()
        if row != (DB, MIGRATOR, True, '', '180007'):
            raise RuntimeError('fixture server identity refused')
        owner = probe.execute("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()").fetchone()
        if owner != (MIGRATOR,):
            raise RuntimeError('fixture database owner refused')
        if probe.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S')").fetchone()[0] != 0:
            raise RuntimeError('fixture database not empty')
        other_access = probe.execute("SELECT count(*) FROM pg_database WHERE datallowconn AND datname <> %s AND has_database_privilege(%s, oid, 'CONNECT')", (DB, RUNTIME)).fetchone()[0]
        if other_access:
            raise RuntimeError('fixture runtime crosses databases')

    globals()['urlpatterns'] = [path('login', views.login_view), path('logout', views.logout_view),
                              path('manual-drafts', fixture_draft_views.collection),
                              path('manual-drafts/<uuid:draft_id>', fixture_draft_views.detail),
                              path('companies', lambda request: HttpResponse('fixture'))]
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as setup:
        setup.execute('CREATE SCHEMA lajur_identity')
        setup.execute('CREATE SCHEMA lajur_private')
    # Explicit stages prove both migrations execute, not syncdb or SQLite.
    for migration in ('0011_hostedadminadmission_consolecompanybinding_and_more',
                      '0012_manual_journal_draft','0013_manualjournaldraft_archived_at'):
        MigrationExecutor(connection).migrate([('django_runtime',migration)])
    call_command('migrate',verbosity=0,interactive=False)
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM django_migrations WHERE app='django_runtime' AND name IN ('0012_manual_journal_draft','0013_manualjournaldraft_archived_at')")
        assert cursor.fetchone()[0] == 2
        cursor.execute('CREATE TABLE fixture_account (company_id uuid NOT NULL, account_id text NOT NULL, code text NOT NULL, label text NOT NULL, PRIMARY KEY(company_id,account_id))')
        cursor.execute('CREATE TABLE fixture_ledger (company_id uuid NOT NULL, account_id text NOT NULL, amount bigint NOT NULL, PRIMARY KEY(company_id,account_id))')
        # Narrow fixture privileges. SELECT FOR UPDATE needs an UPDATE column;
        # a fixture-only trigger blocks all direct Company mutations.
        for table in ('django_runtime_user','django_runtime_company','django_runtime_companyrole','django_runtime_membership','django_runtime_hostedadminadmission','fixture_account','fixture_ledger'):
            cursor.execute('GRANT SELECT ON TABLE ' + table + ' TO lajur_fixture_runtime')
        cursor.execute('GRANT UPDATE (last_login) ON django_runtime_user TO lajur_fixture_runtime')
        cursor.execute('GRANT UPDATE (id) ON django_runtime_company TO lajur_fixture_runtime')
        cursor.execute('GRANT SELECT,INSERT,DELETE ON django_runtime_loginattempt TO lajur_fixture_runtime')
        cursor.execute('GRANT SELECT,INSERT ON django_runtime_auditevent TO lajur_fixture_runtime')
        cursor.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON django_session TO lajur_fixture_runtime')
        cursor.execute('GRANT USAGE ON SEQUENCE django_runtime_loginattempt_id_seq, django_runtime_auditevent_id_seq TO lajur_fixture_runtime')

    owner_a=User.objects.create_user(email='owner-a@fixture.invalid',password='fixture-password-A',name='A')
    owner_b=User.objects.create_user(email='owner-b@fixture.invalid',password='fixture-password-B',name='B')
    viewer=User.objects.create_user(email='viewer@fixture.invalid',password='fixture-password-V',name='Viewer')
    company_a=Company.objects.create(name='Synthetic A',storage_key='synthetic-a')
    company_b=Company.objects.create(name='Synthetic B',storage_key='synthetic-b')
    owner_role_a=CompanyRole.objects.create(company=company_a,name='owner',base_role='owner',permissions={'write':['accounting']})
    owner_role_b=CompanyRole.objects.create(company=company_b,name='owner',base_role='owner',permissions={'write':['accounting']})
    viewer_role=CompanyRole.objects.create(company=company_a,name='viewer',base_role='viewer',permissions={'write':['accounting']})
    Membership.objects.create(user=owner_a,company=company_a,role=owner_role_a)
    Membership.objects.create(user=owner_b,company=company_b,role=owner_role_b)
    Membership.objects.create(user=viewer,company=company_a,role=viewer_role)
    ManualJournalDraft.objects.create(company=company_b,created_by=owner_b,description='Synthetic B')
    with connection.cursor() as cursor:
        cursor.execute("CREATE FUNCTION fixture_block_company_write() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fixture Company DML denied' USING ERRCODE='42501'; END $$")
        cursor.execute('CREATE TRIGGER fixture_no_company_dml BEFORE INSERT OR UPDATE OR DELETE ON django_runtime_company FOR EACH STATEMENT EXECUTE FUNCTION fixture_block_company_write()')
        for company, prefix in ((company_a,'a'),(company_b,'b')):
            cursor.execute('INSERT INTO fixture_account VALUES (%s,%s,%s,%s),(%s,%s,%s,%s)',
                           (company.pk,prefix+'cash','100','Kas Demo',company.pk,prefix+'expense','500','Beban Demo'))
            cursor.execute('INSERT INTO fixture_ledger VALUES (%s,%s,%s),(%s,%s,%s)',
                           (company.pk,prefix+'cash',1000,company.pk,prefix+'expense',-1000))
    # Fixture-only registry and scope derived solely from actual session_user.
    # These functions do not prove the real product permission/revocation fence.
    with connection.cursor() as cursor:
        cursor.execute("CREATE TABLE lajur_private.fixture_binding (principal name PRIMARY KEY, company uuid NOT NULL, actor uuid NOT NULL)")
        cursor.execute("INSERT INTO lajur_private.fixture_binding VALUES ('lajur_fixture_a',%s,%s),('lajur_fixture_b',%s,%s)", (company_a.pk,owner_a.pk,company_b.pk,owner_b.pk))
        cursor.execute("REVOKE ALL ON lajur_private.fixture_binding FROM PUBLIC")
        cursor.execute("CREATE FUNCTION lajur_private.current_company() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT company FROM lajur_private.fixture_binding WHERE principal=session_user $$")
        cursor.execute("CREATE FUNCTION lajur_private.current_actor() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT actor FROM lajur_private.fixture_binding WHERE principal=session_user $$")
        cursor.execute("REVOKE ALL ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() FROM PUBLIC")
        cursor.execute("GRANT USAGE ON SCHEMA lajur_identity,lajur_private TO lajur_fixture_runtime,lajur_fixture_a,lajur_fixture_b")
        cursor.execute("GRANT EXECUTE ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute(Path('/app/qa/draft_tenant_rls_candidate.sql').read_text())
        cursor.execute("GRANT SELECT,INSERT ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute("GRANT UPDATE (date_text,description,lines,revision,updated_at,archived_at) ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute("CREATE FUNCTION lajur_private.fixture_deny_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='manual_draft.updated' AND NEW.payload->>'revision'='3' THEN RAISE EXCEPTION 'fixture audit failure' USING ERRCODE='42501'; END IF; RETURN NEW; END $$")
        cursor.execute("CREATE TRIGGER fixture_audit_failure BEFORE INSERT ON lajur_identity.django_runtime_auditevent FOR EACH ROW EXECUTE FUNCTION lajur_private.fixture_deny_audit()")
    # Apply the candidate only to this build-owned fresh cluster as fixture admin.
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_admin',autocommit=False) as installer:
        installer.execute(Path('/app/qa/0014_draft_audit_candidate.sql').read_text())
    connection.close()
    settings.DATABASES['default']['USER'] = RUNTIME
    connections['default'].settings_dict['USER'] = RUNTIME
    connection.ensure_connection()
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), session_user, current_user, r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolbypassrls FROM pg_roles r WHERE r.rolname=current_user")
        assert tuple(cursor.fetchone()) == (DB,RUNTIME,RUNTIME,False,False,False,False)
        cursor.execute("SELECT has_table_privilege(current_user,'fixture_ledger','INSERT,UPDATE,DELETE,TRUNCATE')")
        assert cursor.fetchone()[0] is False
        cursor.execute('SELECT company_id,account_id,amount FROM fixture_ledger ORDER BY company_id,account_id')
        ledger_before = cursor.fetchall()
    # Role openers and entitlement are fixture-only; no product fence is claimed.
    from types import SimpleNamespace
    from hosted_request_binding import require_binding
    roles=(SimpleNamespace(actor=str(owner_a.pk),company=str(company_a.pk),role='lajur_fixture_a',secret=lambda:'fixture'),
           SimpleNamespace(actor=str(owner_b.pk),company=str(company_b.pk),role='lajur_fixture_b',secret=lambda:'fixture'))
    registry=SimpleNamespace(target=None,bindings=roles)
    def fixture_role(target,role,secret):
        return SimpleNamespace(open_connection=lambda:psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=role,autocommit=True,connect_timeout=5))
    def fixture_fence(conn,binding,role):
        row=conn.execute('SELECT session_user,current_user,lajur_private.current_company()::text,lajur_private.current_actor()::text').fetchone()
        assert tuple(row)==(role,role,binding.company_id,binding.user_id)
    from django_runtime.hosted_access_candidate_nov16 import StandaloneEntitlementSnapshot
    def entitlement(company_id,user_id):
        return StandaloneEntitlementSnapshot(company_id=company_id,application='lajur',enabled=True,user_id=user_id)
    def accounts(request):
        member=request.company_membership;require_binding(member.company_id)
        with connection.cursor() as cursor:
            cursor.execute('SELECT account_id,code,label FROM fixture_account WHERE company_id=%s ORDER BY code',(member.company_id,))
            return [(key,code+' — '+label) for key,code,label in cursor.fetchall()]
    def login(email,password):
        client=Client(enforce_csrf_checks=True);assert client.get('/login').status_code==200
        token=client.cookies['csrftoken'].value
        assert client.post('/login',{'email':email,'password':password,'csrfmiddlewaretoken':token}).status_code==302
        return client
    with patch.object(fixture_draft_views,'_registry',registry), patch.object(bound_draft_store,'_validate'), \
         patch.object(bound_draft_store,'server_role',side_effect=fixture_role), patch.object(bound_draft_store,'acquire_manual',side_effect=fixture_fence), \
         patch('django_runtime.hosted_gate_candidate_nov16.entitlement_for_company',side_effect=entitlement), \
         patch.object(manual_draft_views,'_account_options',side_effect=accounts):
        a=login(owner_a.email,'fixture-password-A'); assert a.get('/manual-drafts').status_code==200
        csrf=a.cookies['csrftoken'].value
        payload={'csrfmiddlewaretoken':csrf,'date':'2026-11-22','description':'Synthetic A','account_id':['acash','aexpense'],
                 'debit':['125000',''],'credit':['','125000'],'line_description':['','']}
        created=a.post('/manual-drafts',payload);assert created.status_code==302
        url=created['Location']
        assert a.post(url,{**payload,'operation':'save','revision':'1','debit':['135000',''],'credit':['','135000']}).status_code==302
        assert a.post(url,{**payload,'operation':'save','revision':'1'}).status_code==422
        a2=login(owner_a.email,'fixture-password-A'); response=a2.get(url)
        assert response.status_code==200 and response.content.decode().count('135000')>=2
        draft_id=url.rsplit('/',1)[1]
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM django_runtime_auditevent WHERE payload->>'draft_id'=%s",(draft_id,))
            audit_before_failure=cursor.fetchone()[0]
        # Intentional DB trigger rejects revision 3 audit; mutation must roll back.
        try: a2.post(url,{**payload,'csrfmiddlewaretoken':a2.cookies['csrftoken'].value,'operation':'save','revision':'2'})
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('audit failure was not raised')
        response=a2.get(url);assert response.status_code==200 and response.content.decode().count('135000')>=2
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM django_runtime_auditevent WHERE payload->>'draft_id'=%s",(draft_id,))
            assert cursor.fetchone()[0]==audit_before_failure
        b=login(owner_b.email,'fixture-password-B'); assert b.get('/manual-drafts').status_code==200
        b_payload={'csrfmiddlewaretoken':b.cookies['csrftoken'].value,'date':'2026-11-22',
                   'description':'Draf unik perusahaan B', 'account_id':['bcash','bexpense'],
                   'debit':['177000',''],'credit':['','177000'],'line_description':['','']}
        b_created=b.post('/manual-drafts',b_payload);assert b_created.status_code==302
        b_url=b_created['Location'];assert b_url!=url
        b_list=b.get('/manual-drafts');assert b_list.status_code==200
        b_html=b_list.content.decode()
        b_detail=b.get(b_url);assert b_detail.status_code==200 and b_detail.content.decode().count('177000')>=2
        a_list=a2.get('/manual-drafts');assert a_list.status_code==200
        a_html=a_list.content.decode();check_tenant_lists(a_html,b_html)
        assert a2.get(b_url).status_code==403
        assert a2.post(b_url,{'csrfmiddlewaretoken':a2.cookies['csrftoken'].value,'operation':'archive','revision':'1'}).status_code==403
        assert b.get(url).status_code==403
        assert b.post(url,{'csrfmiddlewaretoken':b.cookies['csrftoken'].value,'operation':'archive','revision':'2'}).status_code==403
        assert a2.post(url,{'csrfmiddlewaretoken':a2.cookies['csrftoken'].value,'operation':'archive','revision':'2'}).status_code==422
        confirm=a2.post(url,{'csrfmiddlewaretoken':a2.cookies['csrftoken'].value,'operation':'prepare_archive','revision':'2'})
        assert confirm.status_code==200
        confirm_html=confirm.content.decode()
        assert draft_id in confirm_html and 'Batal' in confirm_html and 'dapat dipulihkan' in confirm_html
        confirmation=confirmation_value(confirm_html)
        # Visiting the cancel link is a read only operation.
        cancelled=a2.get(url);assert cancelled.status_code==200 and cancelled.content.decode().count('135000')>=2
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM django_runtime_auditevent WHERE payload->>'draft_id'=%s",(draft_id,))
            assert cursor.fetchone()[0]==audit_before_failure
        assert a2.post(url,{'csrfmiddlewaretoken':a2.cookies['csrftoken'].value,'operation':'archive',
                            'revision':'2','confirmation':confirmation}).status_code==302
        assert 'sudah diarsipkan' in a2.get(url).content.decode()
        a3=login(owner_a.email,'fixture-password-A');archived=a3.get(url)
        assert archived.status_code==200 and 'sudah diarsipkan' in archived.content.decode()
        assert a3.post(url,{'csrfmiddlewaretoken':a3.cookies['csrftoken'].value,
                            'operation':'restore','revision':'3'}).status_code==302
        restored=a3.get(url);assert restored.status_code==200 and restored.content.decode().count('135000')>=2
        assert 'Hapus draf' in restored.content.decode()
        with connection.cursor() as cursor:
            cursor.execute("SELECT action FROM django_runtime_auditevent WHERE payload->>'draft_id'=%s ORDER BY id",(draft_id,))
            assert [row[0] for row in cursor.fetchall()]==['manual_draft.created','manual_draft.updated',
                                                            'manual_draft.archived','manual_draft.restored']
        viewer_client=Client(enforce_csrf_checks=True);assert viewer_client.get('/login').status_code==200
        assert viewer_client.post('/login',{'email':viewer.email,'password':'fixture-password-V','csrfmiddlewaretoken':viewer_client.cookies['csrftoken'].value}).status_code==401
        assert viewer_client.post('/manual-drafts',{**payload,'csrfmiddlewaretoken':viewer_client.cookies['csrftoken'].value}).status_code==403
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=RUNTIME,autocommit=True) as shared:
        try: shared.execute('SELECT * FROM lajur_identity.django_runtime_manualjournaldraft').fetchall()
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('shared identity can access drafts')
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_a',autocommit=True) as aconn:
        assert aconn.execute("SELECT NOT (has_table_privilege(current_user,'lajur_identity.django_runtime_auditevent','SELECT') OR has_table_privilege(current_user,'lajur_identity.django_runtime_auditevent','UPDATE') OR has_table_privilege(current_user,'lajur_identity.django_runtime_auditevent','DELETE') OR has_table_privilege(current_user,'lajur_identity.django_runtime_auditevent','TRUNCATE'))").fetchone()[0]
        assert aconn.execute("SELECT r.rolcanlogin AND NOT r.rolinherit AND NOT r.rolsuper AND NOT r.rolbypassrls FROM pg_catalog.pg_roles r WHERE r.rolname=current_user").fetchone()[0]
        try:
            aconn.execute("INSERT INTO lajur_identity.django_runtime_auditevent (actor_id,company_id,action,payload,created_at) VALUES (%s,%s,%s,'{}'::jsonb,now())",(owner_a.pk,company_a.pk,'forged'))
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('native role forged audit')
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=True) as bconn:
        assert bconn.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE company_id=%s',(company_a.pk,)).fetchone()[0]==0
        assert bconn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET description=%s WHERE company_id=%s RETURNING id',('x',company_a.pk)).fetchall()==[]
    with connection.cursor() as cursor:
        cursor.execute('SELECT company_id,account_id,amount FROM fixture_ledger ORDER BY company_id,account_id')
        assert cursor.fetchall()==ledger_before
    # Rollback script makes subsequent draft writes fail closed without deleting audit.
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_admin',autocommit=False) as installer:
        installer.execute(Path('/app/qa/rollback_fail_closed.sql').read_text())
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_a',autocommit=True) as aconn:
        try: aconn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET revision=revision+1 WHERE company_id=%s',(company_a.pk,))
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('rollback allowed unaudited draft writes')
    print('PASS: fixture RLS, atomic draft audit, fail-closed rollback; entitlement and authority fence are doubles')
    connection.close()

if __name__ == '__main__':
    main()
