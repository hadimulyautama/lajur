"""Run only within the temporary socket-only build smoke cluster."""
import os
import re
import stat
import sys
from pathlib import Path
from types import SimpleNamespace
import psycopg
from unittest.mock import patch
from psycopg import sql
import allocate_qa as a
import disposable_target as disposable


def exercise_installed(root,registry,target,admin):
    # Fixture-only use of candidate SQL; signed hosted evidence is never mocked
    # into a hosted path. This cluster is a new build-owned Unix-socket target.
    from django.conf import settings
    settings.configure(SECRET_KEY='fixture-only',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime'],
      AUTH_USER_MODEL='django_runtime.User',AUTHENTICATION_BACKENDS=['django_runtime.auth.EmailBackend'],USE_TZ=True,
      DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',DATABASES={'default':{'ENGINE':'django.db.backends.postgresql',
      'NAME':a.DATABASE,'USER':a.MIGRATOR,'HOST':str(root),'PORT':'5432','OPTIONS':{'connect_timeout':3,'options':'-c search_path=lajur_identity,public'}}})
    import django;django.setup()
    from django.db import connection,connections,transaction
    from django.contrib.auth import authenticate
    from django_runtime.models import User,Company,CompanyRole,Membership,HostedAdminAdmission
    from psycopg.types.json import Jsonb
    import install_draft_migrations as migration
    import seed_demo_identity as seed
    migration.SOCKET=str(root);migration.PORT=5432
    nodes=migration.check_graph()
    migration._install_verified(registry,nodes);migration._install_verified(registry,nodes)
    import install_draft_authority as authority
    authority.SOCKET=str(root)
    sources=authority._sql_files()
    authority._install_verified(registry,admin,target,sources)
    authority._install_verified(registry,admin,target,sources)
    with target() as db:
        assert db.execute("SELECT pg_catalog.to_regclass('ledger.journal_entries') IS NULL").fetchone()==(True,)
    credentials={registry.bindings[0].actor:('owner-a@fixture.invalid','fixture-password-A'),
                 registry.bindings[1].actor:('owner-b@fixture.invalid','fixture-password-B')}
    seed._seed_verified(registry,credentials);seed._seed_verified(registry,credentials)
    assert (User.objects.count(),Company.objects.count(),Membership.objects.count(),HostedAdminAdmission.objects.count())==(2,2,2,2)
    viewer=User.objects.create_user(email='viewer@fixture.invalid',password='fixture-password-V',name='Viewer')
    viewer_role=CompanyRole.objects.create(company_id=registry.bindings[0].company,name='Viewer Fixture',base_role='viewer',permissions={'write':[]})
    Membership.objects.create(company_id=registry.bindings[0].company,user=viewer,role=viewer_role,active=True)
    # The real email backend uses the shared identity role and a real row lock.
    connection.close();connections['default'].settings_dict['USER']='lajur_identity_web'
    with transaction.atomic():
        person=authenticate(email='owner-a@fixture.invalid',password='fixture-password-A')
        assert person is not None and str(person.pk)==registry.bindings[0].actor
        person_b=authenticate(email='owner-b@fixture.invalid',password='fixture-password-B')
        assert person_b is not None and str(person_b.pk)==registry.bindings[1].actor and person_b.pk!=person.pk
        viewer_person=authenticate(email='viewer@fixture.invalid',password='fixture-password-V')
        assert viewer_person is not None and viewer_person.pk==viewer.pk
        with connection.cursor() as cur:
            cur.execute("SELECT pg_catalog.has_table_privilege(current_user,'lajur_identity.django_runtime_manualjournaldraft','SELECT,INSERT,UPDATE,DELETE')")
            assert cur.fetchone()==(False,)
    # The shared identity role serving Viewer has no direct draft write ACL.
    # A real PostgreSQL denial, not merely an empty list, is required.
    from django.db import DatabaseError
    with transaction.atomic():
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute('INSERT INTO lajur_identity.django_runtime_manualjournaldraft DEFAULT VALUES')
        except DatabaseError as exc:
            if not isinstance(exc.__cause__,psycopg.errors.InsufficientPrivilege):
                raise AssertionError('fixture shared identity denial was not ACL') from None
        else:raise AssertionError('fixture shared identity draft write allowed')
    connection.close();connections['default'].settings_dict['USER']=a.MIGRATOR
    draft='11111111-1111-4111-8111-111111111111';b=registry.bindings[0]
    for index,binding in enumerate(registry.bindings):
        other=registry.bindings[1-index]
        with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=binding.role,autocommit=True,connect_timeout=3) as actor:
            assert actor.execute('SELECT count(*) FROM ledger.accounts WHERE company_id=%s',(binding.company,)).fetchone()==(2,)
            assert actor.execute('SELECT count(*) FROM ledger.accounts WHERE company_id=%s',(other.company,)).fetchone()==(0,)
            try:actor.execute("UPDATE ledger.accounts SET name='forbidden' WHERE false")
            except psycopg.errors.InsufficientPrivilege:pass
            else:raise AssertionError('fixture account write unexpectedly allowed')
    with target() as db:
        before=db.execute("SELECT pg_catalog.to_regclass('ledger.journal_entries') IS NULL").fetchone()
    with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=b.role,autocommit=True,connect_timeout=3) as actor:
        with actor.transaction():
            fence=actor.execute('SELECT actor_id::text,company_id::text,allowed FROM lajur_identity.lock_draft_authority()').fetchall()
            assert fence==[(b.actor,b.company,True)]
            actor.execute("INSERT INTO lajur_identity.django_runtime_manualjournaldraft (id,company_id,created_by_id,date_text,description,lines,revision,updated_at,archived_at) VALUES(%s,%s,%s,'2026-01-01','Draf fixture',%s,1,now(),NULL)",
                (draft,b.company,b.actor,Jsonb([{'account_id':'cash','debit':12500000,'credit':0},{'account_id':'expense','debit':0,'credit':12500000}])))
            actor.execute("UPDATE lajur_identity.django_runtime_manualjournaldraft SET description='Draf diperbarui',revision=2,updated_at=now() WHERE id=%s",(draft,))
        assert not actor.execute("SELECT pg_catalog.has_table_privilege(current_user,'lajur_identity.django_runtime_auditevent','INSERT,UPDATE,DELETE')").fetchone()[0]
    # Reopen through a fresh connection with the same tenant-bound principal.
    with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=b.role,autocommit=True,connect_timeout=3) as reopened:
        row=reopened.execute('SELECT description,revision FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchone()
        if row!=('Draf diperbarui',2):raise AssertionError('fixture draft reopen failed')
    print('PASS synthetic draft reopened by authorized principal',flush=True)
    # Audit is part of the same transaction: fixture-only privilege removal
    # must make the proposed draft change roll back completely.
    with target() as db:
        db.execute('REVOKE INSERT (actor_id,company_id,action,payload,created_at) ON lajur_identity.django_runtime_auditevent FROM lajur_draft_auditor')
    try:
        with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=b.role,autocommit=True,connect_timeout=3) as actor:
            try:
                with actor.transaction():
                    assert actor.execute('SELECT allowed FROM lajur_identity.lock_draft_authority()').fetchall()==[(True,)]
                    actor.execute("UPDATE lajur_identity.django_runtime_manualjournaldraft SET description='must roll back',revision=3,updated_at=now() WHERE id=%s",(draft,))
            except psycopg.errors.InsufficientPrivilege:pass
            else:raise AssertionError('fixture audit failure was not enforced')
    finally:
        with target() as db:
            db.execute('GRANT INSERT (actor_id,company_id,action,payload,created_at) ON lajur_identity.django_runtime_auditevent TO lajur_draft_auditor')
    with target() as db:
        assert db.execute('SELECT revision FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchone()==(2,)
        assert db.execute("SELECT count(*) FROM lajur_identity.django_runtime_auditevent WHERE payload->>'draft_id'=%s",(draft,)).fetchone()==(2,)
    # Revoke admission via the authority writer path; direct actor SQL must fail.
    with target() as db:
        db.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=false WHERE membership_id IN (SELECT id FROM lajur_identity.django_runtime_membership WHERE user_id=%s)',(b.actor,))
    try:
        with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=b.role,autocommit=True,connect_timeout=3) as actor:
            try:
                with actor.transaction():
                    actor.execute("UPDATE lajur_identity.django_runtime_manualjournaldraft SET description='unauthorized',revision=3 WHERE id=%s",(draft,))
            except psycopg.errors.InsufficientPrivilege:pass
            else:raise AssertionError('revoked admission permitted draft mutation')
    finally:
        with target() as db:
            db.execute('UPDATE lajur_identity.django_runtime_hostedadminadmission SET active=true WHERE membership_id IN (SELECT id FROM lajur_identity.django_runtime_membership WHERE user_id=%s)',(b.actor,))
    with target() as db:
        assert db.execute('SELECT revision FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchone()==(2,)
    other=registry.bindings[1]
    with psycopg.connect(host=str(root),port=5432,dbname=a.DATABASE,user=other.role,autocommit=True,connect_timeout=3) as actor:
        assert actor.execute('SELECT count(*) FROM lajur_identity.django_runtime_manualjournaldraft WHERE id=%s',(draft,)).fetchone()==(0,)
        assert actor.execute("UPDATE lajur_identity.django_runtime_manualjournaldraft SET description='cross',revision=3 WHERE id=%s RETURNING id",(draft,)).fetchall()==[]
    with target() as db:
        assert db.execute("SELECT pg_catalog.to_regclass('ledger.journal_entries') IS NULL").fetchone()==before
        actions=db.execute("SELECT action FROM lajur_identity.django_runtime_auditevent WHERE payload->>'draft_id'=%s ORDER BY id",(draft,)).fetchall()
        assert actions==[('manual_draft.created',),('manual_draft.updated',)]
    connection.close()
    print('PASS: synthetic allocation, migrations, seed, authentication, fence, audit and tenant isolation')


def main():
    if len(sys.argv)!=2:raise RuntimeError('fixture target unavailable')
    root=Path(sys.argv[1]).resolve()
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-build-smoke\.[A-Za-z0-9]+',root.name):raise RuntimeError('fixture target unavailable')
    st=root.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:raise RuntimeError('fixture target unavailable')
    a.SOCKET=str(root);a.PGDATA=root/'data'
    import private_preflight
    private_preflight.HOST='fixture-beta.railway.internal'  # disposable fixture only
    private_preflight.CA_SHA256='a'*64  # disposable fixture only
    registry=SimpleNamespace(target_id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',generation=1,
      target=SimpleNamespace(host='fixture-beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256='a'*64),
      identity_role='lajur_identity_web',bindings=(
        SimpleNamespace(actor='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',company='dddddddd-dddd-4ddd-8ddd-dddddddddddd',role='lajur_qa_actor_a'),
        SimpleNamespace(actor='cccccccc-cccc-4ccc-8ccc-cccccccccccc',company='eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',role='lajur_qa_actor_b')))
    def target():return psycopg.connect(host=str(root),port=5432,dbname='lajur_pilot_qa',user='postgres',autocommit=True,connect_timeout=3)
    with psycopg.connect(host=str(root),port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin:
        row=admin.execute("SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num'),current_setting('data_directory')").fetchone()
        if row!=('postgres','postgres',True,'','180007',str(root/'data')):raise RuntimeError('fixture target unavailable')
        # Synthetic-only pins: exercise the actual read-only observer against
        # this newly-created socket cluster, not the live platform.
        pins=dict(PROJECT='fixture-project',ENVIRONMENT='fixture-environment',SERVICE='fixture-service',VOLUME='fixture-volume',SOCKET=str(root),PGDATA=str(root/'data'))
        env=dict(RAILWAY_PROJECT_ID='fixture-project',RAILWAY_ENVIRONMENT_ID='fixture-environment',RAILWAY_SERVICE_ID='fixture-service',RAILWAY_VOLUME_NAME='fixture-volume')
        with patch.multiple(disposable,**pins),patch.dict(os.environ,env,clear=True):
            observation=disposable.inspect(admin)
            if not observation.local_checks_passed or observation.installation_authorized:raise AssertionError('fixture preflight scope wrong')
            with patch.object(disposable,'SERVICE','wrong'):
                try:disposable.inspect(admin)
                except ValueError:pass
                else:raise AssertionError('fixture wrong target accepted')
        print('PASS synthetic disposable target preflight and wrong target denial',flush=True)
        # Stock initdb grants PUBLIC access to default databases. The product
        # allocator must reject this before creating any pilot role or DB.
        try:a._allocate_verified(registry,admin,target)
        except ValueError:pass
        else:raise AssertionError('fixture PUBLIC CONNECT unexpectedly accepted')
        names=[name for name,_ in a._specs(registry)]
        if admin.execute('SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname=ANY(%s)',(names,)).fetchone()!=(0,):
            raise AssertionError('fixture rejection created roles')
        if admin.execute("SELECT count(*) FROM pg_catalog.pg_database WHERE datname=%s",(a.DATABASE,)).fetchone()!=(0,):
            raise AssertionError('fixture rejection created database')
        print('PASS synthetic PUBLIC CONNECT rejected before allocation',flush=True)
        # This changes only the disposable cluster's default database ACLs;
        # the product action merely checks them and never changes other DBs.
        admin.execute('REVOKE CONNECT ON DATABASE postgres FROM PUBLIC')
        admin.execute('REVOKE CONNECT ON DATABASE template1 FROM PUBLIC')
        # A conflicting existing role is never adopted and must not create DB.
        admin.execute('CREATE ROLE lajur_qa_collision NOLOGIN NOINHERIT')
        bad=SimpleNamespace(target_id=registry.target_id,generation=1,target=registry.target,
            identity_role=registry.identity_role,bindings=(registry.bindings[0],
            SimpleNamespace(actor=registry.bindings[1].actor,company=registry.bindings[1].company,role='lajur_qa_collision')))
        try:a._allocate_verified(bad,admin,target)
        except ValueError:pass
        else:raise AssertionError('fixture role collision accepted')
        if admin.execute("SELECT count(*) FROM pg_catalog.pg_database WHERE datname='lajur_pilot_qa'").fetchone()!=(0,):raise AssertionError('collision created database')
        # CREATE DATABASE cannot be transactional. Reserve only this empty
        # fixture target, then inject failure around transactional schema setup.
        # Failure must roll the schema back; roles/database remain for safe
        # idempotent retry rather than being deleted by the installer.
        specs=a._specs(registry)
        a._reserve_roles(admin,registry,specs)
        admin.execute(sql.SQL('CREATE DATABASE {} OWNER {} TEMPLATE template0').format(sql.Identifier(a.DATABASE),sql.Identifier(a.MIGRATOR)))
        with target() as db:
            try:
                with db.transaction():
                    a._initialize(db,registry,specs)
                    raise RuntimeError('synthetic rollback')
            except RuntimeError:pass
            else:raise AssertionError('fixture rollback fault missing')
            if db.execute("SELECT pg_catalog.to_regclass('lajur_private.deployment_identity')").fetchone()!=(None,):
                raise AssertionError('fixture schema rollback failed')
        print('PASS synthetic schema rollback and resumable target',flush=True)
        # Only this guarded temporary cluster is reset after the injected fault,
        # so the public disposable entrypoint receives an actually empty target.
        admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(a.DATABASE)))
        for name,_ in specs:admin.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(name)))
        admin.execute('DROP ROLE lajur_qa_collision')
        from fixture_disposable_install import run as disposable_install
        registry=disposable_install(admin,root,registry)
        private_preflight.CA_SHA256=registry.target.ca_sha256
        # Verify idempotence of the existing allocator engine after installation.
        a._allocate_verified(registry,admin,target)
        names=[name for name,login in a._specs(registry) if login]
        for role in names:
            if admin.execute('SELECT pg_catalog.has_database_privilege(%s,%s,\'CONNECT\')',(role,a.DATABASE)).fetchone()!=(True,):
                raise AssertionError('fixture pilot CONNECT missing')
            for database in ('postgres','template1'):
                if admin.execute('SELECT pg_catalog.has_database_privilege(%s,%s,\'CONNECT\')',(role,database)).fetchone()!=(False,):
                    raise AssertionError('fixture role has unrelated database CONNECT')
        print('PASS synthetic role CONNECT scoped to pilot database',flush=True)
        exercise_installed(root,registry,target,admin)
        from test_allocate_restore import exercise_restore
        exercise_restore(root,registry)
        names=[name for name,login in a._specs(registry) if login]
        rows=admin.execute('SELECT rolname,rolpassword IS NULL FROM pg_catalog.pg_authid WHERE rolname=ANY(%s)',(names,)).fetchall()
        if len(rows)!=4 or not all(row[1] for row in rows):raise AssertionError('fixture login role unexpectedly has a password')
        from dataclasses import replace
        foreign=replace(registry,generation=2)
        try:a._allocate_verified(foreign,admin,target)
        except ValueError:pass
        else:raise AssertionError('foreign target role provenance accepted')
        with target() as db:
            if db.execute('SELECT count(*) FROM lajur_private.principal_registry').fetchone()!=(2,):raise AssertionError('fixture registry changed')
    print('PASS: synthetic QA allocation, rerun and target collision; no passwords created')
if __name__=='__main__':main()
