"""Restore disposable fixture bytes to a second private PostgreSQL cluster."""
import hashlib
import os
from pathlib import Path
import subprocess
import psycopg
from psycopg import sql

BIN = Path('/usr/lib/postgresql/18/bin')
ROLES = ('lajur_fixture_migrator','fixture_identity_web','lajur_fixture_a','lajur_fixture_b',
         'lajur_fixture_read_a','lajur_fixture_read_b','lajur_report_resolver','lajur_draft_auditor','lajur_draft_fence_owner')


def command(root, *args, password=None):
    env = {'PATH':str(BIN)+':/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8','PGCONNECT_TIMEOUT':'3'}
    if password is not None:
        env['PGPASSWORD']=password
    subprocess.run(args, env=env, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)


def restore(base, source_socket, route_ids, admin_password, actor_passwords, actor_ids, company_ids):
    draft_id=route_ids['draft_id']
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
        (dest/'pg_hba.conf').write_text('local all all scram-sha-256\nhostssl all lajur_fixture_admin 127.0.0.1/32 reject\nhostssl all all 127.0.0.1/32 scram-sha-256\n')
        command(base, str(BIN/'pg_ctl'), '-D', str(dest), '-w', 'start', '-o',
                '-h 127.0.0.1 -k '+str(sock)+' -p 55433 -c ssl=on -c ssl_cert_file='+str(base/'server.crt')+' -c ssl_key_file='+str(base/'server.key'))
        started = True
        with psycopg.connect(host=str(sock),port=55433,dbname='postgres',user='lajur_fixture_admin',password=admin_password,autocommit=True) as conn:
            row=conn.execute("SELECT inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()
            if row != (True,'127.0.0.1',str(dest),'180007'):
                raise RuntimeError('restore target unavailable')
            for role in ROLES:
                mode = 'NOLOGIN' if role in ('lajur_fixture_migrator','lajur_report_resolver','lajur_draft_auditor','lajur_draft_fence_owner') else 'LOGIN'
                conn.execute(sql.SQL('CREATE ROLE {} '+mode+' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(role)))
                if role=='fixture_identity_web':
                    conn.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(actor_passwords['identity'])))
                if role in ('lajur_fixture_a','lajur_fixture_b','lajur_fixture_read_a','lajur_fixture_read_b'):
                    password_key=('read_' if '_read_' in role else '')+role[-1]
                    conn.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(actor_passwords[password_key])))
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
        from qa.fixture_reader_checks import check_readers
        with psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user='lajur_fixture_read_a',password=actor_passwords['read_a'],autocommit=True) as ra, psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user='lajur_fixture_read_b',password=actor_passwords['read_b'],autocommit=True) as rb:
            check_readers(ra,rb,company_ids['a'],company_ids['b'])
        print('PASS restored reader cross-tenant RLS and direct write denial',flush=True)
        from hosted_profile.trial_balance_core import _trial_balance_for_verified_reader
        for suffix,amount in (('a',125000),('b',250000)):
            role='lajur_fixture_read_'+suffix
            with psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user=role,password=actor_passwords['read_'+suffix],autocommit=True) as reader:
                company=reader.execute('SELECT lajur_private.current_company()::text').fetchone()[0]
                report=_trial_balance_for_verified_reader(reader,company,'2026-01-01','2026-01-31')
                if next(x for x in report if x['code']=='501')['debit']!=amount:
                    raise RuntimeError('restored report unavailable')
                try:
                    reader.execute("INSERT INTO ledger.journal_entries(company_id,id,effective_date,state) VALUES (%s,%s,%s,%s)",(company,'forbidden','2026-01-01','draft'))
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise RuntimeError('reader write unexpectedly allowed')
        with psycopg.connect(host=str(sock),port=55433,dbname='lajur_draft_fixture',user='lajur_fixture_admin',password=admin_password,autocommit=True) as restored_admin:
            from qa.route_pg_fixture import run as run_restored_routes
            result=run_restored_routes(base,base/'ca.crt',actor_ids,company_ids,actor_passwords,restored_admin,port=55433,reopen=route_ids)
            if result!=route_ids:raise RuntimeError('restored route unavailable')
        print('PASS synthetic restored TLS WSGI login, reopen and tenant report',flush=True)
        print('PASS synthetic archive restored with tenant reports and reader write denied', flush=True)
        print('PASS synthetic archive restored to second cluster with draft and audit', flush=True)
    finally:
        if started:
            command(base, str(BIN/'pg_ctl'), '-D', str(dest), '-m', 'fast', '-w', 'stop')
