"""Synthetic PostgreSQL build fixture, not hosted or ledger-provider acceptance.

Uses Django migrations, login/session/CSRF, tenant and draft ORM against a
fresh build-owned cluster. Entitlement and ledger fence are fixture doubles;
account choices are read from tenant-scoped PostgreSQL fixture rows.
"""
import os
import pwd
import stat
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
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
    import draft_views as fixture_draft_views, bound_draft_store
    from qa.install_draft_fixture import install_schema, install_marker
    from django.db import transaction
    from django_runtime.models import AuditEvent, Company, CompanyRole, Membership, User, ManualJournalDraft, HostedAdminAdmission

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
    # Prove a failed marker installation rolls back, then prove repeat is a no-op.
    try:
        with transaction.atomic():
            install_marker(connection)
            raise RuntimeError('fixture rollback')
    except RuntimeError as exc:
        if str(exc)!='fixture rollback':raise
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_catalog.to_regclass('lajur_private.fixture_target_marker')")
        assert cursor.fetchone()[0] is None
    install_marker(connection);install_marker(connection)
    # Real Django migration executor, including 0012 and 0013; repeated once.
    # Exact product migration component; only the signed target/recovery
    # source is replaced with a synthetic registry in this disposable fixture.
    import install_draft_migrations as draft_installer
    import manual_pilot_trusted_source as trusted
    import pilot_registry_installation as proofs
    fixture_registry=SimpleNamespace(target=SimpleNamespace(database=DB),
        target_id='11111111-1111-4111-8111-111111111111',generation=1)
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_admin',autocommit=True) as admin:
        admin.execute('CREATE TABLE lajur_private.deployment_identity(singleton boolean PRIMARY KEY CHECK(singleton), target_id uuid NOT NULL, generation integer NOT NULL)')
        admin.execute("INSERT INTO lajur_private.deployment_identity VALUES(true,'11111111-1111-4111-8111-111111111111',1)")
        admin.execute('GRANT USAGE,CREATE ON SCHEMA lajur_private TO lajur_fixture_marker_owner')
        admin.execute('ALTER TABLE lajur_private.deployment_identity OWNER TO lajur_fixture_marker_owner')
        admin.execute('REVOKE CREATE ON SCHEMA lajur_private FROM lajur_fixture_marker_owner')
        admin.execute('REVOKE ALL ON lajur_private.deployment_identity FROM PUBLIC')
        admin.execute('GRANT SELECT ON lajur_private.deployment_identity TO lajur_fixture_migrator')
    with patch.object(draft_installer,'MIGRATOR',MIGRATOR),patch.object(draft_installer,'DATABASE',DB), \
         patch.object(draft_installer,'SOCKET',SOCKET),patch.object(draft_installer,'PORT',55432),patch.object(trusted,'load_server_registry',return_value=fixture_registry), \
         patch.object(trusted,'_assert_qa_registry',create=True),patch.object(proofs,'verify_recovery_proofs',return_value=True):
        draft_installer.install();draft_installer.install()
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

    # IDs exist only within this disposable build; real seed creates the users,
    # companies, membership and admission after its target guards pass.
    from uuid import UUID
    owner_a=SimpleNamespace(pk=UUID('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'))
    owner_b=SimpleNamespace(pk=UUID('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'))
    company_a=SimpleNamespace(pk=UUID('cccccccc-cccc-4ccc-8ccc-cccccccccccc'))
    company_b=SimpleNamespace(pk=UUID('dddddddd-dddd-4ddd-8ddd-dddddddddddd'))
    with connection.cursor() as cursor:
        for company, prefix in ((company_a,'a'),(company_b,'b')):
            cursor.execute('INSERT INTO fixture_account VALUES (%s,%s,%s,%s),(%s,%s,%s,%s)',
                           (company.pk,prefix+'cash','100','Kas Demo',company.pk,prefix+'expense','500','Beban Demo'))
            cursor.execute('INSERT INTO fixture_ledger VALUES (%s,%s,%s),(%s,%s,%s)',
                           (company.pk,prefix+'cash',1000,company.pk,prefix+'expense',-1000))
    # Fixture-only registry and scope derived solely from actual session_user.
    # These functions do not prove the real product permission/revocation fence.
    with connection.cursor() as cursor:
        cursor.execute("CREATE TABLE lajur_private.principal_registry (principal name PRIMARY KEY, principal_oid oid NOT NULL UNIQUE, actor_id uuid NOT NULL, company_id uuid NOT NULL)")
        cursor.execute("INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname='lajur_fixture_a'",(owner_a.pk,company_a.pk))
        cursor.execute("INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname='lajur_fixture_b'",(owner_b.pk,company_b.pk))
        cursor.execute("REVOKE ALL ON lajur_private.principal_registry FROM PUBLIC")
        cursor.execute("CREATE FUNCTION lajur_private.current_company() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.company_id FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$")
        cursor.execute("CREATE FUNCTION lajur_private.current_actor() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.actor_id FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$")
        cursor.execute("REVOKE ALL ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() FROM PUBLIC")
        cursor.execute("GRANT USAGE ON SCHEMA lajur_identity,lajur_private TO lajur_fixture_runtime,lajur_fixture_a,lajur_fixture_b")
        cursor.execute("GRANT EXECUTE ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() TO lajur_fixture_a,lajur_fixture_b")
        # Synthetic ledger catalog for the real runtime account selector; database
        # role supplies tenant identity, never a caller-controlled field.
        cursor.execute("CREATE SCHEMA lajur_ledger")
        cursor.execute("CREATE TABLE lajur_ledger.accounts (company_id uuid NOT NULL, id text NOT NULL, code text NOT NULL, name text NOT NULL, active integer NOT NULL DEFAULT 1, PRIMARY KEY(company_id,id))")
        cursor.execute("INSERT INTO lajur_ledger.accounts(company_id,id,code,name) SELECT company_id,account_id,code,label FROM lajur_identity.fixture_account")
        cursor.execute("ALTER TABLE lajur_ledger.accounts ENABLE ROW LEVEL SECURITY")
        cursor.execute("ALTER TABLE lajur_ledger.accounts FORCE ROW LEVEL SECURITY")
        cursor.execute("CREATE POLICY company_scope ON lajur_ledger.accounts FOR SELECT USING (company_id=lajur_private.current_company())")
        cursor.execute("GRANT USAGE ON SCHEMA lajur_ledger TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute("GRANT SELECT ON lajur_ledger.accounts TO lajur_fixture_a,lajur_fixture_b")

        cursor.execute(Path('/app/qa/draft_tenant_rls_candidate.sql').read_text())
        cursor.execute("GRANT SELECT,INSERT ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute("GRANT UPDATE (date_text,description,lines,revision,updated_at,archived_at) ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b")
        cursor.execute("CREATE FUNCTION lajur_private.fixture_deny_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='manual_draft.updated' AND NEW.payload->>'revision'='3' THEN RAISE EXCEPTION 'fixture audit failure' USING ERRCODE='42501'; END IF; RETURN NEW; END $$")
        cursor.execute("CREATE TRIGGER fixture_audit_failure BEFORE INSERT ON lajur_identity.django_runtime_auditevent FOR EACH ROW EXECUTE FUNCTION lajur_private.fixture_deny_audit()")
    # Apply the candidate only to this build-owned fresh cluster as fixture admin.
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_admin',autocommit=False) as installer:
        installer.execute(Path('/app/qa/0014_draft_audit_candidate.sql').read_text())
        installer.execute(Path('/app/qa/0015_draft_fence_candidate.sql').read_text())
        installer.execute('GRANT EXECUTE ON FUNCTION lajur_identity.lock_draft_authority() TO lajur_fixture_a,lajur_fixture_b')
    # Real seed logic executes twice; signed target/recovery are explicitly
    # fixture doubles, while role, socket, marker, migrations and trigger are real.
    import seed_demo_identity as demo_seed
    fixture_registry.bindings=(
        SimpleNamespace(actor=str(owner_a.pk),company=str(company_a.pk),role='lajur_fixture_a'),
        SimpleNamespace(actor=str(owner_b.pk),company=str(company_b.pk),role='lajur_fixture_b'))
    credentials={str(owner_a.pk):('owner-a@fixture.invalid','fixture-password-A'),
                 str(owner_b.pk):('owner-b@fixture.invalid','fixture-password-B')}
    with patch.object(demo_seed,'_MIGRATOR',MIGRATOR),patch.object(trusted,'load_server_registry',return_value=fixture_registry), \
         patch.object(trusted,'_assert_qa_registry',create=True),patch.object(proofs,'verify_recovery_proofs',return_value=True):
        demo_seed.seed_demo_identity(credentials)
        hashes=list(User.objects.order_by('id').values_list('password',flat=True))
        demo_seed.seed_demo_identity(credentials)
        assert hashes==list(User.objects.order_by('id').values_list('password',flat=True))
        assert (User.objects.count(),Company.objects.count(),Membership.objects.count(),HostedAdminAdmission.objects.count())==(2,2,2,2)
    owner_a=User.objects.get(pk=owner_a.pk);owner_b=User.objects.get(pk=owner_b.pk)
    company_a=Company.objects.get(pk=company_a.pk);company_b=Company.objects.get(pk=company_b.pk)
    member_a=Membership.objects.get(company=company_a,user=owner_a)
    member_b=Membership.objects.get(company=company_b,user=owner_b)
    viewer=User.objects.create_user(email='viewer@fixture.invalid',password='fixture-password-V',name='Viewer')
    viewer_role=CompanyRole.objects.create(company=company_a,name='viewer',base_role='viewer',permissions={'write':['accounting']})
    Membership.objects.create(user=viewer,company=company_a,role=viewer_role)
    with connection.cursor() as cursor:
        cursor.execute("CREATE FUNCTION fixture_block_company_write() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fixture Company DML denied' USING ERRCODE='42501'; END $$")
        cursor.execute('CREATE TRIGGER fixture_no_company_dml BEFORE INSERT OR UPDATE OR DELETE ON django_runtime_company FOR EACH STATEMENT EXECUTE FUNCTION fixture_block_company_write()')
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
    # Role openers use this private socket; entitlement reads real Django membership.
    from hosted_request_binding import require_binding
    roles=(SimpleNamespace(actor=str(owner_a.pk),company=str(company_a.pk),role='lajur_fixture_a',secret=lambda:'fixture'),
           SimpleNamespace(actor=str(owner_b.pk),company=str(company_b.pk),role='lajur_fixture_b',secret=lambda:'fixture'))
    registry=SimpleNamespace(target=None,bindings=roles)
    fixture_target=[SOCKET,55432]
    def fixture_role(target,role,secret):
        return SimpleNamespace(open_connection=lambda:psycopg.connect(host=fixture_target[0],port=fixture_target[1],dbname=DB,user=role,autocommit=True,connect_timeout=5))
    from server_role_resolver import ServerRole
    from standalone_release_composition import prepare_standalone
    from django_runtime.runtime_services import configure
    entries=tuple((entry.actor,entry.company,ServerRole(entry.role,fixture_role(None,entry.role,None).open_connection)) for entry in roles)
    actual=prepare_standalone(entries=entries,storage_root=Path('/tmp/lajur-pg-fixture'),specs={})
    configure(actual.provider,actual.ledger)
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
    def wait_blocked(observer,waiting,blocker):
        deadline=time.monotonic()+1.5
        while time.monotonic()<deadline:
            if observer.execute('SELECT %s=ANY(pg_catalog.pg_blocking_pids(%s))',(blocker,waiting)).fetchone()[0]:return
            time.sleep(.02)
        raise AssertionError('expected database lock wait not observed')
    def race_orders(draft_id):
        # Writer-first: mutation must not run after revocation commits.
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=False) as writer, \
             psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as observer:
            writer.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=false WHERE membership_id=%s',(member_b.pk,))
            blocker=writer.info.backend_pid;ready=threading.Event();state={}
            pool=ThreadPoolExecutor(max_workers=1)
            def draft_attempt():
                with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=False) as c:
                    state['pid']=c.info.backend_pid;ready.set()
                    allowed=c.execute('SELECT * FROM lajur_identity.lock_draft_authority()').fetchall()
                    if allowed:
                        c.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET revision=revision+1,updated_at=now() WHERE id=%s',(draft_id,))
                    return bool(allowed)
            future=pool.submit(draft_attempt)
            try:
                if not ready.wait(1):raise AssertionError('draft worker unavailable')
                wait_blocked(observer,state['pid'],blocker)
                writer.commit()
                assert future.result(timeout=5) is False
            finally:
                writer.rollback();pool.shutdown(wait=True,cancel_futures=True)
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as reset:
            reset.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=true WHERE membership_id=%s',(member_b.pk,))
        # Draft-first: commit one mutation before the waiting revoke proceeds.
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=False) as draft, \
             psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as observer:
            assert len(draft.execute('SELECT * FROM lajur_identity.lock_draft_authority()').fetchall())==1
            assert draft.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET revision=revision+1,updated_at=now() WHERE id=%s RETURNING revision',(draft_id,)).fetchone()==(2,)
            blocker=draft.info.backend_pid;ready=threading.Event();state={};pool=ThreadPoolExecutor(max_workers=1)
            def revoke():
                with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=False) as c:
                    state['pid']=c.info.backend_pid;ready.set()
                    c.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=false WHERE membership_id=%s',(member_b.pk,))
                return True
            future=pool.submit(revoke)
            try:
                if not ready.wait(1):raise AssertionError('revoke worker unavailable')
                wait_blocked(observer,state['pid'],blocker)
                draft.commit()
                assert future.result(timeout=5) is True
            finally:
                draft.rollback();pool.shutdown(wait=True,cancel_futures=True)
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as reset:
            reset.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=true WHERE membership_id=%s',(member_b.pk,))
    with patch.object(fixture_draft_views,'_registry',registry), patch.object(bound_draft_store,'_validate'), \
         patch.object(bound_draft_store,'server_role',side_effect=fixture_role), \
         patch.object(bound_draft_store,'_ledger_marker'):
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
        b_id=b_url.rsplit('/',1)[1];race_orders(b_id)
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=True) as scoped:
            assert scoped.execute('SELECT revision FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(b_id,)).fetchone()==(2,)
        with connection.cursor() as cursor:
            cursor.execute("SELECT action FROM django_runtime_auditevent WHERE payload->>'draft_id'=%s ORDER BY id",(b_id,))
            assert [row[0] for row in cursor.fetchall()]==['manual_draft.created','manual_draft.updated']
        b_list=b.get('/manual-drafts');assert b_list.status_code==200
        b_html=b_list.content.decode()
        b_detail=b.get(b_url);assert b_detail.status_code==200 and b_detail.content.decode().count('177000')>=2
        # This mutation is allowed only to the disposable fixture migrator.
        # The same B session must fail at the actual SQL admission fence.
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as admin_seed:
            admin_seed.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=false WHERE membership_id=%s',(member_b.pk,))
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=True) as denied:
            assert denied.execute('SELECT * FROM lajur_identity.lock_draft_authority()').fetchall()==[]
        assert b.get('/manual-drafts').status_code==403
        with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user=MIGRATOR,autocommit=True) as admin_seed:
            admin_seed.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=true WHERE membership_id=%s',(member_b.pk,))
        assert b.get('/manual-drafts').status_code==200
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
        for table in ('django_runtime_membership','django_runtime_companyrole','django_runtime_hostedadminadmission','django_runtime_user'):
            assert not aconn.execute('SELECT has_table_privilege(current_user,%s,%s)',('lajur_identity.'+table,'INSERT,UPDATE,DELETE,TRUNCATE')).fetchone()[0]
        try:
            aconn.execute("INSERT INTO lajur_identity.django_runtime_auditevent (actor_id,company_id,action,payload,created_at) VALUES (%s,%s,%s,'{}'::jsonb,now())",(owner_a.pk,company_a.pk,'forged'))
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('native role forged audit')
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_a',autocommit=True) as acatalog:
        assert acatalog.execute('SELECT count(*) FROM lajur_ledger.accounts WHERE company_id=%s',(company_a.pk,)).fetchone()[0]==2
        assert acatalog.execute('SELECT count(*) FROM lajur_ledger.accounts WHERE company_id=%s',(company_b.pk,)).fetchone()[0]==0
        assert not acatalog.execute("SELECT has_table_privilege(current_user,'lajur_ledger.accounts','INSERT,UPDATE,DELETE,TRUNCATE')").fetchone()[0]
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_b',autocommit=True) as bconn:
        assert bconn.execute('SELECT count(*) FROM lajur_ledger.accounts WHERE company_id=%s',(company_b.pk,)).fetchone()[0]==2
        assert bconn.execute('SELECT count(*) FROM lajur_ledger.accounts WHERE company_id=%s',(company_a.pk,)).fetchone()[0]==0
        assert bconn.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE company_id=%s',(company_a.pk,)).fetchone()[0]==0
        assert bconn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET description=%s WHERE company_id=%s RETURNING id',('x',company_a.pk)).fetchall()==[]
    with connection.cursor() as cursor:
        cursor.execute('SELECT company_id,account_id,amount FROM fixture_ledger ORDER BY company_id,account_id')
        assert cursor.fetchall()==ledger_before
    # Re-run real login and read both isolated drafts after logical restore into
    # a second socket-only disposable PG cluster. Target/registry remain doubles.
    from qa.restore_fixture import run as restore_fixture
    def recheck_restored(socket,port):
        connection.close()
        fixture_target[:]=[socket,port]
        connections['default'].settings_dict.update(HOST=socket,PORT=str(port))
        try:
            with patch.object(fixture_draft_views,'_registry',registry),patch.object(bound_draft_store,'_validate'), \
                 patch.object(bound_draft_store,'server_role',side_effect=fixture_role),patch.object(bound_draft_store,'_ledger_marker'):
                restored_a=login(owner_a.email,'fixture-password-A')
                restored_b=login(owner_b.email,'fixture-password-B')
                aa=restored_a.get('/manual-drafts');bb=restored_b.get('/manual-drafts')
                assert aa.status_code==bb.status_code==200
                check_tenant_lists(aa.content.decode(),bb.content.decode())
                ad=restored_a.get(url);bd=restored_b.get(b_url)
                assert ad.status_code==bd.status_code==200
                assert ad.content.decode().count('135000')>=2 and bd.content.decode().count('177000')>=2
                assert restored_a.get(b_url).status_code==403 and restored_b.get(url).status_code==403
        finally:
            connection.close()
            fixture_target[:]=[SOCKET,55432]
            connections['default'].settings_dict.update(HOST=SOCKET,PORT='55432')
    restore_fixture(recheck_restored)
    # Rollback script makes subsequent draft writes fail closed without deleting audit.
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_admin',autocommit=False) as installer:
        installer.execute(Path('/app/qa/rollback_fail_closed.sql').read_text())
    with psycopg.connect(host=SOCKET,port=55432,dbname=DB,user='lajur_fixture_a',autocommit=True) as aconn:
        try: aconn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft SET revision=revision+1 WHERE company_id=%s',(company_a.pk,))
        except psycopg.errors.InsufficientPrivilege: pass
        else: raise AssertionError('rollback allowed unaudited draft writes')
    print('PASS: fixture migrations, marker rollback, registry, admission, RLS, draft audit and fail-closed rollback; runtime draft views and account selector used; fixture target marker and role connector are doubles; hosted target/roles not proved')
    connection.close()

if __name__ == '__main__':
    main()
