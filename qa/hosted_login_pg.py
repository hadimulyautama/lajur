"""Build-only synthetic cluster. No external database or credentials are accepted."""
import os
import secrets
import subprocess
import tempfile
import pwd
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
    run(str(BIN / 'initdb'), '-D', str(data), '--auth-local=trust', '--auth-host=scram-sha-256', '--no-locale', '--encoding=UTF8')
    (data / 'pg_hba.conf').write_text('local all all trust\nhostssl all all 127.0.0.1/32 scram-sha-256\n')
    running = False
    try:
        run(str(BIN / 'pg_ctl'), '-D', str(data), '-w', 'start', '-o', f'-h 127.0.0.1 -k {sock} -p 55432 -c ssl=on -c ssl_cert_file={cert} -c ssl_key_file={key}')
        running = True
        import psycopg
        admin = psycopg.connect(host=str(sock), port=55432, dbname='postgres', user=pwd.getpwuid(os.geteuid()).pw_name, autocommit=True)
        pw_m, pw_w = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        from psycopg import sql
        with admin.cursor() as c:
            c.execute(sql.SQL('CREATE ROLE fixture_migrator LOGIN PASSWORD {}').format(sql.Literal(pw_m)))
            c.execute(sql.SQL('CREATE ROLE fixture_identity_web LOGIN NOINHERIT NOBYPASSRLS PASSWORD {}').format(sql.Literal(pw_w)))
            c.execute('CREATE DATABASE fixture_identity OWNER fixture_migrator')
        admin.close()
        os.environ.update(DJANGO_SETTINGS_MODULE='hosted_profile.settings', LAJUR_HOSTED_HOST='lajur.example.test', LAJUR_HOSTED_DJANGO_SECRET=secrets.token_urlsafe(64), LAJUR_HOSTED_IDENTITY_HOST='identity.railway.internal', LAJUR_HOSTED_IDENTITY_DB='fixture_identity', LAJUR_HOSTED_IDENTITY_USER='fixture_migrator', LAJUR_HOSTED_IDENTITY_PASSWORD=pw_m, LAJUR_HOSTED_IDENTITY_CA=str(ca))
        import django
        django.setup()
        from django.conf import settings
        # Test-only loopback routing; the profile still verifies the exact SAN.
        settings.DATABASES['default']['OPTIONS']['hostaddr'] = '127.0.0.1'
        settings.DATABASES['default']['PORT'] = '55432'
        from django.core.management import call_command
        call_command('migrate', verbosity=0, interactive=False)
        from django_runtime.models import User, Company, CompanyRole, Membership
        from django.db import connection, connections
        password = secrets.token_urlsafe(24)
        company_ids = {}
        for suffix in ('a', 'b'):
            person = User.objects.create_user(email=f'{suffix}@fixture.invalid', password=password, name=f'Person {suffix}')
            company = Company.objects.create(name=f'Fixture {suffix.upper()}', storage_key=f'fixture-{suffix}', storage_backend='postgresql')
            company_ids[suffix] = company.id
            role = CompanyRole.objects.create(company=company, name='owner', base_role='owner', permissions={})
            Membership.objects.create(user=person, company=company, role=role)
        with connection.cursor() as c:
            c.execute('GRANT USAGE ON SCHEMA public TO fixture_identity_web')
            for table in ('django_runtime_user', 'django_runtime_company', 'django_runtime_companyrole', 'django_runtime_membership'):
                c.execute(sql.SQL('GRANT SELECT ON {} TO fixture_identity_web').format(sql.Identifier(table)))
            c.execute('GRANT UPDATE (last_login) ON django_runtime_user TO fixture_identity_web')
            for table in ('django_session', 'django_runtime_loginattempt'):
                c.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO fixture_identity_web').format(sql.Identifier(table)))
            c.execute('GRANT INSERT ON django_runtime_auditevent TO fixture_identity_web')
            c.execute('GRANT SELECT (id) ON django_runtime_auditevent TO fixture_identity_web')
            c.execute('GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO fixture_identity_web')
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
        connections.close_all()
    finally:
        if running:
            run(str(BIN / 'pg_ctl'), '-D', str(data), '-m', 'immediate', '-w', 'stop')
