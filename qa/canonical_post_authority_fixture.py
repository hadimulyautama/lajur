"""Exercise the existing posting fence only on the disposable canonical cluster.

This does not activate the held writer, grant ledger DML, or prove hosted posting.
"""
from pathlib import Path
import re
from uuid import UUID
import psycopg
from psycopg import sql


def _diagnostic_status(rows=None, error=None):
    if error is not None:
        state = getattr(error, 'sqlstate', None)
        return 'sqlstate_'+state if type(state) is str and re.fullmatch(r'[0-9A-Z]{5}',state) else 'error'
    return 'ok' if rows else 'missing'


def _diagnose_authority(args, role, actor, company):
    """Probe fixed branches under fixture-owner permissions, then roll back.

    This is only invoked following a 42501 failure in the temporary cluster.
    Never print SQL, identifiers, parameters, rows, or exception text.
    """
    actor, company = UUID(str(actor)), UUID(str(company))
    probes = (
        ('caller_acl', "SELECT 1 WHERE pg_catalog.has_schema_privilege(%s,'lajur_identity','USAGE') AND pg_catalog.has_function_privilege(%s,'lajur_identity.lock_manual_post()','EXECUTE')", (role,role)),
        ('principal_flags', "SELECT 1 FROM pg_catalog.pg_roles p WHERE p.rolname=%s AND p.rolcanlogin AND NOT p.rolsuper AND NOT p.rolcreatedb AND NOT p.rolcreaterole AND NOT p.rolreplication AND NOT p.rolbypassrls AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members am WHERE am.member=p.oid)", (role,)),
        ('registry', "SELECT 1 FROM lajur_private.principal_registry reg JOIN pg_catalog.pg_roles p ON p.oid=reg.principal_oid AND p.rolname=reg.principal WHERE reg.principal=%s AND reg.actor_id=%s AND reg.company_id=%s", (role,actor,company)),
        ('company_lock', "SELECT 1 FROM lajur_identity.django_runtime_company c WHERE c.id=%s AND c.active IS TRUE FOR UPDATE", (company,)),
        ('registry_lock', "SELECT 1 FROM lajur_private.principal_registry reg JOIN pg_catalog.pg_roles p ON p.oid=reg.principal_oid AND p.rolname=reg.principal WHERE reg.principal=%s AND reg.actor_id=%s AND reg.company_id=%s FOR KEY SHARE OF reg", (role,actor,company)),
        ('identity_lock', "SELECT 1 FROM lajur_identity.django_runtime_membership m JOIN lajur_identity.django_runtime_user u ON u.id=m.user_id JOIN lajur_identity.django_runtime_companyrole r ON r.id=m.role_id AND r.company_id=m.company_id WHERE m.company_id=%s AND m.user_id=%s AND m.active IS TRUE AND u.is_active IS TRUE FOR SHARE OF m,u,r", (company,actor)),
        ('owner_permission', "SELECT 1 FROM lajur_identity.django_runtime_membership m JOIN lajur_identity.django_runtime_user u ON u.id=m.user_id JOIN lajur_identity.django_runtime_companyrole r ON r.id=m.role_id AND r.company_id=m.company_id WHERE m.company_id=%s AND m.user_id=%s AND m.active IS TRUE AND u.is_active IS TRUE AND r.base_role='owner' AND (coalesce((r.permissions->'write') @> '[\"accounting\"]'::jsonb,false) OR coalesce((r.permissions->'write') @> '[\"*\"]'::jsonb,false))", (company,actor)),
    )
    for name, query, params in probes:
        try:
            with psycopg.connect(**args, user='lajur_bootstrap') as diagnostic:
                diagnostic.execute('SET LOCAL ROLE fixture_post_fence_owner')
                rows = diagnostic.execute(query,params).fetchall()
                status = _diagnostic_status(rows=rows)
                diagnostic.rollback()
        except Exception as error:
            status = _diagnostic_status(error=error)
        print('DIAG post_authority_'+name+'='+status,flush=True)


def _binding_matches(row, actor_id, company_id, role, backend_pid):
    """Compare UUID identity values across Django and psycopg representations."""
    try:
        actor, company = UUID(str(actor_id)), UUID(str(company_id))
    except (ValueError, TypeError, AttributeError):
        return False
    return (type(row) is tuple and len(row) == 5
            and type(row[0]) is UUID and row[0] == actor
            and type(row[1]) is UUID and row[1] == company
            and row[2] == role and type(row[3]) is int and row[3] == backend_pid
            and row[4] is True)


def exercise_post_authority(sock, config, users, companies, viewer):
    args = dict(host=str(sock), port=55434, dbname=config['dbname'])
    with psycopg.connect(**args, user='lajur_bootstrap', autocommit=True) as admin:
        scope = admin.execute("SELECT session_user,current_database(),inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num')").fetchone()
        if scope != ('lajur_bootstrap', 'lajur_canonical_fixture', True, '', '180007'):
            raise ValueError('fixture target unavailable')
        print('STAGE post_authority_scope_verified', flush=True)
        admin.execute('CREATE ROLE fixture_post_fence_owner NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
        roles = ('fixture_post_a', 'fixture_post_b', 'fixture_post_viewer')
        for role in roles:
            admin.execute(sql.SQL('CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(role)))
            admin.execute(sql.SQL('GRANT CONNECT ON DATABASE lajur_canonical_fixture TO {}').format(sql.Identifier(role)))
        for role, user, company in zip(roles, (users[0], users[1], viewer), (companies[0], companies[1], companies[0]), strict=True):
            admin.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s', (user.id, company.id, role))
        print('STAGE post_authority_principals_installed', flush=True)
        admin.execute('GRANT USAGE ON SCHEMA lajur_identity,lajur_private TO fixture_post_fence_owner')
        tables = ('django_runtime_company', 'django_runtime_membership', 'django_runtime_user', 'django_runtime_companyrole', 'django_runtime_hostedadminadmission')
        for table in tables:
            admin.execute(sql.SQL('GRANT SELECT, UPDATE (id) ON {} TO fixture_post_fence_owner').format(sql.Identifier('lajur_identity', table)))
        admin.execute('GRANT SELECT, UPDATE (principal) ON lajur_private.principal_registry TO fixture_post_fence_owner')
        admin.execute((Path('/app/qa')/'post_authority_candidate.sql').read_text())
        admin.execute('GRANT CREATE ON SCHEMA lajur_identity TO fixture_post_fence_owner')
        admin.execute('ALTER FUNCTION lajur_identity.lock_manual_post() OWNER TO fixture_post_fence_owner')
        admin.execute('REVOKE CREATE ON SCHEMA lajur_identity FROM fixture_post_fence_owner')
        for role in roles:
            admin.execute(sql.SQL('GRANT USAGE ON SCHEMA lajur_identity TO {}').format(sql.Identifier(role)))
            admin.execute(sql.SQL('GRANT EXECUTE ON FUNCTION lajur_identity.lock_manual_post() TO {}').format(sql.Identifier(role)))
        journal_oid = admin.execute("SELECT pg_catalog.to_regclass('ledger.journal_entries')::oid").fetchone()[0]
        if type(journal_oid) is not int or journal_oid <= 0:
            raise ValueError('fixture journal catalog unavailable')
        print('STAGE post_authority_function_installed', flush=True)
    for role, user, company in zip(roles[:2], users, companies, strict=True):
        print('STAGE post_authority_'+('a' if role == roles[0] else 'b')+'_start', flush=True)
        try:
            with psycopg.connect(**args, user=role) as conn:
                with conn.transaction():
                    row = conn.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_manual_post()').fetchone()
                    if not _binding_matches(row, user.id, company.id, role, conn.info.backend_pid):
                        raise AssertionError('posting authority binding unavailable')
                    print('STAGE post_authority_'+('a' if role == roles[0] else 'b')+'_fence_passed', flush=True)
                    if conn.execute("SELECT pg_catalog.has_table_privilege(current_user,%s::oid,'INSERT,UPDATE,DELETE')",(journal_oid,)).fetchone() != (False,):
                        raise AssertionError('posting principal has direct ledger writes')
        except psycopg.errors.InsufficientPrivilege:
            _diagnose_authority(args,role,user.id,company.id)
            raise
        print('STAGE post_authority_'+('a' if role == roles[0] else 'b')+'_verified', flush=True)
    print('STAGE post_authority_viewer_start', flush=True)
    with psycopg.connect(**args, user=roles[2]) as conn:
        try:
            with conn.transaction(): conn.execute('SELECT * FROM lajur_identity.lock_manual_post()').fetchall()
        except psycopg.errors.InsufficientPrivilege:
            pass
        else:
            raise AssertionError('viewer posting authority unexpectedly allowed')
    print('STAGE post_authority_viewer_denied', flush=True)
    print('PASS synthetic posting authority A/B and viewer denial; writer remains held', flush=True)
