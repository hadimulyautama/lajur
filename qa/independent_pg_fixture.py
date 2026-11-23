"""Build-only synthetic cluster. No external database or credentials are accepted."""
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

if os.geteuid() == 0 or any(k.startswith("PG") or k.startswith("LAJUR_") or k == "DATABASE_URL" for k in os.environ):
    raise SystemExit("fixture requires nonroot and clean environment")
BIN = Path('/usr/lib/postgresql/18/bin')

def run(*args, **kwargs):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)

with tempfile.TemporaryDirectory(prefix="hosted-login-fixture-") as root:
    base = Path(root)
    data, sock = base / 'pg', base / 'socket'
    sock.mkdir(mode=0o700)
    ca, key, cert = base / 'ca.crt', base / 'server.key', base / 'server.crt'
    cakey, csr = base / 'ca.key', base / 'server.csr'
    ext = base / 'extensions'
    ext.write_text('subjectAltName=DNS:identity.railway.internal\nextendedKeyUsage=serverAuth\n')
    run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(cakey), '-out', str(ca), '-days', '1', '-subj', '/CN=fixture-ca')
    run('openssl', 'req', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(key), '-out', str(csr), '-subj', '/CN=identity.railway.internal')
    run('openssl', 'x509', '-req', '-in', str(csr), '-CA', str(ca), '-CAkey', str(cakey), '-CAcreateserial', '-out', str(cert), '-days', '1', '-extfile', str(ext))
    key.chmod(0o600)
    admin_password=secrets.token_urlsafe(32)
    pwfile=base/'fixture-admin-init-secret'
    pwfile.write_text(admin_password+'\n'); pwfile.chmod(0o600)
    try:
        run(str(BIN / 'initdb'), '-D', str(data), '--username=lajur_fixture_admin', '--pwfile='+str(pwfile), '--auth-local=scram-sha-256', '--auth-host=scram-sha-256', '--no-locale', '--encoding=UTF8')
    finally:
        pwfile.unlink(missing_ok=True)
    (data / 'pg_hba.conf').write_text('local all all scram-sha-256\nhostssl all lajur_fixture_admin 127.0.0.1/32 reject\nhostssl all all 127.0.0.1/32 scram-sha-256\n')
    running = False
    try:
        run(str(BIN / 'pg_ctl'), '-D', str(data), '-w', 'start', '-o', f'-h 127.0.0.1 -k {sock} -p 55432 -c ssl=on -c ssl_cert_file={cert} -c ssl_key_file={key}')
        running = True
        print('STAGE synthetic_cluster_started', flush=True)
        import psycopg
        admin = psycopg.connect(host=str(sock), port=55432, dbname='postgres', user='lajur_fixture_admin',password=admin_password,autocommit=True)
        pw_m, pw_w, pw_a, pw_b, pw_ra, pw_rb = (secrets.token_urlsafe(32) for _ in range(6))
        from psycopg import sql
        with admin.cursor() as c:
            c.execute(sql.SQL('CREATE ROLE lajur_fixture_migrator LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_m)))
            c.execute(sql.SQL('CREATE ROLE fixture_identity_web LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_w)))
            c.execute(sql.SQL('CREATE ROLE lajur_fixture_a LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_a)))
            c.execute(sql.SQL('CREATE ROLE lajur_fixture_b LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_b)))
            c.execute(sql.SQL('CREATE ROLE lajur_fixture_read_a LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_ra)))
            c.execute(sql.SQL('CREATE ROLE lajur_fixture_read_b LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_rb)))
            c.execute('CREATE ROLE lajur_report_resolver NOLOGIN NOINHERIT NOBYPASSRLS')
            c.execute('CREATE ROLE lajur_draft_auditor NOLOGIN NOINHERIT NOBYPASSRLS')
            c.execute('CREATE ROLE lajur_draft_fence_owner NOLOGIN NOINHERIT NOBYPASSRLS')
            c.execute('REVOKE CONNECT ON DATABASE postgres FROM PUBLIC')
            c.execute('REVOKE CONNECT ON DATABASE template1 FROM PUBLIC')
            c.execute('CREATE DATABASE lajur_draft_fixture OWNER lajur_fixture_migrator')
            c.execute('REVOKE ALL ON DATABASE lajur_draft_fixture FROM PUBLIC')
            c.execute('GRANT CONNECT ON DATABASE lajur_draft_fixture TO fixture_identity_web,lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b')
        admin.close()
        admin = psycopg.connect(host=str(sock), port=55432, dbname='lajur_draft_fixture', user='lajur_fixture_admin',password=admin_password,autocommit=True)
        admin.execute('CREATE SCHEMA lajur_identity AUTHORIZATION lajur_fixture_migrator')
        admin.execute('CREATE SCHEMA lajur_private AUTHORIZATION lajur_fixture_migrator')
        os.environ.update(DJANGO_SETTINGS_MODULE='hosted_profile.settings', LAJUR_HOSTED_HOST='lajur.example.test', LAJUR_HOSTED_DJANGO_SECRET=secrets.token_urlsafe(64), LAJUR_HOSTED_IDENTITY_HOST='identity.railway.internal', LAJUR_HOSTED_IDENTITY_DB='lajur_draft_fixture', LAJUR_HOSTED_IDENTITY_USER='lajur_fixture_migrator', LAJUR_HOSTED_IDENTITY_PASSWORD=pw_m, LAJUR_HOSTED_IDENTITY_CA=str(ca))
        import django
        django.setup()
        from django.conf import settings
        # Test-only loopback routing; the profile still verifies the exact SAN.
        settings.DATABASES['default']['OPTIONS']['hostaddr'] = '127.0.0.1'
        settings.DATABASES['default']['PORT'] = '55432'
        from django.core.management import call_command
        print('STAGE django_migrations_start', flush=True)
        call_command('migrate', verbosity=0, interactive=False)
        # Trigger functions need no direct reader EXECUTE. Strip the default
        # PUBLIC grant on the identity migrations' known fixture functions.
        for function in (
            'native_audit_immutable', 'native_profile_immutable',
            'job_guard_durablejob', 'job_guard_jobattempt',
            'job_guard_outboxevent', 'job_guard_localinbox',
            'native_api_grant_guard',
        ):
            admin.execute(sql.SQL('REVOKE EXECUTE ON FUNCTION {}() FROM PUBLIC').format(
                sql.Identifier('lajur_identity', function)))
        from django_runtime.models import User, Company, CompanyRole, Membership, HostedAdminAdmission
        from django.db import connection, connections
        password = secrets.token_urlsafe(24)
        company_ids, actor_ids = {}, {}
        for suffix in ('a', 'b'):
            person = User.objects.create_user(email=f'{suffix}@fixture.invalid', password=password, name=f'Person {suffix}')
            actor_ids[suffix] = person.id
            company = Company.objects.create(name=f'Fixture {suffix.upper()}', storage_key=f'fixture-{suffix}', storage_backend='postgresql')
            company_ids[suffix] = company.id
            role = CompanyRole.objects.create(company=company, name='owner', base_role='owner', permissions={'read':['accounting'],'write':['accounting']})
            member = Membership.objects.create(user=person, company=company, role=role)
            HostedAdminAdmission.objects.create(membership=member, active=True)
        viewer=User.objects.create_user(email='viewer@fixture.invalid', password=password, name='Viewer fixture')
        company_a=Company.objects.get(id=company_ids['a'])
        viewer_role=CompanyRole.objects.create(company=company_a,name='viewer',base_role='viewer',permissions={'read':['accounting']})
        Membership.objects.create(user=viewer,company=company_a,role=viewer_role)
        with connection.cursor() as c:
            c.execute('GRANT USAGE ON SCHEMA lajur_identity TO fixture_identity_web')
            for table in ('django_runtime_user', 'django_runtime_company', 'django_runtime_companyrole', 'django_runtime_membership', 'django_runtime_hostedadminadmission'):
                c.execute(sql.SQL('GRANT SELECT ON {} TO fixture_identity_web').format(sql.Identifier(table)))
            c.execute('GRANT UPDATE (last_login) ON django_runtime_user TO fixture_identity_web')
            for table in ('django_session', 'django_runtime_loginattempt'):
                c.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO fixture_identity_web').format(sql.Identifier(table)))
            c.execute('GRANT INSERT ON django_runtime_auditevent TO fixture_identity_web')
            c.execute('GRANT SELECT (id) ON django_runtime_auditevent TO fixture_identity_web')
            c.execute('GRANT USAGE ON ALL SEQUENCES IN SCHEMA lajur_identity TO fixture_identity_web')
        print('STAGE fixture_identity_migrated', flush=True)
        admin.execute('CREATE TABLE lajur_private.principal_registry (principal name PRIMARY KEY, principal_oid oid NOT NULL UNIQUE, actor_id uuid NOT NULL, company_id uuid NOT NULL)')
        for suffix in ('a','b'):
            admin.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',
                          (actor_ids[suffix], company_ids[suffix], 'lajur_fixture_'+suffix))
        for suffix in ('a','b'):
            admin.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',
                          (actor_ids[suffix], company_ids[suffix], 'lajur_fixture_read_'+suffix))
        admin.execute("CREATE FUNCTION lajur_private.current_company() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.company_id FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$")
        admin.execute("CREATE FUNCTION lajur_private.current_actor() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.actor_id FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$")
        admin.execute('GRANT USAGE,CREATE ON SCHEMA lajur_private TO lajur_report_resolver')
        admin.execute('GRANT SELECT ON lajur_private.principal_registry TO lajur_report_resolver')
        admin.execute('ALTER FUNCTION lajur_private.current_company() OWNER TO lajur_report_resolver')
        admin.execute('ALTER FUNCTION lajur_private.current_actor() OWNER TO lajur_report_resolver')
        admin.execute('REVOKE CREATE ON SCHEMA lajur_private FROM lajur_report_resolver')
        admin.execute('REVOKE ALL ON SCHEMA lajur_private FROM PUBLIC')
        admin.execute('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA lajur_private FROM PUBLIC')
        admin.execute('GRANT USAGE ON SCHEMA lajur_private TO lajur_fixture_migrator,lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b')
        admin.execute('GRANT EXECUTE ON FUNCTION lajur_private.current_company(),lajur_private.current_actor() TO lajur_fixture_migrator,lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b')
        admin.execute('GRANT USAGE ON SCHEMA lajur_identity TO lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b')
        for name in ('draft_tenant_rls_candidate.sql','0014_draft_audit_candidate.sql','0015_draft_fence_candidate.sql'):
            admin.execute((Path('/app/qa') / name).read_text())
        admin.execute('GRANT EXECUTE ON FUNCTION lajur_identity.lock_draft_authority() TO lajur_fixture_a,lajur_fixture_b,lajur_fixture_read_a,lajur_fixture_read_b')
        admin.execute('GRANT SELECT,INSERT ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b')
        admin.execute('GRANT UPDATE (date_text,description,lines,revision,updated_at,archived_at) ON lajur_identity.django_runtime_manualjournaldraft TO lajur_fixture_a,lajur_fixture_b')
        print('STAGE fixture_draft_fence_installed', flush=True)
        with psycopg.connect(host=str(sock), port=55432, dbname='lajur_draft_fixture', user='lajur_fixture_migrator',password=pw_m,autocommit=True) as migrator:
            migrator.execute(Path('/app/qa/fixture_027_accounts.sql').read_text())
        admin.execute(Path('/app/qa/fixture_report_ledger.sql').read_text())
        admin.execute('ALTER ROLE lajur_fixture_migrator NOLOGIN')
        from qa.fixture_027_accounts import populate, verify_isolation
        populate(admin, company_ids['a'], company_ids['b'])
        from qa.fixture_report_seed import populate_report
        populate_report(admin, company_ids['a'], company_ids['b'])
        def actor(role, password):
            return psycopg.connect(host='identity.railway.internal',hostaddr='127.0.0.1',port=55432,
                dbname='lajur_draft_fixture',user=role,password=password,sslmode='verify-full',
                sslrootcert=str(ca),autocommit=True,connect_timeout=5)
        from qa.fixture_reader_checks import check_readers
        with actor('lajur_fixture_read_a',pw_ra) as ra, actor('lajur_fixture_read_b',pw_rb) as rb:
            check_readers(ra,rb,company_ids['a'],company_ids['b'])
        print('PASS synthetic reader cross-tenant RLS and direct write denial',flush=True)
        with actor('lajur_fixture_a',pw_a) as a, actor('lajur_fixture_b',pw_b) as b:
            verify_isolation(a,b,company_ids['a'],company_ids['b'])
            from psycopg.types.json import Jsonb
            from uuid import uuid4
            draft = uuid4()
            with a.transaction():
                fence=a.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_draft_authority()').fetchall()
                assert len(fence)==1 and fence[0][0]==actor_ids['a'] and fence[0][1]==company_ids['a'] and fence[0][2]=='lajur_fixture_a' and fence[0][4] is True
                a.execute('INSERT INTO lajur_identity.django_runtime_manualjournaldraft (id,company_id,created_by_id,date_text,description,lines,revision,updated_at,archived_at) VALUES (%s,%s,%s,%s,%s,%s,1,now(),NULL)',
                    (draft,company_ids['a'],actor_ids['a'],'2026-01-01','Draf contoh',Jsonb([{'account_id':'a-expense','debit':'125000','credit':'','description':''},{'account_id':'a-cash','debit':'','credit':'125000','description':''}])))
            assert len(a.execute('SELECT id FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchall())==1
            assert b.execute('SELECT id FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchall()==[]
        assert admin.execute("SELECT count(*) FROM lajur_identity.django_runtime_auditevent WHERE action='manual_draft.created' AND payload->>'draft_id'=%s",(str(draft),)).fetchone()==(1,)
        assert admin.execute("SELECT count(*) FROM ledger.journal_entries").fetchone()==(4,)
        print('PASS isolated PostgreSQL role, synthetic accounts, draft and atomic audit', flush=True)
        print('SCOPE synthetic report schema, not canonical migration or operational authority', flush=True)
        connections.close_all()
        settings.DATABASES['default']['USER'] = 'fixture_identity_web'
        settings.DATABASES['default']['PASSWORD'] = pw_w
        from django.test import Client
        import re
        def exercise(email, own, other, own_id, foreign_id):
            client = Client(enforce_csrf_checks=True, HTTP_HOST='lajur.example.test', HTTP_ORIGIN='https://lajur.example.test')
            page = client.get('/login', secure=True)
            assert page.status_code == 200
            token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', page.content).group(1).decode()
            response = client.post('/login', {'email':email, 'password':password, 'csrfmiddlewaretoken':token}, secure=True)
            assert response.status_code == 302 and response['Location'] == '/companies'
            response = client.get('/companies', secure=True)
            assert response.status_code == 200 and own in response.content and other not in response.content
            token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', response.content).group(1).decode()
            denied = client.post('/companies/switch', {'company_id':str(foreign_id), 'csrfmiddlewaretoken':token}, secure=True)
            assert denied.status_code == 403
            accepted = client.post('/companies/switch', {'company_id':str(own_id), 'csrfmiddlewaretoken':token}, secure=True)
            assert accepted.status_code == 302 and accepted['Location'] == '/'
            landing = client.get('/', secure=True)
            assert landing.status_code == 200 and own in landing.content and other not in landing.content
            assert client.get('/journal', secure=True).status_code == 404
        exercise('a@fixture.invalid', b'Fixture A', b'Fixture B', company_ids['a'], company_ids['b'])
        exercise('b@fixture.invalid', b'Fixture B', b'Fixture A', company_ids['b'], company_ids['a'])
        print('PASS hosted native login and company chooser, two synthetic tenants', flush=True)
        from qa.route_pg_fixture import run as run_route_fixture
        fixture_passwords={'a':pw_a,'b':pw_b,'read_a':pw_ra,'read_b':pw_rb,'login':password,'identity':pw_w,
             'django_secret':os.environ['LAJUR_HOSTED_DJANGO_SECRET']}
        route_ids=run_route_fixture(base,ca,actor_ids,company_ids,fixture_passwords,admin)
        from qa.independent_restore_fixture import restore
        print('STAGE second_cluster_restore_start', flush=True)
        restore(base,sock,route_ids,admin_password,fixture_passwords,actor_ids,company_ids)
        admin.close()
        connections.close_all()
    finally:
        if running:
            run(str(BIN / 'pg_ctl'), '-D', str(data), '-m', 'immediate', '-w', 'stop')
