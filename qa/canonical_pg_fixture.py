"""Disposable PostgreSQL 18.7 proof of the exact 0.27 schema/writer.

NOT a hosted installer, not an authority or production migration, and not a
proof of tenant-bound reader access. The canonical 0.27 writer uses a
bootstrap connection to bind each backend. This is permitted only inside the
new synthetic cluster in this fixture; web must never receive that role.
"""
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import tempfile
from uuid import uuid4

if os.geteuid()==0 or any(k.startswith(('PG','LAJUR_')) or k=='DATABASE_URL' for k in os.environ):
    raise SystemExit('fixture requires nonroot and clean environment')
BIN=Path('/usr/lib/postgresql/18/bin')

def command(*args):
    subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,
                   env={'PATH':str(BIN)+':/usr/bin:/bin','HOME':'/tmp','LANG':'C','LC_ALL':'C'})

def interrupted(_signal,_frame):
    raise SystemExit('fixture interrupted')

signal.signal(signal.SIGTERM,interrupted)
with tempfile.TemporaryDirectory(prefix='lajur-canonical-fixture-',dir='/tmp') as temporary:
    root=Path(temporary).resolve(strict=True)
    if root.parent!=Path('/tmp').resolve() or not root.name.startswith('lajur-canonical-fixture-'):
        raise SystemExit('fixture scope unavailable')
    data=root/'pg';sock=root/'socket';sock.mkdir(mode=0o700)
    for name in ('initdb','pg_ctl','postgres'):
        binary=BIN/name
        if not binary.is_file() or not os.access(binary,os.X_OK):raise SystemExit('fixture binary unavailable')
    version=subprocess.run([str(BIN/'postgres'),'--version'],capture_output=True,text=True,check=True,timeout=5).stdout.strip()
    if not re.fullmatch(r'postgres \(PostgreSQL\) 18\.7(?: .*)?',version):
        raise SystemExit('fixture PostgreSQL version unavailable')
    command(str(BIN/'initdb'),'-D',str(data),'--username=lajur_bootstrap','--auth-local=trust','--auth-host=reject','--no-locale','--encoding=UTF8')
    started=False; start_attempted=False
    try:
        start_attempted=True
        command(str(BIN/'pg_ctl'),'-D',str(data),'-w','start','-o','-c listen_addresses= -k '+str(sock)+' -p 55434')
        started=True
        import psycopg
        config={'format':'lajur-postgres-runtime-v1','host':str(sock),'port':55434,'dbname':'lajur_canonical_fixture'}
        with psycopg.connect(host=str(sock),port=55434,dbname='postgres',user='lajur_bootstrap',autocommit=True) as admin:
            row=admin.execute("SELECT session_user,current_database(),inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('data_directory'),current_setting('server_version_num')").fetchone()
            if row!=('lajur_bootstrap','postgres',True,'',str(data),'180007'):
                raise ValueError('fixture scope unavailable')
            names={r[0] for r in admin.execute('SELECT datname FROM pg_catalog.pg_database').fetchall()}
            if names!={'postgres','template0','template1'}:raise ValueError('fixture cluster not fresh')
            admin.execute('REVOKE CONNECT ON DATABASE postgres FROM PUBLIC')
            admin.execute('REVOKE CONNECT ON DATABASE template1 FROM PUBLIC')
            admin.execute('CREATE DATABASE lajur_canonical_fixture')
            admin.execute('REVOKE ALL ON DATABASE lajur_canonical_fixture FROM PUBLIC')
        with psycopg.connect(host=str(sock),port=55434,dbname='lajur_canonical_fixture',user='lajur_bootstrap',autocommit=True) as admin:
            if admin.execute("SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'").fetchone()!=(0,):
                raise ValueError('fixture database not empty')
        from lajur import postgres_store as store
        print('STAGE canonical_migrations_start',flush=True)
        result=store.install_schema(config)  # Exact 0.27 installer, isolated fixture only.
        if not result.get('tables') or not result.get('ported_triggers'):raise ValueError('canonical schema unavailable')
        with psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='lajur_bootstrap',autocommit=True) as admin:
            admin.execute('GRANT CONNECT ON DATABASE lajur_canonical_fixture TO lajur_ledger_app')
        specs,_,_=store.schema_snapshot()
        with psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='lajur_bootstrap',autocommit=True) as admin:
            for table in ('accounts','journal_entries','journal_lines'):
                rows=admin.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='ledger' AND table_name=%s",(table,)).fetchall()
                expected={column['name'] for column in specs[table].columns}|{'company_id','_lajur_rowid'}
                if {row[0] for row in rows}!=expected:raise ValueError('canonical columns unavailable')
                flags=admin.execute("SELECT c.relrowsecurity,c.relforcerowsecurity FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='ledger' AND c.relname=%s",(table,)).fetchone()
                if flags!=(True,True):raise ValueError('canonical row scope unavailable')
            missing_actor=admin.execute("SELECT pg_catalog.to_regprocedure('lajur_private.current_actor()'),pg_catalog.to_regprocedure('lajur_private.current_company()')").fetchone()
            if missing_actor!=(None,None):raise ValueError('unexpected actor contract')
        print('STAGE canonical_schema_verified',flush=True)
        config_path=root/'postgres-runtime.json';config_path.write_text(json.dumps(config));config_path.chmod(0o600)
        company_ids=[str(uuid4()),str(uuid4())]
        connections=[]
        try:
            for company in company_ids:
                conn=store.connect_company(company,root);connections.append(conn)
                conn.execute("INSERT INTO company(id,name,currency,inventory_method,created_at) VALUES(1,?,'IDR','AVERAGING','2026-01-01')",('Contoh',))
                conn.execute("INSERT INTO users(id,email,name,password_hash,role,active,created_at) VALUES('actor','fixture@example.invalid','Contoh','unused','owner',1,'2026-01-01')")
                conn.execute("INSERT INTO accounts(id,code,name,kind,created_at) VALUES('cash','100','Kas Contoh','asset','2026-01-01')")
                conn.execute("INSERT INTO accounts(id,code,name,kind,created_at) VALUES('expense','500','Beban Contoh','expense','2026-01-01')")
            from lajur import accounting
            start,end='2026-01-01','2026-01-31'
            before=[accounting.trial_balance(conn,start,end) for conn in connections]
            # A genuine Django draft model, installed from the e8 QA migrations.
            # Fixture bootstrap is isolated here; this is not a hosted login test.
            with psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='lajur_bootstrap',autocommit=True) as admin:
                admin.execute('CREATE SCHEMA lajur_identity')
            from django.conf import settings
            settings.configure(SECRET_KEY='synthetic-fixture-only',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime.apps.RuntimeConfig'],AUTH_USER_MODEL='django_runtime.User',USE_TZ=True,DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','HOST':str(sock),'PORT':'55434','NAME':config['dbname'],'USER':'lajur_bootstrap','OPTIONS':{'options':'-c search_path=lajur_identity,pg_catalog'}}})
            import django;django.setup()
            from django.core.management import call_command
            call_command('migrate',verbosity=0,interactive=False)
            from django_runtime.models import User,Company,CompanyRole,Membership,HostedAdminAdmission,ManualJournalDraft
            fixture_users=[];fixture_companies=[];fixture_roles=[]
            for identity in company_ids:
                user=User.objects.create_user(email=identity+'@fixture.invalid',password=None,name='Contoh')
                company=Company.objects.create(id=identity,name='Contoh',storage_key='fixture-'+identity,storage_backend='postgresql')
                role=CompanyRole.objects.create(company=company,name='owner',base_role='owner',permissions={'read':['accounting'],'write':['accounting']})
                member=Membership.objects.create(user=user,company=company,role=role)
                HostedAdminAdmission.objects.create(membership=member,active=True)
                ManualJournalDraft.objects.create(company=company,created_by=user,date_text=start,description='Draf sintetis',lines=[])
                fixture_users.append(user);fixture_companies.append(company);fixture_roles.append(role)
            # Same actor is a member of both companies, enabling a real session-switch oracle.
            member_ab=Membership.objects.create(user=fixture_users[0],company=fixture_companies[1],role=fixture_roles[1])
            HostedAdminAdmission.objects.create(membership=member_ab,active=True)
            viewer=User.objects.create_user(email='viewer@fixture.invalid',password=None,name='Viewer Contoh')
            viewer_role=CompanyRole.objects.create(company=fixture_companies[0],name='viewer',base_role='viewer',permissions={'read':['accounting']})
            Membership.objects.create(user=viewer,company=fixture_companies[0],role=viewer_role)
            if [accounting.trial_balance(conn,start,end) for conn in connections]!=before:
                raise AssertionError('nonposting draft changed canonical ledger')
            print('PASS canonical schema installed; synthetic staff drafts did not affect ledger',flush=True)
            for suffix,conn,amount in zip(('a','b'),connections,('125000','250000')):
                actor=conn.execute("SELECT * FROM users WHERE id='actor'").fetchone()
                payload={'date':'2026-01-02','description':'Sintetis','lines':[{'account_id':'expense','debit':amount,'credit':'0','description':'beban'},{'account_id':'cash','debit':'0','credit':amount,'description':'kas'}]}
                key='fixture_canonical_manual_'+suffix
                identity=accounting.create_manual(conn,actor,payload,key)
                if accounting.create_manual(conn,actor,payload,key)!=identity or conn.execute('SELECT count(*) FROM journal_entries').fetchone()[0]!=1:
                    raise AssertionError('canonical replay unavailable')
                rows=accounting.trial_balance(conn,start,end)
                expected=int(amount)*100
                if next(x for x in rows if x['code']=='500')['debit']!=expected:
                    raise AssertionError('canonical balance unavailable')
            if accounting.trial_balance(connections[0],start,end)==accounting.trial_balance(connections[1],start,end):
                raise AssertionError('tenant separation unavailable')
            print('PASS canonical writer, replay and distinct tenant balances',flush=True)
            from qa.canonical_reader_fixture import exercise_canonical_reader
            exercise_canonical_reader(root,sock,config,fixture_users,fixture_companies,viewer,company_ids)
            from qa.canonical_post_authority_fixture import exercise_post_authority
            exercise_post_authority(sock,config,fixture_users,fixture_companies,viewer)
            # Do not bypass missing actor/reader trust just to make a report pass.
            from hosted_profile.trial_balance_reader import _reader_guard
            try:_reader_guard(connections[0]._connection,'actor',company_ids[0],store.APP_ROLE)
            except ValueError:pass
            else:raise AssertionError('untrusted canonical reader unexpectedly accepted')
            print('PASS missing report trust rejects canonical writer',flush=True)
            from django.db import connections as django_connections
            django_connections.close_all()
        finally:
            for conn in connections:conn.close()
    finally:
        if started or (start_attempted and (data/'postmaster.pid').is_file()):
            command(str(BIN/'pg_ctl'),'-D',str(data),'-m','fast','-w','stop')
