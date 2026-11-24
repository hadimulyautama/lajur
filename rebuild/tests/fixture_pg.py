"""Disposable PostgreSQL test: never imports or connects to an existing DB."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from uuid import uuid4
from unittest.mock import patch

import psycopg
from psycopg.types.json import Jsonb
from app.migrasi import terapkan
from app.sandi import buat as buat_sandi
from app.pasang_pilot import install as install_pilot

BIN = Path('/usr/lib/postgresql/18/bin')
MIGRATION = Path('/app/migrations/0001_draf.sql')
MIGRATION2 = Path('/app/migrations/0002_sesi_rekening.sql')


def command(*args):
    subprocess.run(args, check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   env={'PATH': str(BIN)+':/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C'})


def http_smoke(root, ca, cb):
    """Real TLS + PostgreSQL; only DNS resolution is substituted in fixture."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app import db
    host = 'lajur-fixture.up.railway.app'; origin = 'https://'+host
    values = dict(LAJUR_PUBLIC_HOST=host, LAJUR_CSRF_SECRET='synthetic-csrf-secret-'+'a'*32,
                  LAJUR_DB_HOST='fixture-beta.railway.internal', LAJUR_DB_NAME='lajur_uji',
                  LAJUR_DB_USER='lajur_identitas', LAJUR_DB_PASSWORD='synthetic-fixture-password',
                  LAJUR_DB_CA=str(root/'ca.crt'),
                  LAJUR_ROLE_PASSWORDS_JSON=json.dumps({'lajur_a':'synthetic-fixture-password','lajur_b':'synthetic-fixture-password'}))
    real_connect = psycopg.connect
    def fixture_connect(**kwargs):
        kwargs.update(hostaddr='127.0.0.1', port=55432)
        return real_connect(**kwargs)
    def login(client, email, company):
        page = client.get('/login'); assert page.status_code == 200
        token = client.cookies.get('lajur_login_csrf')
        response = client.post('/login', data={'email':email,'password':'contoh-password-aman','csrf':token}, headers={'Origin':origin}, follow_redirects=False)
        assert response.status_code == 303
        csrf = client.cookies.get('lajur_csrf')
        response = client.post('/perusahaan',data={'company':str(company),'csrf':csrf},headers={'Origin':origin},follow_redirects=False)
        assert response.status_code == 303
        return csrf
    with patch.dict(os.environ,values,clear=True), patch.object(db.psycopg,'connect',side_effect=fixture_connect):
        client = TestClient(app,base_url=origin)
        assert client.get('/health').status_code == 200
        csrf = login(client,'a@fixture.invalid',ca)
        page = client.get('/draf'); assert page.status_code == 200 and 'Kas A' in page.text and 'Kas B' not in page.text
        response = client.post('/draf', data={'description':'Draf HTTP A','debit_account':'500','credit_account':'100','amount':'125000','csrf':csrf},
                               headers={'Origin':origin},follow_redirects=False)
        assert response.status_code == 303
        detail = response.headers['location']
        assert client.get(detail).status_code == 200
        assert client.post('/logout',data={'csrf':csrf},headers={'Origin':origin},follow_redirects=False).status_code == 303
        client = TestClient(app,base_url=origin)
        login(client,'a@fixture.invalid',ca)
        assert 'Draf HTTP A' in client.get(detail).text
        other = TestClient(app,base_url=origin);login(other,'b@fixture.invalid',cb)
        page = other.get('/draf'); assert page.status_code == 200 and 'Draf HTTP A' not in page.text and 'Kas B' in page.text
        assert other.get(detail).status_code == 404
        view = TestClient(app,base_url=origin);login(view,'v@fixture.invalid',ca)
        assert view.get('/draf').status_code == 403
        assert client.post('/draf',data={'description':'ditolak','debit_account':'500','credit_account':'100','amount':'1','csrf':'bad'},headers={'Origin':origin}).status_code == 403
    print('PASS simulated HTTP staff login, draft reopen and tenant isolation with real PostgreSQL TLS',flush=True)


def main():
    if os.geteuid() == 0 or any(k.startswith(('PG', 'LAJUR_')) or k == 'DATABASE_URL' for k in os.environ):
        raise ValueError('fixture scope unavailable')
    version = subprocess.run([str(BIN/'postgres'), '--version'], check=True, capture_output=True, text=True, timeout=5).stdout
    if not version.startswith('postgres (PostgreSQL) 18.7'):
        raise ValueError('fixture version unavailable')
    print('STAGE fixture_version_verified', flush=True)
    with tempfile.TemporaryDirectory(prefix='lajur-rebuild-pg-', dir='/tmp') as temp:
        root = Path(temp); data = root/'data'; sock = root/'socket'; sock.mkdir(mode=0o700)
        started = False
        try:
            command(str(BIN/'initdb'), '-D', str(data), '-U', 'postgres', '-A', 'trust', '--no-locale', '--encoding=UTF8', '--no-sync')
            command(str(BIN/'pg_ctl'), '-D', str(data), '-l', str(root/'pg.log'), '-w', 'start',
                    '-o', '-c listen_addresses= -c unix_socket_directories='+str(sock))
            started = True
            print('STAGE fixture_cluster_started', flush=True)
            with psycopg.connect(host=str(sock), port=5432, user='postgres', dbname='postgres', autocommit=True) as admin:
                row = admin.execute("SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num')").fetchone()
                if row != ('postgres', 'postgres', True, '', '180007'):
                    checks = admin.execute("SELECT current_database()='postgres',session_user='postgres',inet_server_addr() IS NULL,current_setting('listen_addresses')='',current_setting('server_version_num')='180007'").fetchone()
                    if type(checks) is tuple and len(checks) == 5 and all(type(value) is bool for value in checks):
                        for name, value in zip(('database','user','socket','listen','version'),checks,strict=True):
                            print('FIXTURE_SCOPE '+name+'='+('ok' if value else 'mismatch'),flush=True)
                    raise ValueError('fixture target unavailable')
                if admin.execute("SELECT current_setting('server_encoding')").fetchone() != ('UTF8',):
                    raise ValueError('fixture encoding unavailable')
                print('STAGE fixture_target_verified', flush=True)
                admin.execute('CREATE ROLE lajur_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
                for role in ('lajur_a', 'lajur_b', 'lajur_viewer', 'lajur_identitas'):
                    admin.execute('CREATE ROLE '+role+' LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
                    admin.execute("ALTER ROLE "+role+" PASSWORD 'synthetic-fixture-password'")
                admin.execute('CREATE DATABASE lajur_uji OWNER lajur_owner')
            config = dict(host=str(sock), port=5432, dbname='lajur_uji')
            a, b, viewer, ca, cb = (uuid4() for _ in range(5))
            with psycopg.connect(**config, user='postgres', autocommit=True) as admin:
                admin.execute('SET ROLE lajur_owner')
                print('STAGE fixture_migration_start', flush=True)
                source = MIGRATION.read_bytes(); next_source = MIGRATION2.read_bytes()
                if terapkan(admin, source, next_source) is not True or terapkan(admin, source, next_source) is not False:
                    raise AssertionError('migration retry unavailable')
                try: terapkan(admin, source+b'\n-- changed', next_source)
                except ValueError: pass
                else: raise AssertionError('migration mismatch unexpectedly accepted')
                print('STAGE fixture_migration_verified', flush=True)
                with admin.transaction():
                    admin.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)', (ca,'Demo A',cb,'Demo B'))
                    password = buat_sandi('contoh-password-aman')
                    admin.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                                  (a,'a@fixture.invalid',password,b,'b@fixture.invalid',password,viewer,'v@fixture.invalid',password))
                    admin.execute('INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true),(%s,%s,%s,true),(%s,%s,%s,true)',
                                  (a,ca,'admin',b,cb,'admin',viewer,ca,'viewer'))
                    for role, actor, company in (('lajur_a',a,ca),('lajur_b',b,cb),('lajur_viewer',viewer,ca)):
                        admin.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',
                                      (actor,company,role))
                    admin.execute('GRANT USAGE ON SCHEMA lajur TO lajur_a,lajur_b,lajur_viewer')
                    admin.execute('GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_a,lajur_b,lajur_viewer')
                    admin.execute('GRANT SELECT ON lajur.draf TO lajur_a,lajur_b,lajur_viewer')
                    admin.execute('GRANT INSERT ON lajur.draf TO lajur_a,lajur_b')
                    admin.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada) ON lajur.draf TO lajur_a,lajur_b')
                    admin.execute('GRANT SELECT ON lajur.rekening TO lajur_a,lajur_b')
                    admin.execute('GRANT USAGE ON SCHEMA lajur TO lajur_identitas')
                    admin.execute('GRANT SELECT ON lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_identitas')
                    admin.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON lajur.sesi,lajur.percobaan_login TO lajur_identitas')
                admin.execute('RESET ROLE')
                # Fixture bootstrap alone inserts account examples; web receives
                # SELECT only and cannot mutate the chart of accounts.
                admin.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                              (ca,'100','Kas A',ca,'500','Beban A',cb,'100','Kas B',cb,'500','Beban B'))
                assert admin.execute("SELECT to_regclass('lajur.jurnal') IS NULL").fetchone() == (True,)
            print('STAGE fixture_identity_seeded', flush=True)
            first, second = uuid4(), uuid4()
            with psycopg.connect(**config, user='lajur_a', autocommit=True) as one, psycopg.connect(**config, user='lajur_b', autocommit=True) as two:
                one.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                            (first,ca,a,'A',Jsonb([])))
                assert two.execute('SELECT id FROM lajur.draf').fetchall() == []
                assert two.execute('UPDATE lajur.draf SET keterangan=%s WHERE id=%s', ('ubah',first)).rowcount == 0
                two.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                            (second,cb,b,'B',Jsonb([])))
                assert one.execute('SELECT id FROM lajur.draf').fetchall() == [(first,)]
                assert one.execute('UPDATE lajur.draf SET keterangan=%s WHERE id=%s AND revisi=1', ('A baru',first)).rowcount == 1
                assert one.execute('UPDATE lajur.draf SET keterangan=%s WHERE id=%s AND revisi=1', ('stale',first)).rowcount == 0
                print('STAGE fixture_tenant_separation_verified', flush=True)
                try: one.execute('INSERT INTO lajur.audit_draf(perusahaan_id,pengguna_id,draf_id,tindakan,revisi) VALUES (%s,%s,%s,%s,%s)', (ca,a,first,'buat',1))
                except psycopg.errors.InsufficientPrivilege: pass
                else: raise AssertionError('audit direct write unexpectedly allowed')
            with psycopg.connect(**config, user='lajur_viewer', autocommit=True) as read:
                assert read.execute('SELECT id FROM lajur.draf').fetchall() == []
                try: read.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)', (uuid4(),ca,viewer,'viewer',Jsonb([])))
                except psycopg.errors.InsufficientPrivilege: pass
                else: raise AssertionError('viewer write unexpectedly allowed')
            with psycopg.connect(**config, user='postgres', autocommit=True) as admin:
                admin.execute('SET ROLE lajur_owner')
                assert admin.execute('SELECT count(*) FROM lajur.audit_draf').fetchone() == (3,)
                admin.execute("CREATE FUNCTION lajur.uji_audit_gagal() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fixture audit failure'; END $$")
                admin.execute('CREATE TRIGGER uji_audit_gagal BEFORE INSERT ON lajur.audit_draf FOR EACH ROW EXECUTE FUNCTION lajur.uji_audit_gagal()')
            with psycopg.connect(**config, user='lajur_a', autocommit=True) as one:
                try: one.execute('UPDATE lajur.draf SET keterangan=%s WHERE id=%s', ('harus batal',first))
                except psycopg.errors.RaiseException: pass
                else: raise AssertionError('audit failure did not reject draft')
                assert one.execute('SELECT keterangan,revisi FROM lajur.draf WHERE id=%s', (first,)).fetchone() == ('A baru',2)
            print('PASS PostgreSQL tenant drafts, stale revision, audit rollback and viewer denial', flush=True)
            # The actual installer operates in another new database, not an
            # alternate mock schema, and is always inside this disposable cluster.
            with psycopg.connect(host=str(sock), port=5432, user='postgres', dbname='postgres', autocommit=True) as admin:
                admin.execute('CREATE DATABASE lajur_beta_pilot')
            pilot_config = dict(host=str(sock), port=5432, dbname='lajur_beta_pilot')
            synthetic_passwords = ['fixture-password-'+str(n)+'-only' for n in range(5)]
            with psycopg.connect(**pilot_config, user='postgres') as admin:
                install_pilot(admin, synthetic_passwords, source, next_source, local_socket=True)
            with psycopg.connect(**pilot_config, user='postgres', autocommit=True) as admin:
                assert admin.execute('SELECT count(*) FROM lajur.perusahaan').fetchone() == (2,)
                assert admin.execute('SELECT count(*) FROM lajur.pengguna').fetchone() == (2,)
                assert admin.execute('SELECT to_regclass(\'lajur.jurnal\') IS NULL').fetchone() == (True,)
            print('PASS synthetic pilot installer, migration, least-privilege roles and accounts', flush=True)
            with psycopg.connect(**config, user='postgres', autocommit=True) as admin:
                admin.execute('SET ROLE lajur_owner')
                admin.execute('DROP TRIGGER uji_audit_gagal ON lajur.audit_draf')
                admin.execute('DROP FUNCTION lajur.uji_audit_gagal()')
            # This cluster exists solely inside the build layer. Its loopback
            # TLS is never exposed in the final image or to a real service.
            command('/usr/bin/openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                    '-subj','/CN=Fixture CA','-addext','basicConstraints=critical,CA:TRUE',
                    '-keyout',str(root/'ca.key'),'-out',str(root/'ca.crt'))
            command('/usr/bin/openssl','req','-newkey','rsa:2048','-nodes','-subj','/CN=Fixture Server',
                    '-keyout',str(root/'server.key'),'-out',str(root/'server.csr'))
            (root/'leaf.ext').write_text('basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:fixture-beta.railway.internal\n')
            command('/usr/bin/openssl','x509','-req','-in',str(root/'server.csr'),'-CA',str(root/'ca.crt'),
                    '-CAkey',str(root/'ca.key'),'-set_serial','7','-days','1','-sha256','-extfile',str(root/'leaf.ext'),'-out',str(root/'server.crt'))
            (root/'server.key').chmod(0o600)
            (root/'hba').write_text('local all all trust\nhostnossl all all 127.0.0.1/32 reject\nhostssl lajur_uji all 127.0.0.1/32 scram-sha-256\nhost all all 127.0.0.1/32 reject\n')
            command(str(BIN/'pg_ctl'),'-D',str(data),'-m','fast','-w','stop');started=False
            command(str(BIN/'pg_ctl'),'-D',str(data),'-l',str(root/'pg.log'),'-w','start','-o',
                    '-c listen_addresses=127.0.0.1 -c port=55432 -c unix_socket_directories='+str(sock)+
                    ' -c ssl=on -c ssl_cert_file='+str(root/'server.crt')+' -c ssl_key_file='+str(root/'server.key')+' -c hba_file='+str(root/'hba'))
            started=True
            print('STAGE fixture_tls_http_start', flush=True)
            http_smoke(root,ca,cb)
            # Reuse the runtime HBA exactly except fixture-only loopback family.
            script = Path('/app/pg-start.sh').read_text()
            hba = script.split("<<'HBA'\\n", 1)[1].split('\\nHBA\\n', 1)[0]
            (root/'hba').write_text(hba.replace('::/0', '127.0.0.1/32')+'\\n')
            with psycopg.connect(**pilot_config, user='postgres', autocommit=True) as admin:
                assert admin.execute('SELECT pg_catalog.pg_reload_conf()').fetchone() == (True,)
            # A new client forces pg_hba.conf reload and uses the actual
            # installer-created roles, passwords and database.
            remote = dict(host='fixture-beta.railway.internal', hostaddr='127.0.0.1', port=55432,
                          dbname='lajur_beta_pilot', sslmode='verify-full', sslrootcert=str(root/'ca.crt'))
            with psycopg.connect(**remote, user='lajur_pilot_a', password=synthetic_passwords[1]) as first:
                assert first.pgconn.ssl_in_use
                actor, company = first.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
                assert first.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (2,)
                draft_id = uuid4()
                first.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                              (draft_id,company,actor,'Draf pilot sintetis',Jsonb([])))
            with psycopg.connect(**remote, user='lajur_pilot_b', password=synthetic_passwords[2]) as second:
                assert second.execute('SELECT count(*) FROM lajur.draf WHERE id=%s', (draft_id,)).fetchone() == (0,)
                assert second.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (2,)
            for changed in ({'host':'wrong.railway.internal'}, {'sslmode':'disable'},
                            {'sslrootcert':str(root/'server.crt')}, {'user':'postgres'}):
                negative = dict(remote, user='lajur_pilot_a', password=synthetic_passwords[1]); negative.update(changed)
                try:
                    with psycopg.connect(**negative, connect_timeout=3): pass
                except psycopg.OperationalError: pass
                else: raise AssertionError('fixture TLS or admin rejection unavailable')
            print('PASS installed pilot roles with runtime HBA, verified TLS and negative connections', flush=True)
        finally:
            if started or (data/'postmaster.pid').exists():
                command(str(BIN/'pg_ctl'), '-D', str(data), '-m', 'immediate', '-w', 'stop')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        kind = type(error).__name__
        if kind not in {'AssertionError','ValueError','OperationalError','ProgrammingError','InsufficientPrivilege','UndefinedTable'}:
            kind = 'OTHER'
        print('FIXTURE_FAILURE category='+kind, flush=True)
        known = {'fixture scope unavailable', 'fixture version unavailable', 'fixture target unavailable',
                 'fixture encoding unavailable', 'Keadaan migrasi tidak dikenal.', 'Versi migrasi tidak sesuai.'}
        if str(error) in known:
            print('FIXTURE_FAILURE reason='+str(error), flush=True)
        raise SystemExit('synthetic fixture failed') from None
