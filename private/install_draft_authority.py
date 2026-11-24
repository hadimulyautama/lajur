"""Install the signed draft-only authority on an allocated QA socket target.

No TCP, login password, production ledger, live data or external service is
created. Install is atomic; an unknown partial installation is never adopted.
"""
import hashlib
import os
from pathlib import Path
import psycopg
from psycopg import sql
from allocate_qa import (_roles,_resolve_roles,_specs,_role_state,_external_connect_denied,
                         _verify_initialized,SOCKET,DATABASE,MIGRATOR,LOCK_ID)

FILES={'product-draft-rls.sql':'c71158d94f4c11c07c071d667db31919d46873ff2b9e9a96a8b972f560d90a4f',
       'product-draft-audit.sql':'fd608d44f83466cd8d507dee90b135a3f84cb0886b095e530f932f9645342726',
       'product-draft-fence.sql':'c786513b2923ebd936cd6ab66ad5bcfda135939235430f083fd298f98cee7e69'}
ROOT=Path('/opt/lajur-private')


def _sql_files():
    result=[]
    for name,digest in FILES.items():
        path=ROOT/name
        if path.is_symlink() or not path.is_file():raise ValueError('QA authority source unavailable')
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('QA authority source unavailable')
        result.append(data.decode('utf-8'))
    return tuple(result)


def _identity_guards(conn):
    conn.execute("""CREATE FUNCTION lajur_identity.identity_company_guard() RETURNS trigger
      LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$ BEGIN
      IF session_user='lajur_identity_web' THEN RAISE EXCEPTION 'company mutation unavailable' USING ERRCODE='42501'; END IF;
      RETURN NULL; END $$""")
    conn.execute('REVOKE ALL ON FUNCTION lajur_identity.identity_company_guard() FROM PUBLIC')
    conn.execute('CREATE TRIGGER identity_company_guard BEFORE UPDATE ON lajur_identity.django_runtime_company FOR EACH STATEMENT EXECUTE FUNCTION lajur_identity.identity_company_guard()')
    conn.execute("""CREATE FUNCTION lajur_identity.auth_audit_guard() RETURNS trigger
      LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$ BEGIN
      IF session_user='lajur_identity_web' AND NEW.action LIKE 'manual_draft.%' THEN
      RAISE EXCEPTION 'draft audit unavailable' USING ERRCODE='42501'; END IF; RETURN NEW; END $$""")
    conn.execute('REVOKE ALL ON FUNCTION lajur_identity.auth_audit_guard() FROM PUBLIC')
    conn.execute('CREATE TRIGGER auth_audit_guard BEFORE INSERT ON lajur_identity.django_runtime_auditevent FOR EACH ROW EXECUTE FUNCTION lajur_identity.auth_audit_guard()')


def _install_once(conn,registry,sources,bundle,context=None):
    identity,actor_a,actor_b=_resolve_roles(registry,context)
    if conn.execute("SELECT pg_catalog.to_regnamespace('ledger') IS NOT NULL OR pg_catalog.to_regnamespace('lajur_ledger') IS NOT NULL").fetchone()!=(False,):
        raise ValueError('QA ledger scope unavailable')
    if conn.execute("SELECT count(*) FROM lajur_identity.django_migrations WHERE app='django_runtime' AND name IN ('0012_manual_journal_draft','0013_manualjournaldraft_archived_at')").fetchone()!=(2,):
        raise ValueError('QA migrations unavailable')
    for script in sources:conn.execute(script)
    _identity_guards(conn)
    # Enforce admission inside the same transaction even for direct SQL.
    conn.execute("""CREATE FUNCTION lajur_identity.enforce_draft_authority() RETURNS trigger
      LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$ BEGIN
      IF NOT EXISTS (SELECT 1 FROM lajur_identity.lock_draft_authority() f WHERE f.allowed
         AND f.company_id=NEW.company_id AND f.actor_id=lajur_private.current_actor()) THEN
        RAISE EXCEPTION 'draft authority unavailable' USING ERRCODE='42501'; END IF;
      RETURN NEW; END $$""")
    conn.execute('REVOKE ALL ON FUNCTION lajur_identity.enforce_draft_authority() FROM PUBLIC')
    conn.execute('CREATE TRIGGER draft_authority_enforced BEFORE INSERT OR UPDATE ON lajur_identity.django_runtime_manualjournaldraft FOR EACH ROW EXECUTE FUNCTION lajur_identity.enforce_draft_authority()')
    # These identity grants are distinct from the tenant-bound draft principals.
    for table in ('django_runtime_user','django_runtime_company','django_runtime_companyrole','django_runtime_membership',
                  'django_runtime_companyprofile','django_runtime_companyprofileversion','django_runtime_companylogo'):
        conn.execute(sql.SQL('GRANT SELECT ON lajur_identity.{} TO {}').format(sql.Identifier(table),sql.Identifier(identity)))
    conn.execute(sql.SQL('GRANT SELECT (membership_id,active) ON lajur_identity.django_runtime_hostedadminadmission TO {}').format(sql.Identifier(identity)))
    conn.execute(sql.SQL('GRANT UPDATE (last_login) ON lajur_identity.django_runtime_user TO {}').format(sql.Identifier(identity)))
    conn.execute(sql.SQL('GRANT UPDATE (id) ON lajur_identity.django_runtime_company TO {}').format(sql.Identifier(identity)))
    for table,privileges in (('django_session','SELECT,INSERT,UPDATE,DELETE'),('django_runtime_loginattempt','SELECT,INSERT,DELETE'),('django_runtime_auditevent','SELECT,INSERT')):
        conn.execute(sql.SQL('GRANT '+privileges+' ON lajur_identity.{} TO {}').format(sql.Identifier(table),sql.Identifier(identity)))
    for sequence in ('django_runtime_loginattempt_id_seq','django_runtime_auditevent_id_seq'):
        conn.execute(sql.SQL('GRANT USAGE ON SEQUENCE lajur_identity.{} TO {}').format(sql.Identifier(sequence),sql.Identifier(identity)))
    # Draft-only synthetic chart; it is not the canonical journal schema.
    conn.execute('CREATE SCHEMA ledger AUTHORIZATION postgres')
    conn.execute("COMMENT ON SCHEMA ledger IS 'lajur-qa-draft-only-synthetic-accounts-v1'")
    conn.execute('REVOKE ALL ON SCHEMA ledger FROM PUBLIC')
    conn.execute("CREATE FUNCTION ledger.current_company() RETURNS uuid LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$ SELECT lajur_private.current_company() $$")
    conn.execute('REVOKE ALL ON FUNCTION ledger.current_company() FROM PUBLIC')
    conn.execute('CREATE TABLE ledger.accounts(company_id uuid NOT NULL,id text NOT NULL,code text NOT NULL,name text NOT NULL,active integer NOT NULL CHECK(active IN (0,1)),PRIMARY KEY(company_id,id),UNIQUE(company_id,code))')
    conn.execute('ALTER TABLE ledger.accounts ENABLE ROW LEVEL SECURITY')
    conn.execute('ALTER TABLE ledger.accounts FORCE ROW LEVEL SECURITY')
    conn.execute(sql.SQL('CREATE POLICY company_scope ON ledger.accounts FOR SELECT TO {},{} USING(company_id=ledger.current_company())').format(sql.Identifier(actor_a),sql.Identifier(actor_b)))
    conn.execute('REVOKE ALL ON ledger.accounts FROM PUBLIC')
    for binding in registry.bindings:
        for account,code,label in (('qa-cash','100','Kas Demo'),('qa-expense','500','Beban Demo')):
            conn.execute('INSERT INTO ledger.accounts(company_id,id,code,name,active) VALUES(%s,%s,%s,%s,1)',(binding.company,account,code,label))
    for role in (actor_a,actor_b):
        ident=sql.Identifier(role)
        conn.execute(sql.SQL('GRANT USAGE ON SCHEMA ledger TO {}').format(ident))
        conn.execute(sql.SQL('GRANT EXECUTE ON FUNCTION ledger.current_company() TO {}').format(ident))
        conn.execute(sql.SQL('GRANT SELECT ON ledger.accounts TO {}').format(ident))
        conn.execute(sql.SQL('GRANT SELECT,INSERT ON lajur_identity.django_runtime_manualjournaldraft TO {}').format(ident))
        conn.execute(sql.SQL('GRANT UPDATE (date_text,description,lines,revision,updated_at,archived_at) ON lajur_identity.django_runtime_manualjournaldraft TO {}').format(ident))
        conn.execute(sql.SQL('GRANT EXECUTE ON FUNCTION lajur_identity.lock_draft_authority() TO {}').format(ident))
    conn.execute('CREATE TABLE lajur_private.draft_installation(singleton boolean PRIMARY KEY CHECK(singleton),target_id uuid NOT NULL,generation integer NOT NULL,bundle_sha256 text NOT NULL)')
    conn.execute('REVOKE ALL ON lajur_private.draft_installation FROM PUBLIC')
    conn.execute(sql.SQL('GRANT SELECT ON lajur_private.draft_installation TO {}').format(sql.Identifier(MIGRATOR)))
    conn.execute('INSERT INTO lajur_private.draft_installation VALUES(true,%s,%s,%s)',(registry.target_id,registry.generation,bundle))


def _verify(conn,registry,bundle,context=None):
    rows=conn.execute('SELECT target_id::text,generation,bundle_sha256 FROM lajur_private.draft_installation WHERE singleton IS TRUE').fetchall()
    if rows!=[(registry.target_id,registry.generation,bundle)]:raise ValueError('QA authority marker unavailable')
    from draft_catalog_guard import _expr
    meta=conn.execute("""SELECT c.relkind,r.rolname,c.relrowsecurity,
      EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
      FROM pg_catalog.pg_class c JOIN pg_catalog.pg_roles r ON r.oid=c.relowner
      WHERE c.oid='lajur_private.draft_installation'::pg_catalog.regclass""").fetchone()
    if meta!=('r','postgres',False,False):raise ValueError('QA authority marker unavailable')
    policies=conn.execute("""SELECT polname,polcmd,polpermissive,pg_catalog.pg_get_expr(polqual,polrelid),pg_catalog.pg_get_expr(polwithcheck,polrelid)
      FROM pg_catalog.pg_policy WHERE polrelid='lajur_identity.django_runtime_manualjournaldraft'::pg_catalog.regclass""").fetchall()
    company='company_id=lajur_private.current_company';actor='created_by_id=lajur_private.current_actor'
    expected={'draft_select':('r',company,None),'draft_insert':('a',None,company+'and'+actor),
              'draft_update':('w',company,company),'draft_delete':('d',company,None)}
    if len(policies)!=4:raise ValueError('QA draft policies unavailable')
    for name,cmd,permissive,qual,check in policies:
        if name not in expected or permissive is not True or (cmd,_expr(qual),_expr(check))!=expected.pop(name):raise ValueError('QA draft policies unavailable')
    accounts=conn.execute("""SELECT c.relkind,c.relrowsecurity,c.relforcerowsecurity,r.rolname
      FROM pg_catalog.pg_class c JOIN pg_catalog.pg_roles r ON r.oid=c.relowner
      WHERE c.oid='ledger.accounts'::pg_catalog.regclass""").fetchone()
    if accounts!=('r',True,True,'postgres'):raise ValueError('QA accounts unavailable')
    marker=conn.execute("SELECT pg_catalog.obj_description(oid,'pg_namespace') FROM pg_catalog.pg_namespace WHERE nspname='ledger'").fetchone()
    if marker!=('lajur-qa-draft-only-synthetic-accounts-v1',):raise ValueError('QA synthetic accounts marker unavailable')
    function=conn.execute("""SELECT p.prosrc,p.prosecdef,p.provolatile,r.rolname,p.proconfig,
      EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) x WHERE x.grantee=0 AND x.privilege_type='EXECUTE')
      FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
      WHERE p.oid=pg_catalog.to_regprocedure('ledger.current_company()')""").fetchone()
    if function is None or (function[0].strip(),*function[1:])!=('SELECT lajur_private.current_company()',False,'s','postgres',['search_path=pg_catalog'],False):
        raise ValueError('QA account scope function unavailable')
    account_policy=conn.execute("""SELECT polcmd,polpermissive,pg_catalog.pg_get_expr(polqual,polrelid),polwithcheck IS NULL,
      polroles=ARRAY[(SELECT oid FROM pg_catalog.pg_roles WHERE rolname=%s),(SELECT oid FROM pg_catalog.pg_roles WHERE rolname=%s)]::oid[]
      FROM pg_catalog.pg_policy WHERE polrelid='ledger.accounts'::pg_catalog.regclass""",tuple(_resolve_roles(registry,context)[1:])).fetchall()
    if len(account_policy)!=1 or (account_policy[0][0],account_policy[0][1],_expr(account_policy[0][2]),account_policy[0][3],account_policy[0][4])!=('r',True,'company_id=ledger.current_company',True,True):raise ValueError('QA accounts unavailable')
    for role in _resolve_roles(registry,context)[1:]:
        extra=conn.execute("""SELECT pg_catalog.has_function_privilege(%s,'ledger.current_company()','EXECUTE'),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid='ledger.accounts'::pg_catalog.regclass
            AND a.attnum>0 AND NOT a.attisdropped AND
            (pg_catalog.has_column_privilege(%s,a.attrelid,a.attname,'INSERT') OR
             pg_catalog.has_column_privilege(%s,a.attrelid,a.attname,'UPDATE') OR
             pg_catalog.has_column_privilege(%s,a.attrelid,a.attname,'REFERENCES'))),
          EXISTS(SELECT 1 FROM pg_catalog.pg_class c CROSS JOIN LATERAL
            pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x
            WHERE c.oid='ledger.accounts'::pg_catalog.regclass AND x.grantee=0)""",(role,)*4).fetchone()
        if extra!=(True,False,False):raise ValueError('QA accounts ACL unavailable')
        access=conn.execute("""SELECT pg_catalog.has_table_privilege(%s,'ledger.accounts','SELECT'),
          pg_catalog.has_table_privilege(%s,'ledger.accounts','INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
          pg_catalog.has_table_privilege(%s,'lajur_identity.django_runtime_manualjournaldraft','SELECT'),
          pg_catalog.has_table_privilege(%s,'lajur_identity.django_runtime_manualjournaldraft','INSERT'),
          pg_catalog.has_table_privilege(%s,'lajur_identity.django_runtime_manualjournaldraft','DELETE,TRUNCATE,TRIGGER,REFERENCES'),
          pg_catalog.has_function_privilege(%s,'lajur_identity.lock_draft_authority()','EXECUTE')""",(role,)*6).fetchone()
        if access!=(True,False,True,True,False,True):raise ValueError('QA draft ACL unavailable')
    # Refuse a replaced or disabled fence/audit function even when a marker exists.
    import re
    for function,owner,script in (('audit_draft_change','lajur_draft_auditor',1),('lock_draft_authority','lajur_draft_fence_owner',2),('lock_authority_writer','postgres',2)):
        match=re.search(r'CREATE FUNCTION lajur_identity\.'+function+r'\(\).*?AS \$function\$(.*?)\$function\$',_sql_files()[script],re.S)
        row=conn.execute("""SELECT p.prosrc,r.rolname,p.prosecdef,coalesce(p.proconfig @> ARRAY['search_path=pg_catalog'],false)
          FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
          WHERE p.oid=pg_catalog.to_regprocedure(%s)""",('lajur_identity.'+function+'()',)).fetchone()
        if not match or row!=(match.group(1),owner,function!='lock_authority_writer',True):raise ValueError('QA authority function unavailable')
    triggers=conn.execute("""SELECT tgname,tgenabled FROM pg_catalog.pg_trigger
       WHERE tgrelid='lajur_identity.django_runtime_manualjournaldraft'::pg_catalog.regclass
       AND tgname IN ('draft_audit_atomic','draft_authority_enforced') AND NOT tgisinternal ORDER BY tgname""").fetchall()
    if triggers!=[('draft_audit_atomic','O'),('draft_authority_enforced','O')]:raise ValueError('QA draft trigger unavailable')
    identity=_resolve_roles(registry,context)[0]
    access=conn.execute("""SELECT pg_catalog.has_table_privilege(%s,'lajur_identity.django_runtime_manualjournaldraft','SELECT,INSERT,UPDATE,DELETE,TRUNCATE'),
      pg_catalog.has_table_privilege(%s,'ledger.accounts','SELECT,INSERT,UPDATE,DELETE,TRUNCATE'),
      pg_catalog.has_table_privilege(%s,'lajur_identity.django_runtime_company','INSERT,UPDATE,DELETE,TRUNCATE'),
      pg_catalog.has_column_privilege(%s,'lajur_identity.django_runtime_company','id','UPDATE')""",(identity,)*4).fetchone()
    if access!=(False,False,False,True):raise ValueError('QA identity ACL unavailable')
    # Exact function sources are part of the signed installer; a marker alone
    # never authorizes adopting replaced identity or draft guard code.
    expected_sources={
      'identity_company_guard':" BEGIN\n      IF session_user='lajur_identity_web' THEN RAISE EXCEPTION 'company mutation unavailable' USING ERRCODE='42501'; END IF;\n      RETURN NULL; END ",
      'auth_audit_guard':" BEGIN\n      IF session_user='lajur_identity_web' AND NEW.action LIKE 'manual_draft.%' THEN\n      RAISE EXCEPTION 'draft audit unavailable' USING ERRCODE='42501'; END IF; RETURN NEW; END ",
      'enforce_draft_authority':" BEGIN\n      IF NOT EXISTS (SELECT 1 FROM lajur_identity.lock_draft_authority() f WHERE f.allowed\n         AND f.company_id=NEW.company_id AND f.actor_id=lajur_private.current_actor()) THEN\n        RAISE EXCEPTION 'draft authority unavailable' USING ERRCODE='42501'; END IF;\n      RETURN NEW; END "}
    for name,source in expected_sources.items():
        row=conn.execute("""SELECT p.prosrc,r.rolname,p.prosecdef,coalesce(p.proconfig @> ARRAY['search_path=pg_catalog'],false)
          FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_roles r ON r.oid=p.proowner WHERE p.oid=pg_catalog.to_regprocedure(%s)""",('lajur_identity.'+name+'()',)).fetchone()
        if row!=(source,'postgres',False,True):raise ValueError('QA identity guard unavailable')
    for name,table in (('identity_company_guard','django_runtime_company'),('auth_audit_guard','django_runtime_auditevent'),('draft_authority_enforced','django_runtime_manualjournaldraft')):
        row=conn.execute("""SELECT t.tgenabled,p.proname FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_proc p ON p.oid=t.tgfoid
          WHERE t.tgrelid=pg_catalog.to_regclass(%s) AND t.tgname=%s AND NOT t.tgisinternal""",('lajur_identity.'+table,name)).fetchall()
        fn='enforce_draft_authority' if name=='draft_authority_enforced' else name
        if row!=[('O',fn)]:raise ValueError('QA identity guard unavailable')
    for table in ('django_runtime_company','django_runtime_companyrole','django_runtime_membership','django_runtime_hostedadminadmission','django_runtime_user'):
        row=conn.execute("""SELECT t.tgenabled,p.proname FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_proc p ON p.oid=t.tgfoid
          WHERE t.tgrelid=pg_catalog.to_regclass(%s) AND t.tgname='draft_authority_writer_lock' AND NOT t.tgisinternal""",('lajur_identity.'+table,)).fetchall()
        if row!=[('O','lock_authority_writer')]:raise ValueError('QA authority lock unavailable')
    for role in _resolve_roles(registry,context)[1:]:
        for col in ('company_id','created_by_id','id'):
            if conn.execute("SELECT pg_catalog.has_column_privilege(%s,'lajur_identity.django_runtime_manualjournaldraft',%s,'UPDATE')",(role,col)).fetchone()!=(False,):raise ValueError('QA draft identity ACL unavailable')



def _install_verified(registry,admin,open_target,sources,context=None):
    specs=_specs(registry,context);bundle=hashlib.sha256(b''.join(x.encode('utf-8') for x in sources)).hexdigest()
    if not admin.autocommit or admin.info.host!=SOCKET or admin.info.port!=5432 or admin.execute('SELECT pg_catalog.pg_try_advisory_lock(%s)',(LOCK_ID,)).fetchone()!=(True,):raise ValueError('QA authority unavailable')
    try:
        if not _role_state(admin,registry,specs):raise ValueError('QA roles unavailable')
        _external_connect_denied(admin,specs,roles_exist=True)
        with open_target() as conn:
            if (conn.info.host!=SOCKET or conn.info.port!=5432 or conn.execute("SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num')").fetchone()!=(DATABASE,'postgres','postgres',True,'','180007')):
                raise ValueError('QA target unavailable')
            with conn.transaction():
                _verify_initialized(conn,registry,context)
                exists=conn.execute("SELECT pg_catalog.to_regclass('lajur_private.draft_installation') IS NOT NULL").fetchone()==(True,)
                if not exists:_install_once(conn,registry,sources,bundle,context)
                _verify(conn,registry,bundle,context)
    finally:admin.execute('SELECT pg_catalog.pg_advisory_unlock(%s)',(LOCK_ID,))


def install_first():
    """Install only after signed baseline proof on the fixed local QA socket."""
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from phase_evidence import verify_preinstall
    from socket_target_preflight import inspect_existing_socket
    sources=_sql_files();registry=load_server_registry();_assert_qa_registry(registry);verify_preinstall(registry,dict(os.environ))
    with psycopg.connect(host=SOCKET,port=5432,dbname='postgres',user='postgres',autocommit=True,connect_timeout=3) as admin:
        evidence=inspect_existing_socket(admin)
        if not evidence.socket_checks_passed or not evidence.pilot_database_exists or admin.info.host!=SOCKET or admin.info.port!=5432:raise ValueError('QA target unavailable')
        def target():return psycopg.connect(host=SOCKET,port=5432,dbname=DATABASE,user='postgres',autocommit=True,connect_timeout=3)
        _install_verified(registry,admin,target,sources)
