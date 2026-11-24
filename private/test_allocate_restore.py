"""Restore only the synthetic build cluster to a second disposable cluster."""
import os
import subprocess
from pathlib import Path
from psycopg import sql
import psycopg
import allocate_qa as a

BIN=Path('/usr/lib/postgresql/18/bin')
TOOLS=frozenset({'initdb','pg_ctl','pg_dump','pg_restore'})

def _run(root,args):
    if not args or args[0] not in TOOLS:raise RuntimeError('fixture command unavailable')
    env={'PATH':'/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8','PGCONNECT_TIMEOUT':'3'}
    subprocess.run([str(BIN/args[0]),*args[1:]],env=env,check=True,stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)

def exercise_restore(root,registry):
    # root was verified by test_allocate_pg against a fresh socket-only cluster.
    source=str(root);dest=root/'restore-socket';data=root/'restore-data';dump=root/'restore.dump'
    if any(p.exists() or p.is_symlink() for p in (dest,data,dump)):raise RuntimeError('fixture restore unavailable')
    def connect(host,port,db,user='postgres'):
        return psycopg.connect(host=str(host),port=port,dbname=db,user=user,autocommit=True,connect_timeout=3)
    with connect(source,5432,a.DATABASE) as db:
        snapshot=db.execute("SELECT (SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft),(SELECT count(*) FROM lajur_identity.django_runtime_auditevent),(SELECT pg_catalog.to_regclass('ledger.journal_entries') IS NULL)").fetchone()
    dest.mkdir(mode=0o700);started=False
    try:
        _run(root,['initdb','--username=postgres','--auth=trust','--no-sync','-D',str(data)])
        _run(root,['pg_ctl','-D',str(data),'-o','-c listen_addresses= -c unix_socket_directories='+str(dest)+' -c port=55433','-w','start']);started=True
        with connect(dest,55433,'postgres') as admin:
            actual=admin.execute("SELECT inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()
            if actual!=(True,'',str(data),'180007'):raise RuntimeError('fixture restore target unavailable')
            # This ACL change is restricted to the disposable restore cluster.
            admin.execute('REVOKE CONNECT ON DATABASE postgres FROM PUBLIC')
            admin.execute('REVOKE CONNECT ON DATABASE template1 FROM PUBLIC')
            for name,login in a._specs(registry):
                admin.execute(sql.SQL('CREATE ROLE {} {} NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(name),sql.SQL('LOGIN' if login else 'NOLOGIN')))
                admin.execute(sql.SQL('COMMENT ON ROLE {} IS {}').format(sql.Identifier(name),sql.Literal(a._role_marker(registry,name))))
            admin.execute(sql.SQL('CREATE DATABASE {} OWNER {} TEMPLATE template0').format(sql.Identifier(a.DATABASE),sql.Identifier(a.MIGRATOR)))
            admin.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(a.DATABASE)))
            for name,login in a._specs(registry):
                if login:admin.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(a.DATABASE),sql.Identifier(name)))
            a._external_connect_denied(admin,a._specs(registry),roles_exist=True)
            for name,login in a._specs(registry):
                if not login:continue
                if admin.execute('SELECT pg_catalog.has_database_privilege(%s,%s,\'CONNECT\')',(name,a.DATABASE)).fetchone()!=(True,):
                    raise AssertionError('restored fixture pilot CONNECT missing')
                for database in ('postgres','template1'):
                    if admin.execute('SELECT pg_catalog.has_database_privilege(%s,%s,\'CONNECT\')',(name,database)).fetchone()!=(False,):
                        raise AssertionError('restored fixture role has unrelated database CONNECT')
        _run(root,['pg_dump','--format=custom','--host='+source,'--port=5432','--username=postgres','--file='+str(dump),a.DATABASE])
        _run(root,['pg_restore','--exit-on-error','--host='+str(dest),'--port=55433','--username=postgres','--dbname='+a.DATABASE,str(dump)])
        with connect(dest,55433,a.DATABASE) as db:
            with db.transaction():
                rows=db.execute('SELECT principal::text,actor_id::text,company_id::text FROM lajur_private.principal_registry ORDER BY principal').fetchall()
                db.execute('DELETE FROM lajur_private.principal_registry')
                for role,actor,company in rows:
                    db.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',(actor,company,role))
            a._verify_initialized(db,registry)
            import hashlib
            import install_draft_authority as authority
            bundle=hashlib.sha256(b''.join(x.encode('utf-8') for x in authority._sql_files())).hexdigest()
            authority._verify(db,registry,bundle)
            restored=db.execute("SELECT (SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft),(SELECT count(*) FROM lajur_identity.django_runtime_auditevent),(SELECT pg_catalog.to_regclass('ledger.journal_entries') IS NULL)").fetchone()
            if restored!=snapshot:raise AssertionError('fixture restore mismatch')
        from django.db import connection,connections,transaction
        from django.contrib.auth import authenticate
        connection.close();connections['default'].settings_dict.update(HOST=str(dest),PORT='55433',USER='lajur_identity_web')
        try:
            with transaction.atomic():
                person=authenticate(email='owner-a@fixture.invalid',password='fixture-password-A')
                if person is None or str(person.pk)!=registry.bindings[0].actor:raise AssertionError('fixture restored login failed')
                viewer=authenticate(email='viewer@fixture.invalid',password='fixture-password-V')
                if viewer is None:raise AssertionError('fixture restored viewer login failed')
                with connection.cursor() as cur:
                    cur.execute("SELECT pg_catalog.has_table_privilege(current_user,'lajur_identity.django_runtime_manualjournaldraft','SELECT,INSERT,UPDATE,DELETE')")
                    if cur.fetchone()!=(False,):raise AssertionError('fixture restored shared identity can access drafts')
        finally:
            connection.close();connections['default'].settings_dict.update(HOST=str(root),PORT='5432',USER=a.MIGRATOR)
        for index,b in enumerate(registry.bindings):
            with connect(dest,55433,a.DATABASE,b.role) as actor:
                visible=actor.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft').fetchone()[0]
                if visible!=(1 if index==0 else 0):raise AssertionError('fixture restored tenant scope failed')
        print('PASS: synthetic backup, second-cluster restore, authentication and tenant isolation')
    finally:
        if started:_run(root,['pg_ctl','-D',str(data),'-m','fast','-w','stop'])
