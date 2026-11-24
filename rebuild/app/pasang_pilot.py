"""Install synthetic pilot into a separately provisioned empty database.

Operator must independently verify the Railway service, deployment and volume
before running this command. This module does not attest Railway metadata.
Never run it from the web process or against an existing application database.
"""
import os
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql

from . import sandi
from .konfigurasi import database
from .migrasi import terapkan

PILOT_DATABASE = 'lajur_beta_pilot'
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


def install(connection, passwords, first, second):
    if not connection.pgconn.ssl_in_use:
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
        connection.execute('REVOKE ALL ON DATABASE lajur_beta_pilot FROM PUBLIC')
        connection.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
        connection.execute('CREATE ROLE lajur_pilot_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        for role, password in zip(ROLES[1:], passwords[:3], strict=True):
            connection.execute(sql.SQL('CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {}').format(sql.Identifier(role), sql.Literal(password)))
        connection.execute('GRANT CONNECT ON DATABASE lajur_beta_pilot TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT CREATE ON DATABASE lajur_beta_pilot TO lajur_pilot_owner')
        connection.execute('SET LOCAL ROLE lajur_pilot_owner')
        terapkan(connection, first, second)
        a, b, ca, cb = (uuid4() for _ in range(4))
        connection.execute('INSERT INTO lajur.perusahaan(id,nama) VALUES (%s,%s),(%s,%s)', (ca,'Perusahaan Contoh A',cb,'Perusahaan Contoh B'))
        connection.execute('INSERT INTO lajur.pengguna(id,email,sandi_hash) VALUES (%s,%s,%s),(%s,%s,%s)', (a,'admin-a@contoh.invalid',sandi.buat(passwords[3]),b,'admin-b@contoh.invalid',sandi.buat(passwords[4])))
        connection.execute('INSERT INTO lajur.keanggotaan VALUES (%s,%s,%s,true),(%s,%s,%s,true)', (a,ca,'admin',b,cb,'admin'))
        for role, actor, company in (('lajur_pilot_a',a,ca),('lajur_pilot_b',b,cb)):
            connection.execute('INSERT INTO lajur.prinsipal SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s', (actor,company,role))
        connection.execute('GRANT USAGE ON SCHEMA lajur TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT EXECUTE ON FUNCTION lajur.konteks() TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT SELECT ON lajur.draf,lajur.rekening TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT INSERT ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT UPDATE(keterangan,baris,diarsipkan_pada) ON lajur.draf TO lajur_pilot_a,lajur_pilot_b')
        connection.execute('GRANT SELECT ON lajur.pengguna,lajur.perusahaan,lajur.keanggotaan,lajur.prinsipal TO lajur_pilot_identity')
        connection.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON lajur.sesi,lajur.percobaan_login TO lajur_pilot_identity')
        connection.execute('RESET ROLE')
        connection.execute('REVOKE CREATE ON DATABASE lajur_beta_pilot FROM lajur_pilot_owner')
        connection.execute('INSERT INTO lajur.rekening(perusahaan_id,kode,nama) VALUES (%s,%s,%s),(%s,%s,%s),(%s,%s,%s),(%s,%s,%s)', (ca,'100','Kas',ca,'500','Beban',cb,'100','Kas',cb,'500','Beban'))


def main():
    # There is not yet an independently verified binding from the Railway
    # deployment and volume to this connection. Caller-provided environment
    # values cannot establish that binding, so the executable stays closed.
    raise SystemExit('Pemasangan ditahan: identitas target belum diverifikasi.')


def _unavailable_until_target_binding_exists():
    config, passwords = inputs(dict(os.environ))
    path = Path('/app/migrations')
    with psycopg.connect(host=config.host, dbname=config.nama, user=config.pengguna,
                         password=config.sandi, sslmode='verify-full', sslrootcert=config.ca,
                         connect_timeout=3) as connection:
        install(connection, passwords, (path/'0001_draf.sql').read_bytes(), (path/'0002_sesi_rekening.sql').read_bytes())
    print('Pilot sintetis terpasang.', flush=True)


if __name__ == '__main__':
    main()
