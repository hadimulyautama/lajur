"""Synthetic PostgreSQL build fixture, not hosted or ledger-provider acceptance.

Uses Django migrations, login/session/CSRF, tenant and draft ORM against a
fresh build-owned cluster. Entitlement and ledger fence are fixture doubles;
account choices are read from tenant-scoped PostgreSQL fixture rows.
"""
import os
import pwd
import stat
import sys
from pathlib import Path
from unittest.mock import patch

SOCKET = '/tmp/lajur-pg-fixture/socket'
DATA = '/tmp/lajur-pg-fixture/data'
DB = 'lajur_draft_fixture'
MIGRATOR = 'lajur_fixture_migrator'
RUNTIME = 'lajur_fixture_runtime'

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
                              'HOST':SOCKET,'PORT':'55432','OPTIONS':{'connect_timeout':5}}},
        LAJUR_HOSTED_ACCESS_ENFORCED=True,USE_TZ=True, DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',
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
    from django_runtime.models import AuditEvent, Company, CompanyRole, Membership, User, ManualJournalDraft

    with psycopg.connect(host=SOCKET, port=55432, dbname=DB, user=MIGRATOR, autocommit=True,
                         connect_timeout=5) as probe:
        row = probe.execute("SELECT current_database(), current_user, inet_server_addr() IS NULL, current_setting('data_directory'), current_setting('listen_addresses'), current_setting('server_version_num')").fetchone()
        if row != (DB, MIGRATOR, True, DATA, '', '180007'):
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
                              path('manual-drafts', manual_draft_views.collection),
                              path('manual-drafts/<uuid:draft_id>', manual_draft_views.detail),
                              path('companies', lambda request: HttpResponse('fixture'))]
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
        cursor.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON django_runtime_manualjournaldraft TO lajur_fixture_runtime')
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
    # Deliberate fixture doubles: admission provider and ledger fence; choices
    # themselves and all draft/session/audit mutations are real PostgreSQL.
    from django_runtime.hosted_access_candidate_nov16 import StandaloneEntitlementSnapshot
    def fixture_entitlement(company_id,user_id):
        return StandaloneEntitlementSnapshot(company_id=company_id,application='lajur',enabled=True,user_id=user_id)
    def fixture_accounts(request):
        member=getattr(request,'company_membership',None)
        if member is None:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        from hosted_request_binding import require_binding
        binding=require_binding(member.company_id)
        if binding.user_id != str(request.user.pk):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        with connection.cursor() as cursor:
            cursor.execute('SELECT account_id,code,label FROM fixture_account WHERE company_id=%s ORDER BY code',(member.company_id,))
            return [(key,code+' — '+label) for key,code,label in cursor.fetchall()]
    def login(email,password):
        client=Client(enforce_csrf_checks=True)
        assert client.get('/login').status_code==200
        csrf=client.cookies['csrftoken'].value
        assert client.post('/login',{'email':email,'password':password,'csrfmiddlewaretoken':csrf}).status_code==302
        return client
    def csrf(client):
        return client.cookies['csrftoken'].value
    with patch('django_runtime.hosted_gate_candidate_nov16.entitlement_for_company',side_effect=fixture_entitlement), patch.object(manual_draft_views,'_account_options',side_effect=fixture_accounts):
        a=login(owner_a.email,'fixture-password-A')
        page=a.get('/manual-drafts'); assert page.status_code==200 and 'Kas Demo' in page.content.decode()
        payload={'csrfmiddlewaretoken':csrf(a),'date':'2026-11-22','description':'Synthetic A',
                 'account_id':['acash','aexpense'],'debit':['125000',''],'credit':['','125000'],
                 'line_description':['','']}
        assert a.post('/manual-drafts',{**payload,'csrfmiddlewaretoken':'wrong'}).status_code==403
        created=a.post('/manual-drafts',payload);assert created.status_code==302
        url=created['Location']
        assert a.post(url,{**payload,'operation':'save','revision':'1','debit':['135000',''],'credit':['','135000']}).status_code==302
        assert a.post(url,{**payload,'operation':'save','revision':'1'}).status_code==422
        again=login(owner_a.email,'fixture-password-A')
        response=again.get(url);assert response.status_code==200 and response.content.decode().count('135000')>=2
        draft=ManualJournalDraft.objects.get(company=company_a)
        assert draft.revision==2 and draft.lines[0]['debit']=='135000' and draft.lines[1]['credit']=='135000'
        b=login(owner_b.email,'fixture-password-B')
        b_page=b.get('/manual-drafts');assert b_page.status_code==200
        assert 'Synthetic B' in b_page.content.decode() and 'Synthetic A' not in b_page.content.decode()
        assert b.get(url).status_code==403
        assert b.post(url,{'csrfmiddlewaretoken':csrf(b),'operation':'archive','revision':'2'}).status_code==403
        v=Client(enforce_csrf_checks=True)
        assert v.get('/login').status_code==200
        assert v.post('/login',{'email':viewer.email,'password':'fixture-password-V','csrfmiddlewaretoken':csrf(v)}).status_code==401
        assert v.post('/manual-drafts',{**payload,'csrfmiddlewaretoken':csrf(v)}).status_code==403
        assert again.post(url,{'csrfmiddlewaretoken':csrf(again),'operation':'archive','revision':'2'}).status_code==302
        draft.refresh_from_db();assert draft.archived_at is not None and draft.revision==3
        assert again.post(url,{'csrfmiddlewaretoken':csrf(again),'operation':'delete','revision':'3'}).status_code==302
        assert not ManualJournalDraft.objects.filter(pk=draft.pk).exists()
        actions=list(AuditEvent.objects.filter(company=company_a).order_by('id').values_list('action',flat=True))
        assert actions==['manual_draft.created','manual_draft.updated','manual_draft.archived','manual_draft.deleted']
    with connection.cursor() as cursor:
        cursor.execute('SELECT company_id,account_id,amount FROM fixture_ledger ORDER BY company_id,account_id')
        assert cursor.fetchall()==ledger_before
    # Company row locking is permitted, direct fixture Company DML is not.
    with psycopg.connect(host=SOCKET, port=55432, dbname=DB, user=RUNTIME, autocommit=True) as restricted:
        try:
            restricted.execute('UPDATE django_runtime_company SET id=id WHERE id=%s', (company_a.pk,))
        except psycopg.errors.InsufficientPrivilege:
            pass
        else:
            raise AssertionError('fixture Company direct DML was not denied')
    print('PASS: PostgreSQL migrations 0012/0013 and synthetic Django login/draft flow; fixture admission and ledger-fence doubles')
    connection.close()

if __name__ == '__main__':
    main()
