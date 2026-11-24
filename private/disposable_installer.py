"""Bounded disposable draft installer; no changes on import.

Each phase rechecks the release-pinned short-lived target receipt and cluster
identity. Existing persistent installer entrypoints remain unchanged. No cleanup
or DROP is performed: an interrupted phase must pass its normal idempotency and
provenance checks before retry. Never invoke this on a shared cluster.
"""
import base64
from contextlib import closing, contextmanager
import os
import pwd
import time
import psycopg
import allocate_qa as allocation
import disposable_allocate
import disposable_binding
import disposable_target


def _postgres_user():
    if os.geteuid()!=pwd.getpwnam('postgres').pw_uid:raise ValueError('disposable installer unavailable')


def _admin_scope(admin,registry,receipt,context=None):
    from psycopg.pq import TransactionStatus
    if context is None:
        doc=disposable_binding._check_receipt(receipt,int(time.time()))
        disposable_target._validate_environment(os.environ)
    else:
        target=context.check_session(admin,receipt,empty=False)
        doc={'system_identifier':target.system_identifier}
    if (not isinstance(admin,psycopg.Connection) or admin.info.host!=disposable_target.SOCKET or
        admin.info.port!=5432 or admin.info.transaction_status!=TransactionStatus.INTRANS):raise ValueError('disposable installer unavailable')
    row=admin.execute('''SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,
      current_setting('server_version_num'),current_setting('listen_addresses'),current_setting('data_directory'),
      (SELECT system_identifier::text FROM pg_catalog.pg_control_system()),
      (SELECT count(*) FROM pg_catalog.pg_database WHERE datname NOT IN ('postgres','template0','template1',%s)),
      (SELECT pg_catalog.pg_get_userbyid(datdba) FROM pg_catalog.pg_database WHERE datname=%s),
      (SELECT pg_catalog.shobj_description(oid,'pg_database') FROM pg_catalog.pg_database WHERE datname=%s)''',
      (allocation.DATABASE,allocation.DATABASE,allocation.DATABASE)).fetchone()
    expected_marker='lajur-qa-db-v1:'+registry.target_id+':'+str(registry.generation)
    if tuple(row or ())!=('postgres','postgres','postgres',True,'180007','',str(disposable_target.PGDATA),doc['system_identifier'],0,allocation.MIGRATOR,expected_marker):
        raise ValueError('disposable installer unavailable')
    specs=allocation._specs(registry) if context is None else allocation._specs(registry,context)
    if not allocation._role_state(admin,registry,specs):raise ValueError('disposable installer unavailable')
    if admin.execute("SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\'").fetchone()!=(len(specs),):
        raise ValueError('disposable installer unavailable')
    if admin.execute("""SELECT count(*) FROM pg_catalog.pg_database d
      CROSS JOIN LATERAL pg_catalog.aclexplode(coalesce(d.datacl,pg_catalog.acldefault('d',d.datdba))) x
      WHERE d.datname=%s AND x.grantee=0""",(allocation.DATABASE,)).fetchone()!=(0,):
        raise ValueError('disposable installer unavailable')
    runtime_roles=[name for name,login in specs if login and name!=allocation.MIGRATOR]
    if len(runtime_roles)!=3:raise ValueError('disposable installer unavailable')
    if admin.execute("""SELECT count(*) FROM pg_catalog.pg_database d CROSS JOIN unnest(%s::text[]) r(name)
      WHERE d.datname=%s AND (NOT pg_catalog.has_database_privilege(r.name,d.oid,'CONNECT')
        OR pg_catalog.has_database_privilege(r.name,d.oid,'CREATE') OR pg_catalog.has_database_privilege(r.name,d.oid,'TEMPORARY'))""",(runtime_roles,allocation.DATABASE)).fetchone()!=(0,):
        raise ValueError('disposable installer unavailable')
    allocation._external_connect_denied(admin,specs,roles_exist=True)
    return doc


def _open_target():
    return psycopg.connect(host=disposable_target.SOCKET,port=5432,dbname=allocation.DATABASE,user='postgres',autocommit=True,connect_timeout=3)


@contextmanager
def _guarded(receipt,context=None):
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    _postgres_user()
    if context is None:
        disposable_allocate._check_install_approval(receipt)
        registry=load_server_registry();_assert_qa_registry(registry)
    else:
        from dedicated_install_context import DedicatedContext
        if type(context) is not DedicatedContext:raise ValueError('dedicated installer unavailable')
        context.recheck(receipt);registry=context.registry;context.roles_for(registry)
    if registry.target.database!=allocation.DATABASE:raise ValueError('disposable installer unavailable')
    with psycopg.connect(host=disposable_target.SOCKET,port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin:
        if not admin.autocommit or admin.info.host!=disposable_target.SOCKET or admin.info.port!=5432:raise ValueError('disposable installer unavailable')
        if admin.execute('SELECT pg_catalog.pg_try_advisory_lock(%s)',(allocation.LOCK_ID,)).fetchone()!=(True,):raise ValueError('disposable installer unavailable')
        try:
            with admin.transaction():
                admin.execute('SET TRANSACTION READ ONLY')
                doc=_admin_scope(admin,registry,receipt) if context is None else _admin_scope(admin,registry,receipt,context)
            with closing(_open_target()) as db:
                if db.info.host!=disposable_target.SOCKET or db.info.port!=5432:raise ValueError('disposable installer unavailable')
                with db.transaction():
                    db.execute('SET TRANSACTION READ ONLY')
                    row=db.execute("SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,current_setting('server_version_num'),current_setting('listen_addresses'),current_setting('data_directory'),(SELECT system_identifier::text FROM pg_catalog.pg_control_system())").fetchone()
                    if tuple(row or ())!=(allocation.DATABASE,'postgres','postgres',True,'180007','',str(disposable_target.PGDATA),doc['system_identifier']):raise ValueError('disposable installer unavailable')
                    if context is None:allocation._verify_initialized(db,registry)
                    else:allocation._verify_initialized(db,registry,context)
            # Receipt expiry is rechecked immediately before the phase. The
            # DB work runs while this same admin session owns the advisory lock.
            if context is None:
                disposable_allocate._check_install_approval(receipt)
                disposable_binding._check_receipt(receipt,int(time.time()))
            else:context.recheck(receipt)
            yield registry,admin
        finally:admin.execute('SELECT pg_catalog.pg_advisory_unlock(%s)',(allocation.LOCK_ID,))


def _setup_django(password):
    if type(password) is not str or len(password)<16 or any(c in password for c in '\x00\r\n'):raise ValueError('disposable installer unavailable')
    from django.conf import settings
    if settings.configured:raise ValueError('disposable installer unavailable')
    settings.configure(SECRET_KEY='disposable-bootstrap-only',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime'],
      AUTH_USER_MODEL='django_runtime.User',USE_TZ=True,DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',
      DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','NAME':allocation.DATABASE,'USER':allocation.MIGRATOR,'PASSWORD':password,'HOST':disposable_target.SOCKET,'PORT':'5432',
        'OPTIONS':{'connect_timeout':3,'options':'-c search_path=lajur_identity,public'}}})
    import django;django.setup()


def run(action,receipt,values,context=None):
    if action=='allocate':
        if context is None:disposable_allocate.allocate(receipt)
        else:disposable_allocate.allocate(receipt,context)
        return
    if action not in ('migrate','authority','seed'):raise ValueError('disposable installer unavailable')
    guard=_guarded(receipt) if context is None else _guarded(receipt,context)
    with guard as (registry,admin):
        if action=='authority':
            import install_draft_authority as authority
            if context is None:authority._install_verified(registry,admin,_open_target,authority._sql_files())
            else:authority._install_verified(registry,admin,_open_target,authority._sql_files(),context)
            return
        _setup_django(values.get('LAJUR_QA_MIGRATOR_PASSWORD'))
        if action=='migrate':
            import install_draft_migrations as migration
            migration._install_verified(registry,migration.check_graph())
            return
        credentials={}
        for i,b in enumerate(registry.bindings):
            email=values.get('LAJUR_QA_DEMO_'+str(i)+'_EMAIL');password=values.get('LAJUR_QA_DEMO_'+str(i)+'_PASSWORD')
            if type(email) is not str or not email.endswith('@fixture.invalid') or type(password) is not str or len(password)<16:raise ValueError('disposable installer unavailable')
            credentials[b.actor]=(email,password)
        import seed_demo_identity as seed
        seed._seed_verified(registry,credentials)


def main():
    import sys
    try:
        if len(sys.argv)!=2:raise ValueError
        value=os.environ.get('LAJUR_DISPOSABLE_INSTALL_RECEIPT_B64')
        if type(value) is not str or not value or len(value)>12000:raise ValueError
        receipt=base64.b64decode(value.encode('ascii'),validate=True)
        run(sys.argv[1],receipt,dict(os.environ))
        print('DISPOSABLE_PHASE_PASSED')
    except Exception:raise SystemExit('disposable installer unavailable') from None
if __name__=='__main__':main()
