"""Install synthetic pilot into the existing dedicated empty database.

Operator must independently verify the Railway service, deployment and volume
before running this command. This module does not attest Railway metadata.
Never run it from the web process or against an existing application database.
This candidate installs in the existing dedicated empty postgres database.
"""
import os
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql

from . import sandi
from .konfigurasi import database
from .migrasi import terapkan, terapkan_jurnal

PILOT_DATABASE = 'postgres'
ROLES = ('lajur_pilot_owner', 'lajur_pilot_identity', 'lajur_pilot_a', 'lajur_pilot_b')


def inputs(env):
    config = database(env)
    if config.nama != PILOT_DATABASE or config.pengguna in ROLES:
        raise ValueError('Target pilot tidak sesuai.')
    names = ('LAJUR_PILOT_IDENTITY_PASSWORD', 'LAJUR_PILOT_A_ROLE_PASSWORD',
             'LAJUR_PILOT_B_ROLE_PASSWORD', 'LAJUR_PILOT_A_LOGIN_PASSWORD',
             'LAJUR_PILOT_B_LOGIN_PASSWORD')
    values = [env.get(name, '') for name in names]
    if any(not 16 <= len(value) <= 256 or any(c in value for c in '\x00\r\n') for value in values):
        raise ValueError('Rahasia pilot belum lengkap.')
    if len(set(values)) != len(values):
        raise ValueError('Rahasia pilot harus berbeda.')
    return config, values


def install(connection, passwords, first, second, third, *, local_socket=False):
    if not local_socket and not connection.pgconn.ssl_in_use:
        raise ValueError('TLS belum siap.')
    if len(passwords) != 5 or len(set(passwords)) != 5:
        raise ValueError('Rahasia pilot belum lengkap.')
    with connection.transaction():
        connection.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (714602983770,))
        scope = connection.execute("SELECT current_database(), current_setting('server_version_num'), rolsuper FROM pg_catalog.pg_roles WHERE rolname=session_user").fetchone()
        if scope != (PILOT_DATABASE, '180007', True):
            raise ValueError('Target pilot tidak sesuai.')
        occupied = connection.execute("""SELECT
          EXISTS (SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='lajur'),
          EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=ANY(%s)),
          EXISTS (SELECT 1 FROM pg_catalog.pg_namespace n WHERE n.nspname NOT IN ('public','information_schema') AND n.nspname NOT LIKE 'pg\_%' ESCAPE '\\'),
          EXISTS (SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')),
          EXISTS (SELECT 1 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'),
          EXISTS (SELECT 1 FROM pg_catalog.pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid())
        """, (list(ROLES),)).fetchone()
        if occupied != (False, False, False, False, False, False):
            raise ValueError('Target pilot tidak kosong.')
        # Only this administrative transaction suppresses SQL statement
        # logging so that password verifiers cannot appear in server logs.
        # Settings automatically revert on commit or rollback; errors are
        # surfaced to the operator through a fixed, nonsecret message.
        connection.execute("SET LOCAL log_statement = 'none'")
        connection.execute("SET LOCAL log_min_error_statement = 'fatal'")
        connection.execute('REVOKE ALL ON DATABASE postgres FROM PUBLIC')
        connection.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
        connection.execute('CREATE ROLE lajur_pilot_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        for role, password in zip(ROLES[1:], passwords[:3], strict=True):
            verifier = connection.pgconn.encrypt_password(password.encode(), role.encode(), b'scram-sha-256').decode('ascii')
            connection.execute(sql.SQL('CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {}').format(sql.Identifier(role), sql.Literal(verifier)))
        connection.execute('GRANT CONNECT ON DATABASE postgres TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT CREATE ON DATABASE postgres TO lajur_pilot_owner')
        connection.execute('SET LOCAL ROLE lajur_pilot_owner')
        terapkan(connection, first, second)
        terapkan_jurnal(connection, first, second, third)
        assert terapkan_jurnal(connection, first, second, third) is False
        a, b, ca, cb = (uuid4() for _ in range(4))
        connection.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)', (ca,'Perusahaan Contoh A',cb,'Perusahaan Contoh B'))
        connection.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s)', (a,'admin-a@contoh.invalid',sandi.buat(passwords[3]),b,'admin-b@contoh.invalid',sandi.buat(passwords[4])))
        connection.execute('INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true),(%s,%s,%s,true)', (a,ca,'admin',b,cb,'admin'))
        for role, actor, company in (('lajur_pilot_a',a,ca),('lajur_pilot_b',b,cb)):
            connection.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s', (actor,company,role))
        connection.execute('GRANT USAGE ON SCHEMA lajur TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT SELECT ON lajur.draf,lajur.rekening,lajur.jurnal,lajur.baris_jurnal TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT EXECUTE ON FUNCTION lajur.posting_draf(uuid,integer,date,uuid), lajur.buat_rekening(text,text,text,text,text), lajur.ubah_rekening(text,text,text,text,text,boolean), lajur.siapkan_akun_awal() TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT INSERT ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada) ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT SELECT ON lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_pilot_identity')
        connection.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON lajur.sesi,lajur.percobaan_login TO lajur_pilot_identity')
        connection.execute('RESET ROLE')
        connection.execute('REVOKE CREATE ON DATABASE postgres FROM lajur_pilot_owner')
        connection.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir) VALUES (%s,%s,%s,%s),(%s,%s,%s,%s)',
                           (uuid4(),ca,'2026-01-01','2026-12-31',uuid4(),cb,'2026-01-01','2026-12-31'))
        # Accounts are initialized explicitly by each tenant through the web UI.


PROJECT = '5518c07b-e1c9-4876-ae5c-89ac304ca476'
ENVIRONMENT = 'd88245f4-e0cc-4040-83ea-4ea6406ff50b'
SERVICE = '83038144-9a2f-47f7-9644-7346cea62ea6'
MOUNT = '/var/lib/postgresql'
PGDATA = '/var/lib/postgresql/18/docker'
SOCKET = '/var/run/postgresql'


def socket_inputs(env):
    """Check deployment scope; volume UUID still requires Railway readback."""
    required = {'RAILWAY_PROJECT_ID': PROJECT, 'RAILWAY_ENVIRONMENT_ID': ENVIRONMENT,
                'RAILWAY_SERVICE_ID': SERVICE, 'RAILWAY_VOLUME_MOUNT_PATH': MOUNT,
                'RAILWAY_VOLUME_NAME': 'lajur-postgres-beta-volume',
                'LAJUR_PILOT_ACTION': 'install-synthetic'}
    if any(env.get(key) != value for key, value in required.items()):
        raise ValueError('Scope Railway pilot tidak sesuai.')
    if not env.get('RAILWAY_DEPLOYMENT_ID'):
        raise ValueError('Deployment pilot tidak tersedia.')
    names = ('LAJUR_PILOT_IDENTITY_PASSWORD', 'LAJUR_PILOT_A_ROLE_PASSWORD',
             'LAJUR_PILOT_B_ROLE_PASSWORD', 'LAJUR_PILOT_A_LOGIN_PASSWORD',
             'LAJUR_PILOT_B_LOGIN_PASSWORD')
    values = [env.get(name, '') for name in names]
    if any(not 16 <= len(value) <= 256 or any(c in value for c in '\x00\r\n') for value in values) or len(set(values)) != 5:
        raise ValueError('Rahasia pilot belum lengkap.')
    return values


def verify_socket(connection, expected_database):
    """All scope checks occur on the same administrative socket connection."""
    row = connection.execute("""SELECT current_database(),session_user,
        current_setting('server_version_num'),current_setting('data_directory'),
        current_setting('listen_addresses'),inet_server_addr() IS NULL,
        r.rolsuper FROM pg_catalog.pg_roles r WHERE r.rolname=session_user""").fetchone()
    if row != (expected_database, 'postgres', '180007', PGDATA, '', True, True):
        raise ValueError('Socket atau cluster pilot tidak sesuai.')


def main():
    passwords = socket_inputs(dict(os.environ))
    path = Path('/app/migrations')
    # The coordinator must read back the target service and volume UUID before
    # this action. Railway exposes mount path/name, not volume UUID, to a pod.
    with psycopg.connect(host=SOCKET, port=5432, dbname='postgres', user='postgres', autocommit=True) as admin:
        verify_socket(admin, 'postgres')
        got = admin.execute('SELECT pg_catalog.pg_try_advisory_lock(%s)', (714602983769,)).fetchone()
        if got != (True,): raise ValueError('Pemasangan sedang berjalan.')
        databases = admin.execute('SELECT datname FROM pg_catalog.pg_database ORDER BY datname').fetchall()
        if set(databases) != {('postgres',), ('template0',), ('template1',)}:
            raise ValueError('Cluster pilot tidak sesuai.')
        verify_socket(admin, 'postgres')
        install(admin, passwords, (path/'0001_draf.sql').read_bytes(),
                (path/'0002_sesi_rekening.sql').read_bytes(),
                (path/'0003_jurnal.sql').read_bytes(), local_socket=True)
    print('Pilot sintetis terpasang.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Pemasangan pilot ditahan; periksa target dan konfigurasi.') from None
