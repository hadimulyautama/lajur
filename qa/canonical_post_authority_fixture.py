"""Exercise the existing posting fence only on the disposable canonical cluster.

This does not activate the held writer, grant ledger DML, or prove hosted posting.
"""
from pathlib import Path
from uuid import UUID
import psycopg
from psycopg import sql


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
        print('STAGE post_authority_function_installed', flush=True)
    for role, user, company in zip(roles[:2], users, companies, strict=True):
        print('STAGE post_authority_'+('a' if role == roles[0] else 'b')+'_start', flush=True)
        with psycopg.connect(**args, user=role) as conn:
            with conn.transaction():
                row = conn.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_manual_post()').fetchone()
                if not _binding_matches(row, user.id, company.id, role, conn.info.backend_pid):
                    raise AssertionError('posting authority binding unavailable')
                if conn.execute("SELECT pg_catalog.has_table_privilege(current_user,'ledger.journal_entries','INSERT,UPDATE,DELETE')").fetchone() != (False,):
                    raise AssertionError('posting principal has direct ledger writes')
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
