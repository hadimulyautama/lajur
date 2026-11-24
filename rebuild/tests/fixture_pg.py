"""Disposable PostgreSQL test: never imports or connects to an existing DB."""
import os
from pathlib import Path
import subprocess
import tempfile
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
from app.migrasi import terapkan

BIN = Path('/usr/lib/postgresql/18/bin')
MIGRATION = Path('/app/migrations/0001_draf.sql')


def command(*args):
    subprocess.run(args, check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   env={'PATH': str(BIN)+':/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C'})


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
                for role in ('lajur_a', 'lajur_b', 'lajur_viewer'):
                    admin.execute('CREATE ROLE '+role+' LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
                admin.execute('CREATE DATABASE lajur_uji OWNER lajur_owner')
            config = dict(host=str(sock), port=5432, dbname='lajur_uji')
            a, b, viewer, ca, cb = (uuid4() for _ in range(5))
            with psycopg.connect(**config, user='postgres', autocommit=True) as admin:
                admin.execute('SET ROLE lajur_owner')
                print('STAGE fixture_migration_start', flush=True)
                source = MIGRATION.read_bytes()
                if terapkan(admin, source) is not True or terapkan(admin, source) is not False:
                    raise AssertionError('migration retry unavailable')
                try: terapkan(admin, source+b'\n-- changed')
                except ValueError: pass
                else: raise AssertionError('migration mismatch unexpectedly accepted')
                print('STAGE fixture_migration_verified', flush=True)
                with admin.transaction():
                    admin.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)', (ca,'Demo A',cb,'Demo B'))
                    admin.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s)',
                                  (a,'a@fixture.invalid','fixture',b,'b@fixture.invalid','fixture',viewer,'v@fixture.invalid','fixture'))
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
                admin.execute('RESET ROLE')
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
