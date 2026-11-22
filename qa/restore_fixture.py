"""Private build-only logical backup/restore; never accepts a target argument."""
import os
import re
import subprocess
from pathlib import Path
import psycopg

ROOT=Path('/tmp/lajur-pg-fixture')
SOURCE=str(ROOT/'socket')
TARGET=str(ROOT/'restore-socket')
DATA=str(ROOT/'restore-data')
ARCHIVE=str(ROOT/'restore.dump')
DB='lajur_draft_fixture'
ADMIN='lajur_fixture_admin'
ROLES=('lajur_fixture_migrator','lajur_fixture_runtime','lajur_fixture_a','lajur_fixture_b',
       'lajur_fixture_marker_owner','lajur_draft_auditor','lajur_draft_fence_owner')
PG_BIN=Path('/usr/lib/postgresql/18/bin')
TOOLS=frozenset({'initdb','pg_ctl','pg_dump','pg_restore'})
ENV={'PATH':'/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
     'HOME':str(ROOT),'LANG':'C.UTF-8','PGCONNECT_TIMEOUT':'3'}

def check_binaries():
    for name in sorted(TOOLS):
        path=PG_BIN/name
        if not path.is_file() or not os.access(path,os.X_OK):raise RuntimeError('restore binary unavailable')
        result=subprocess.run([str(path),'--version'],env=ENV,check=True,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=10)
        if not re.search(r'\(PostgreSQL\) 18\.7(?:\s|$)',result.stdout):
            raise RuntimeError('restore binary version unavailable')


def command(args):
    if not args or args[0] not in TOOLS:raise RuntimeError('restore command unavailable')
    subprocess.run([str(PG_BIN/args[0]),*args[1:]],env=ENV,check=True,stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)

def run(recheck):
    if (ROOT.resolve()!=ROOT or (ROOT/'fixture-marker').read_bytes()!=b'lajur-draft-build-fixture-v1\n'
        or any(Path(p).exists() or Path(p).is_symlink() for p in (TARGET,DATA,ARCHIVE))):
        raise RuntimeError('restore fixture unavailable')
    check_binaries()
    with psycopg.connect(host=SOURCE,port=55432,dbname=DB,user=ADMIN,autocommit=True,connect_timeout=3) as source:
        if source.execute("SELECT current_database(),inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()!=(DB,True,'',str(ROOT/'data'),'180007'):
            raise RuntimeError('restore source unavailable')
        before=source.execute('SELECT (SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft),(SELECT count(*) FROM lajur_identity.django_runtime_auditevent)').fetchone()
    Path(TARGET).mkdir(mode=0o700)
    started=False
    try:
        command(['initdb','--username='+ADMIN,'--auth=trust','--no-sync','-D',DATA])
        command(['pg_ctl','-D',DATA,'-o','-c listen_addresses= -c unix_socket_directories='+TARGET+' -c port=55433','-w','start'])
        started=True
        with psycopg.connect(host=TARGET,port=55433,dbname='postgres',user=ADMIN,autocommit=True,connect_timeout=3) as dest:
            if dest.execute("SELECT inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()!=(True,'',DATA,'180007'):
                raise RuntimeError('restore target unavailable')
            for role in ROLES:
                login='NOLOGIN' if role in ROLES[4:] else 'LOGIN'
                dest.execute('CREATE ROLE '+role+' '+login+' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
            dest.execute('CREATE DATABASE lajur_draft_fixture OWNER lajur_fixture_migrator')
            dest.execute('REVOKE ALL ON DATABASE lajur_draft_fixture FROM PUBLIC')
            dest.execute('GRANT CONNECT ON DATABASE lajur_draft_fixture TO lajur_fixture_runtime,lajur_fixture_a,lajur_fixture_b')
        command(['pg_dump','--format=custom','--host='+SOURCE,'--port=55432','--username='+ADMIN,'--file='+ARCHIVE,DB])
        command(['pg_restore','--exit-on-error','--host='+TARGET,'--port=55433','--username='+ADMIN,'--dbname='+DB,ARCHIVE])
        with psycopg.connect(host=TARGET,port=55433,dbname=DB,user=ADMIN,autocommit=True,connect_timeout=3) as dest:
            # A fresh cluster has different role OIDs; rebind only fixture registry.
            dest.execute('UPDATE lajur_private.principal_registry b SET principal_oid=r.oid FROM pg_catalog.pg_roles r WHERE r.rolname=b.principal')
            after=dest.execute('SELECT (SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft),(SELECT count(*) FROM lajur_identity.django_runtime_auditevent)').fetchone()
            if before!=after:raise RuntimeError('restored fixture mismatch')
        recheck(TARGET,55433)
        print('PASS: synthetic socket-only backup, second-cluster restore and tenant recheck')
    finally:
        if started:
            command(['pg_ctl','-D',DATA,'-m','fast','-w','stop'])
