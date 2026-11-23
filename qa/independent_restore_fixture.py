"""Restore disposable fixture bytes to a second private PostgreSQL cluster."""
import hashlib
import os
from pathlib import Path
import subprocess
import psycopg
from psycopg import sql

BIN = Path('/usr/lib/postgresql/18/bin')
ROLES = ('lajur_fixture_migrator','fixture_identity_web','lajur_fixture_a','lajur_fixture_b',
         'lajur_draft_auditor','lajur_draft_fence_owner')


def command(root, *args, password=None):
    env = {'PATH':str(BIN)+':/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8','PGCONNECT_TIMEOUT':'3'}
    if password is not None:
        env['PGPASSWORD']=password
    subprocess.run(args, env=env, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)


def restore(base, source_socket, draft_id, admin_password, actor_passwords):
    base = Path(base).resolve()
    if base.parent != Path('/tmp') or not base.name.startswith('hosted-login-fixture-'):
        raise RuntimeError('restore fixture unavailable')
    dest, sock, archive = base/'restore-data', base/'restore-socket', base/'fixture.dump'
    if any(p.exists() or p.is_symlink() for p in (dest,sock,archive)):
        raise RuntimeError('restore target unavailable')
    sock.mkdir(mode=0o700)
    command(base, str(BIN/'pg_dump'), '--format=custom', '--host='+str(source_socket), '--port=55432',
            '--username=lajur_fixture_admin', '--file='+str(archive), 'lajur_draft_fixture', password=admin_password)
    archive_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    started = False
    try:
        pwfile=base/'fixture-restore-init-secret'
        pwfile.write_text(admin_password+'\n'); pwfile.chmod(0o600)
        try:
            command(base, str(BIN/'initdb'), '--username=lajur_fixture_admin', '--pwfile='+str(pwfile),
                    '--auth=scram-sha-256', '--no-sync', '--no-locale', '--encoding=UTF8', '-D', str(dest))
        finally:
            pwfile.unlink(missing_ok=True)
        command(base, str(BIN/'pg_ctl'), '-D', str(dest), '-w', 'start', '-o',
                '-c listen_addresses= -k '+str(sock)+' -p 55433')
        started = True
        with psycopg.connect(host=str(sock),port=55433,dbname='postgres',user='lajur_fixture_admin',password=admin_password,autocommit=True) as conn:
            row=conn.execute("SELECT inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()
            if row != (True,'',str(dest),'180007'):
                raise RuntimeError('restore target unavailable')
            for role in ROLES:
                mode = 'NOLOGIN' if role in ROLES[-2:] else 'LOGIN'
                conn.execute(sql.SQL('CREATE ROLE {} '+mode+' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(role)))
                if role in ('lajur_fixture_a','lajur_fixture_b'):
                    conn.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(actor_passwords[role[-1]])))
            conn.execute('CREATE DATABASE lajur_draft_fixture OWNER lajur_fixture_migrator')
        command(base, str(BIN/'pg_restore'), '--exit-on-error','--host='+str(sock),'--port=55433',
                '--username=lajur_fixture_admin','--dbname=lajur_draft_fixture',str(archive),password=admin_password)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != archive_hash:
            raise RuntimeError('restore archive changed')
        with psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user='lajur_fixture_admin',password=admin_password,autocommit=True) as conn:
            conn.execute('UPDATE lajur_private.principal_registry b SET principal_oid=r.oid FROM pg_catalog.pg_roles r WHERE r.rolname=b.principal')
            if conn.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft_id,)).fetchone() != (1,):
                raise RuntimeError('restored fixture draft unavailable')
            if conn.execute("SELECT count(*) FROM lajur_identity.django_runtime_auditevent WHERE action='manual_draft.created' AND payload->>'draft_id'=%s",(str(draft_id),)).fetchone() != (1,):
                raise RuntimeError('restored fixture audit unavailable')
        for role, expected in (('lajur_fixture_a', 1), ('lajur_fixture_b', 0)):
            with psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user=role,password=actor_passwords[role[-1]],autocommit=True) as conn:
                if conn.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft_id,)).fetchone() != (expected,):
                    raise RuntimeError('restored tenant isolation unavailable')
        print('PASS synthetic archive restored to second cluster with draft and audit', flush=True)
    finally:
        if started:
            command(base, str(BIN/'pg_ctl'), '-D', str(dest), '-m', 'fast', '-w', 'stop')
