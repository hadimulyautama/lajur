"""Unreleased read-only report adapter; no route is registered.

A signed version-2 registry may identify a distinct reader login for each
actor/company. A version-1 registry never supplies reader privileges.
"""
from contextlib import closing
import hashlib
import re
from django.core.exceptions import PermissionDenied
from .company_context import active_membership, draft_access
from .trial_balance_core import _trial_balance_for_verified_reader

_TABLES=('accounts','journal_entries','journal_lines')
_ALLOWED_FUNCTIONS={('ledger','current_company',0),('lajur_private','current_actor',0),('lajur_private','current_company',0),('lajur_identity','lock_draft_authority',0)}


def _verify_function_definitions(connection):
    """Deny until release-owned pins bind exact bodies and safe owners."""
    from .report_trust_anchor import EXPECTED_FUNCTIONS
    expected=EXPECTED_FUNCTIONS
    required={'ledger.current_company','lajur_private.current_actor','lajur_private.current_company','lajur_identity.lock_draft_authority'}
    if type(expected) is not dict or set(expected)!=required:
        raise ValueError('report function pins unavailable')
    for value in expected.values():
        if (type(value) is not dict or set(value)!={'sha256','owner','security_definer'}
            or type(value['sha256']) is not str or not re.fullmatch(r'[0-9a-f]{64}',value['sha256'])
            or type(value['owner']) is not str or not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}',value['owner'])
            or type(value['security_definer']) is not bool):
            raise ValueError('report function pins unavailable')
    rows=connection.execute("""SELECT n.nspname,p.proname,pg_catalog.pg_get_functiondef(p.oid),r.rolname,
       r.rolcanlogin,r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,r.rolreplication,
       p.prosecdef,p.proconfig,
       EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid OR m.roleid=r.oid)
       FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
       JOIN pg_catalog.pg_roles r ON r.oid=p.proowner WHERE p.pronargs=0 AND
       ((n.nspname='ledger' AND p.proname='current_company') OR
        (n.nspname='lajur_private' AND p.proname IN ('current_actor','current_company')) OR
        (n.nspname='lajur_identity' AND p.proname='lock_draft_authority'))""").fetchall()
    if len(rows)!=len(required):raise ValueError('report function pins unavailable')
    seen=set()
    for schema,name,definition,owner,login,superuser,bypass,createdb,createrole,replication,definer,config,membership in rows:
        key=schema+'.'+name
        if key not in expected or key in seen or type(definition) is not str:raise ValueError('report function pins unavailable')
        pin=expected[key]
        if (hashlib.sha256(definition.encode('utf-8')).hexdigest()!=pin['sha256'] or owner!=pin['owner']
            or (login,superuser,bypass,createdb,createrole,replication,membership)!=(False,False,False,False,False,False,False)
            or definer is not pin['security_definer'] or config!=['search_path=pg_catalog']):
            raise ValueError('report function pins unavailable')
        seen.add(key)
    if seen!=required:raise ValueError('report function pins unavailable')


def _reader_guard(connection, actor, company, role):
    _verify_function_definitions(connection)
    row=connection.execute("""SELECT session_user,current_user,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
        r.rolcreatedb,r.rolcreaterole,r.rolreplication,
        EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid),
        pg_catalog.has_database_privilege(current_user,current_database(),'CREATE'),
        lajur_private.current_actor()::text,lajur_private.current_company()::text,
        ledger.current_company()::text
        FROM pg_catalog.pg_roles r WHERE r.rolname=current_user""").fetchone()
    if tuple(row or ()) != (role,role,True,False,False,False,False,False,False,False,actor,company,company):
        raise ValueError('report reader unavailable')
    rows=connection.execute("""SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity,
        pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
        pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
        pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
        EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
          AND (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT')
            OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE')
            OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'REFERENCES')))
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='ledger' AND c.relkind='r' AND c.relname IN ('accounts','journal_entries','journal_lines')""").fetchall()
    if len(rows)!=3 or {r[0] for r in rows}!=set(_TABLES) or any(tuple(r[1:])!=(True,True,False,True,False,False) for r in rows):
        raise ValueError('report reader unavailable')
    policies=connection.execute("""SELECT c.relname,p.polcmd,p.polpermissive,pg_catalog.pg_get_expr(p.polqual,p.polrelid),
        ((SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)=ANY(p.polroles) AND NOT (0::oid=ANY(p.polroles)))
        FROM pg_catalog.pg_policy p JOIN pg_catalog.pg_class c ON c.oid=p.polrelid
        JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='ledger' AND c.relname IN ('accounts','journal_entries','journal_lines')
        AND (0::oid=ANY(p.polroles) OR (SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)=ANY(p.polroles))""").fetchall()
    if len(policies)!=3 or {r[0] for r in policies}!=set(_TABLES):
        raise ValueError('report reader unavailable')
    for _,cmd,permissive,expr,exact in policies:
        normalized=''.join(c for c in (expr or '').lower() if not c.isspace() and c not in '()')
        if cmd not in ('r','*') or permissive is not True or exact is not True or normalized not in {'company_id=ledger.current_company','company_id=selectledger.current_companyascurrent_company'}:
            raise ValueError('report reader unavailable')
    writes=connection.execute("""SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
       WHERE n.nspname='ledger' AND ((c.relkind IN ('r','p','v','m','f') AND
         (pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES') OR
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND
           (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT') OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE') OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'REFERENCES')))))
        OR (c.relkind='S' AND pg_catalog.has_sequence_privilege(current_user,c.oid,'USAGE,UPDATE')))""").fetchone()
    if tuple(writes or ())!=(0,): raise ValueError('report reader unavailable')
    writable_schemas=connection.execute("""SELECT count(*) FROM pg_catalog.pg_namespace n
        WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
        AND pg_catalog.has_schema_privilege(current_user,n.oid,'CREATE')""").fetchone()
    if tuple(writable_schemas or ())!=(0,): raise ValueError('report reader unavailable')
    executable=connection.execute("""SELECT n.nspname,p.proname,p.pronargs FROM pg_catalog.pg_proc p
       JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
       WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\'
       AND pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE')""").fetchall()
    if not set(map(tuple,executable)).issubset(_ALLOWED_FUNCTIONS):
        raise ValueError('report reader unavailable')


def read_for_session(request,start,end):
    """Read only after session, admission, target, role, RLS and DB fence agree."""
    try:
        member=active_membership(request)
        # Initial pilot requires active admin admission. Viewer remains closed.
        if not draft_access(member)[1]: raise ValueError
        actor,company=str(member.user_id),str(member.company_id)
        from .registry import current_registry
        from .identity_target import verify_identity_registry
        from verified_standalone import _validate
        from standalone_target_registry import server_role
        registry=current_registry();_validate(registry);verify_identity_registry(registry)
        bindings=[b for b in registry.reader_bindings if (b.actor,b.company)==(actor,company)]
        if len(bindings)!=1 or bindings[0].role==registry.identity_role:raise ValueError
        binding=bindings[0]
        with closing(server_role(registry.target,binding.role,binding.secret).open_connection()) as conn:
            with conn.transaction():
                conn.execute('SET TRANSACTION READ ONLY')
                _reader_guard(conn,actor,company,binding.role)
                fence=conn.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_draft_authority()').fetchall()
                if len(fence)!=1 or tuple(map(str,fence[0][:3]))!=(actor,company,binding.role) or fence[0][3]!=conn.info.backend_pid or fence[0][4] is not True:raise ValueError
                return _trial_balance_for_verified_reader(conn,company,start,end)
    except Exception:
        raise PermissionDenied from None
