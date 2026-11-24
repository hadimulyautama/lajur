"""Allocate only a signed, socket-only dedicated QA database; no credentials.

Create LOGIN roles with no password, so this action cannot enable TCP access.
No existing database, role, data or password is dropped or overwritten.
"""
from contextlib import closing
from psycopg import sql
from private_preflight import _roles,SOCKET,DATABASE,MIGRATOR
from socket_target_preflight import PGDATA

MARKER_OWNER='lajur_marker_owner'
BINDING_OWNER='lajur_binding_owner'
AUDITOR='lajur_draft_auditor'
FENCE_OWNER='lajur_draft_fence_owner'
LOCK_ID=72340172838076672


def _resolve_roles(registry,context=None):
    if context is None:return _roles(registry)
    from dedicated_install_context import roles
    return roles(registry,context)


def _specs(registry,context=None):
    identities=_resolve_roles(registry,context)
    names=(MIGRATOR,*identities,MARKER_OWNER,BINDING_OWNER,AUDITOR,FENCE_OWNER)
    if len(set(names))!=len(names) or any(not x.startswith('lajur_') or x.startswith('pg_') for x in names):
        raise ValueError('QA role scope unavailable')
    return tuple((name,index<4) for index,name in enumerate(names))


def _role_marker(registry,name):
    return 'lajur-qa-role-v1:'+registry.target_id+':'+str(registry.generation)+':'+name


def _role_state(admin,registry,specs):
    names=[name for name,_ in specs]
    rows=admin.execute("""SELECT r.rolname,r.rolcanlogin,r.rolinherit,r.rolsuper,r.rolcreatedb,r.rolcreaterole,
      r.rolreplication,r.rolbypassrls,EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.roleid=r.oid OR m.member=r.oid),
      pg_catalog.shobj_description(r.oid,'pg_authid') FROM pg_catalog.pg_roles r WHERE r.rolname=ANY(%s)""",(names,)).fetchall()
    if not rows:return False
    expected={(name,login,False,False,False,False,False,False,False,_role_marker(registry,name)) for name,login in specs}
    if len(rows)!=len(specs) or set(rows)!=expected:raise ValueError('QA role collision')
    return True


def _reserve_roles(admin,registry,specs):
    if _role_state(admin,registry,specs):return
    with admin.transaction():
        # Recheck under the caller's allocation lock before any DDL.
        if _role_state(admin,registry,specs):return
        for name,login in specs:
            admin.execute(sql.SQL('CREATE ROLE {} {} NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(
                sql.Identifier(name),sql.SQL('LOGIN' if login else 'NOLOGIN')))
            admin.execute(sql.SQL('COMMENT ON ROLE {} IS {}').format(sql.Identifier(name),sql.Literal(_role_marker(registry,name))))


def _empty_target(conn):
    row=conn.execute("""SELECT count(*) FROM pg_catalog.pg_namespace WHERE nspname NOT IN ('public','information_schema')
      AND nspname NOT LIKE 'pg\\_%' ESCAPE '\\'""").fetchone()
    objects=conn.execute("""SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')""").fetchone()
    functions=conn.execute("SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'").fetchone()
    return row==(0,) and objects==(0,) and functions==(0,)


def _initialize(conn,registry,specs,context=None):
    if not _empty_target(conn):raise ValueError('QA database not empty')
    identity,actor_a,actor_b=_resolve_roles(registry,context)
    with conn.transaction():
        conn.execute(sql.SQL('CREATE SCHEMA lajur_identity AUTHORIZATION {}').format(sql.Identifier(MIGRATOR)))
        conn.execute('CREATE SCHEMA lajur_private AUTHORIZATION postgres')
        conn.execute('REVOKE ALL ON SCHEMA public,lajur_identity,lajur_private FROM PUBLIC')
        for role in (MIGRATOR,identity,actor_a,actor_b):
            conn.execute(sql.SQL('GRANT USAGE ON SCHEMA lajur_identity,lajur_private TO {}').format(sql.Identifier(role)))
        conn.execute('CREATE TABLE lajur_private.deployment_identity(singleton boolean PRIMARY KEY CHECK(singleton),target_id uuid NOT NULL,generation integer NOT NULL CHECK(generation>0))')
        conn.execute('INSERT INTO lajur_private.deployment_identity VALUES(true,%s,%s)',(registry.target_id,registry.generation))
        conn.execute(sql.SQL('GRANT USAGE,CREATE ON SCHEMA lajur_private TO {}').format(sql.Identifier(MARKER_OWNER)))
        conn.execute(sql.SQL('ALTER TABLE lajur_private.deployment_identity OWNER TO {}').format(sql.Identifier(MARKER_OWNER)))
        conn.execute(sql.SQL('REVOKE CREATE ON SCHEMA lajur_private FROM {}').format(sql.Identifier(MARKER_OWNER)))
        conn.execute('REVOKE ALL ON lajur_private.deployment_identity FROM PUBLIC')
        for role in (MIGRATOR,identity,actor_a,actor_b):
            conn.execute(sql.SQL('GRANT SELECT ON lajur_private.deployment_identity TO {}').format(sql.Identifier(role)))
        conn.execute('CREATE TABLE lajur_private.principal_registry(principal name PRIMARY KEY,principal_oid oid NOT NULL UNIQUE,actor_id uuid NOT NULL,company_id uuid NOT NULL)')
        conn.execute('REVOKE ALL ON lajur_private.principal_registry FROM PUBLIC')
        conn.execute(sql.SQL('GRANT SELECT ON lajur_private.principal_registry TO {}').format(sql.Identifier(MIGRATOR)))
        for b in registry.bindings:
            conn.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',(b.actor,b.company,b.role))
        conn.execute(sql.SQL('GRANT USAGE,CREATE ON SCHEMA lajur_private TO {}').format(sql.Identifier(BINDING_OWNER)))
        conn.execute(sql.SQL('GRANT SELECT ON lajur_private.principal_registry TO {}').format(sql.Identifier(BINDING_OWNER)))
        for suffix,column in (('company','company_id'),('actor','actor_id')):
            conn.execute(sql.SQL("CREATE FUNCTION lajur_private.{}() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.{} FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$").format(sql.Identifier('current_'+suffix),sql.Identifier(column)))
            conn.execute(sql.SQL('ALTER FUNCTION lajur_private.{}() OWNER TO {}').format(sql.Identifier('current_'+suffix),sql.Identifier(BINDING_OWNER)))
            conn.execute(sql.SQL('REVOKE ALL ON FUNCTION lajur_private.{}() FROM PUBLIC').format(sql.Identifier('current_'+suffix)))
            for role in (actor_a,actor_b):
                conn.execute(sql.SQL('GRANT EXECUTE ON FUNCTION lajur_private.{}() TO {}').format(sql.Identifier('current_'+suffix),sql.Identifier(role)))
        conn.execute(sql.SQL('REVOKE CREATE ON SCHEMA lajur_private FROM {}').format(sql.Identifier(BINDING_OWNER)))


def _verify_initialized(conn,registry,context=None):
    # Exact marker, principal OIDs and immutable definer ownership are required
    # before an existing database can ever be treated as this installation.
    roles=_resolve_roles(registry,context)
    marker=conn.execute("""SELECT m.target_id::text,m.generation,r.rolname,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
      c.relrowsecurity,EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
      FROM lajur_private.deployment_identity m JOIN pg_catalog.pg_class c ON c.oid='lajur_private.deployment_identity'::pg_catalog.regclass
      JOIN pg_catalog.pg_roles r ON r.oid=c.relowner WHERE m.singleton IS TRUE""").fetchall()
    if marker!=[(registry.target_id,registry.generation,MARKER_OWNER,False,False,False,False,False)]:raise ValueError('QA marker unavailable')
    rows=conn.execute("SELECT b.principal::text,b.actor_id::text,b.company_id::text FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal ORDER BY b.principal").fetchall()
    if rows!=sorted((b.role,b.actor,b.company) for b in registry.bindings):raise ValueError('QA binding unavailable')
    registry_meta=conn.execute("""SELECT c.relkind,c.relrowsecurity,r.rolname,
      EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a CROSS JOIN LATERAL pg_catalog.aclexplode(a.attacl) x
        WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND x.grantee=0)
      FROM pg_catalog.pg_class c JOIN pg_catalog.pg_roles r ON r.oid=c.relowner
      WHERE c.oid='lajur_private.principal_registry'::pg_catalog.regclass""").fetchone()
    if registry_meta!=('r',False,'postgres',False):raise ValueError('QA registry unavailable')
    # Reject direct principal-table DML or marker forgery, including column ACLs.
    for role in (MIGRATOR,*roles):
        state=conn.execute("""SELECT pg_catalog.pg_has_role(%s,c.relowner,'MEMBER'),
          pg_catalog.has_table_privilege(%s,c.oid,'SELECT'),
          pg_catalog.has_table_privilege(%s,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
            AND (pg_catalog.has_column_privilege(%s,c.oid,a.attname,'INSERT') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'UPDATE') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'REFERENCES'))),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a CROSS JOIN LATERAL pg_catalog.aclexplode(a.attacl) x
            WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND x.grantee=0)
          FROM pg_catalog.pg_class c WHERE c.oid='lajur_private.deployment_identity'::pg_catalog.regclass""",(role,)*6).fetchone()
        if state!=(False,True,False,False,False):raise ValueError('QA marker ACL unavailable')
        state=conn.execute("""SELECT pg_catalog.has_table_privilege(%s,c.oid,'SELECT'),
          pg_catalog.has_table_privilege(%s,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
            AND (pg_catalog.has_column_privilege(%s,c.oid,a.attname,'INSERT') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'UPDATE') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'REFERENCES'))),
          EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
          FROM pg_catalog.pg_class c WHERE c.oid='lajur_private.principal_registry'::pg_catalog.regclass""",(role,)*5).fetchone()
        if state!=(role==MIGRATOR,False,False,False):raise ValueError('QA registry ACL unavailable')
    for name in ('current_company','current_actor'):
        rows=conn.execute("""SELECT p.prosecdef,p.provolatile,p.pronargs,r.rolname,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
          (p.proconfig @> ARRAY['search_path=pg_catalog']),
          EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'),p.prosrc
          FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
          WHERE n.nspname='lajur_private' AND p.proname=%s""",(name,)).fetchall()
        expected_source='SELECT b."'+('company_id' if name=='current_company' else 'actor_id')+'" FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user'
        if len(rows)!=1 or tuple(rows[0][:-1])!=(True,'s',0,BINDING_OWNER,False,False,False,True,False) or rows[0][-1].strip()!=expected_source:
            raise ValueError('QA binding unavailable')
        for role in (MIGRATOR,*roles):
            granted=conn.execute("SELECT pg_catalog.has_function_privilege(%s,pg_catalog.to_regprocedure(%s),'EXECUTE')",
                                 (role,'lajur_private.'+name+'()')).fetchone()
            if granted!=(role in roles[1:],):raise ValueError('QA binding ACL unavailable')
    return roles


def _external_connect_denied(admin,specs,*,roles_exist):
    # PUBLIC is additive, so per-role REVOKE cannot cancel its CONNECT grant.
    # This action never edits other databases: refuse if their ACLs are broad.
    public=admin.execute("""SELECT count(*) FROM pg_catalog.pg_database d
      CROSS JOIN LATERAL pg_catalog.aclexplode(coalesce(d.datacl,pg_catalog.acldefault('d',d.datdba))) x
      WHERE d.datallowconn AND d.datname<>%s AND x.grantee=0 AND x.privilege_type='CONNECT'""",(DATABASE,)).fetchone()
    if public!=(0,):raise ValueError('QA other database access unavailable')
    if roles_exist:
        names=[name for name,login in specs if login]
        extra=admin.execute("""SELECT count(*) FROM pg_catalog.pg_database d CROSS JOIN unnest(%s::text[]) r(name)
          WHERE d.datallowconn AND d.datname<>%s AND pg_catalog.has_database_privilege(r.name,d.oid,'CONNECT')""",(names,DATABASE)).fetchone()
        if extra!=(0,):raise ValueError('QA other database access unavailable')


def _allocate_verified(registry,admin,open_target,context=None):
    specs=_specs(registry,context)
    if not admin.autocommit:raise ValueError('QA admin transaction unavailable')
    if admin.execute('SELECT pg_catalog.pg_try_advisory_lock(%s)',(LOCK_ID,)).fetchone()!=(True,):raise ValueError('QA allocation busy')
    try:
        expected='lajur-qa-db-v1:'+registry.target_id+':'+str(registry.generation)
        row=admin.execute("SELECT pg_catalog.pg_get_userbyid(datdba),pg_catalog.shobj_description(oid,'pg_database') FROM pg_catalog.pg_database WHERE datname=%s",(DATABASE,)).fetchone()
        roles_exist=_role_state(admin,registry,specs)
        _external_connect_denied(admin,specs,roles_exist=roles_exist)
        # An existing database cannot be adopted until all roles carry this
        # signed target's provenance; detect collisions before creating roles.
        if row is not None and (not roles_exist or row[0]!=MIGRATOR or row[1] not in (None,expected)):
            raise ValueError('QA database collision')
        _reserve_roles(admin,registry,specs)
        if row is None:
            admin.execute(sql.SQL('CREATE DATABASE {} OWNER {} TEMPLATE template0').format(sql.Identifier(DATABASE),sql.Identifier(MIGRATOR)))
            row=(MIGRATOR,None)
        if row[0]!=MIGRATOR or row[1] not in (None,expected):raise ValueError('QA database collision')
        with closing(open_target()) as target:
            if (target.info.host!=SOCKET or target.info.port!=5432 or
                target.execute("SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num'),current_setting('data_directory')").fetchone()!=(DATABASE,'postgres','postgres',True,'','180007',str(PGDATA))):
                raise ValueError('QA database unavailable')
            exists=target.execute("SELECT pg_catalog.to_regclass('lajur_private.deployment_identity') IS NOT NULL").fetchone()==(True,)
            if not exists:_initialize(target,registry,specs,context)
            _verify_initialized(target,registry,context)
        if row[1] is None:
            admin.execute(sql.SQL('COMMENT ON DATABASE {} IS {}').format(sql.Identifier(DATABASE),sql.Literal(expected)))
        admin.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(DATABASE)))
        for name,login in specs:
            if login:admin.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(DATABASE),sql.Identifier(name)))
    finally:
        admin.execute('SELECT pg_catalog.pg_advisory_unlock(%s)',(LOCK_ID,))


def allocate():
    """Read trusted preinstall proof, then allocate only the inspected QA target."""
    import os,psycopg
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from phase_evidence import verify_preinstall
    from socket_target_preflight import inspect_existing_socket
    registry=load_server_registry();_assert_qa_registry(registry);verify_preinstall(registry,dict(os.environ))
    with psycopg.connect(host=SOCKET,port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin:
        evidence=inspect_existing_socket(admin)
        if not evidence.socket_checks_passed or admin.info.host!=SOCKET or admin.info.port!=5432:
            raise ValueError('QA target unavailable')
        def target():return psycopg.connect(host=SOCKET,port=5432,dbname=DATABASE,user='postgres',autocommit=True,connect_timeout=3)
        _allocate_verified(registry,admin,target)
