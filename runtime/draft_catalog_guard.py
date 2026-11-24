"""Read-only necessary draft checks; passing does not authorize hosted use."""
from psycopg.pq import TransactionStatus

_RELATIONS = """SELECT c.relname,c.relkind,c.relrowsecurity,c.relforcerowsecurity,
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
 pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'INSERT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'UPDATE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'DELETE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'TRUNCATE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'TRIGGER')
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_identity' AND c.relname IN
 ('django_runtime_manualjournaldraft','django_runtime_auditevent')"""
_POLICIES = """SELECT p.polname,p.polcmd,p.polpermissive,
 pg_catalog.pg_get_expr(p.polqual,p.polrelid),pg_catalog.pg_get_expr(p.polwithcheck,p.polrelid)
 FROM pg_catalog.pg_policy p WHERE p.polrelid=
 'lajur_identity.django_runtime_manualjournaldraft'::pg_catalog.regclass"""
_ROLE = """SELECT session_user,current_user,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
 r.rolcreatedb,r.rolcreaterole,r.rolreplication,
 EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE member=r.oid),
 pg_catalog.has_schema_privilege(current_user,'lajur_identity','CREATE')
 FROM pg_catalog.pg_roles r WHERE r.rolname=current_user"""
_COLUMNS = """SELECT a.attname,pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE')
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
 WHERE n.nspname='lajur_identity' AND c.relname='django_runtime_manualjournaldraft'"""
_PUBLIC = """SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_identity' AND c.relname IN ('django_runtime_manualjournaldraft','django_runtime_auditevent')
 AND (EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
 OR EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a CROSS JOIN LATERAL pg_catalog.aclexplode(a.attacl) x
           WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND x.grantee=0))"""
_AUDIT_TRIGGER = """SELECT t.tgenabled,t.tgtype::integer,p.prosecdef,p.provolatile,p.pronargs,
 (p.proconfig @> ARRAY['search_path=pg_catalog']), r.rolname,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE roleid=r.oid OR member=r.oid)
 FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_proc p ON p.oid=t.tgfoid
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 WHERE t.tgrelid='lajur_identity.django_runtime_manualjournaldraft'::pg_catalog.regclass
 AND t.tgname='draft_audit_atomic' AND NOT t.tgisinternal AND n.nspname='lajur_identity' AND p.proname='audit_draft_change'"""
_AUDIT_COLUMNS = """SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
 WHERE n.nspname='lajur_identity' AND c.relname='django_runtime_auditevent'
 AND (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT')
 OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE')
 OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'SELECT'))"""
_DRAFT_FENCE = """SELECT p.prosecdef,p.provolatile,p.pronargs,(p.proconfig @> ARRAY['search_path=pg_catalog']),
 r.rolname,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) x WHERE x.grantee=0 AND x.privilege_type='EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members WHERE roleid=r.oid OR member=r.oid),pg_catalog.pg_get_function_result(p.oid)
 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
 WHERE n.nspname='lajur_identity' AND p.proname='lock_draft_authority'"""
_WRITER_LOCKS = """SELECT n.nspname,c.relname,t.tgenabled,t.tgtype::integer,p.prosecdef,
 (p.proconfig @> ARRAY['search_path=pg_catalog']),
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),pg_catalog.has_table_privilege(current_user,c.oid,'TRIGGER')
 FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid=t.tgrelid
 JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace JOIN pg_catalog.pg_proc p ON p.oid=t.tgfoid
 JOIN pg_catalog.pg_namespace pn ON pn.oid=p.pronamespace
 WHERE t.tgname='draft_authority_writer_lock' AND NOT t.tgisinternal
 AND pn.nspname='lajur_identity' AND p.proname='lock_authority_writer'"""
_ACCOUNTS = """SELECT c.relkind,c.relrowsecurity,c.relforcerowsecurity,
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
 pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
 EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
   AND (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT')
     OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE')
     OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'REFERENCES'))),
 (SELECT count(*) FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attname IN ('id','code','name','company_id','active')
   AND a.attnum>0 AND NOT a.attisdropped AND pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'SELECT'))
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_ledger' AND c.relname='accounts'"""
_ACCOUNT_POLICIES = """SELECT p.polcmd,p.polpermissive,pg_catalog.pg_get_expr(p.polqual,p.polrelid),
 pg_catalog.pg_get_expr(p.polwithcheck,p.polrelid) FROM pg_catalog.pg_policy p
 WHERE p.polrelid='lajur_ledger.accounts'::pg_catalog.regclass"""


def _expr(value):
    return None if value is None else ''.join(c for c in value.lower() if not c.isspace() and c not in '()')


def check_necessary_draft_catalog(conn, role, company, actor):
    """Check a bound connection inside its existing fenced transaction."""
    try:
        pid=conn.info.backend_pid
        if type(pid) is not int or pid<=0 or conn.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
        row=conn.execute(_ROLE).fetchone()
        if tuple(row or ())!=(role,role,True,False,False,False,False,False,False,False):raise ValueError
        if tuple(conn.execute('SELECT lajur_private.current_company()::text, lajur_private.current_actor()::text').fetchone() or ())!=(company,actor):raise ValueError
        rows=conn.execute(_RELATIONS).fetchall()
        mapped={row[0]:tuple(row[1:]) for row in rows}
        if len(rows)!=2 or mapped.get('django_runtime_manualjournaldraft') != ('r',True,True,False,True,True,False,False,False,False):raise ValueError
        audit=mapped.get('django_runtime_auditevent')
        if audit is None or audit[0]!='r' or audit[3:]!=(False,False,False,False,False,False,False):raise ValueError
        if tuple(conn.execute(_AUDIT_COLUMNS).fetchone() or ())!=(0,):raise ValueError
        triggers=conn.execute(_AUDIT_TRIGGER).fetchall()
        if len(triggers)!=1 or tuple(triggers[0])!=('O',21,True,'v',0,True,'lajur_draft_auditor',False,False,False,False,False,False,False):raise ValueError
        fences=conn.execute(_DRAFT_FENCE).fetchall()
        if len(fences)!=1 or tuple(fences[0])!=(True,'v',0,True,'lajur_draft_fence_owner',False,False,False,False,True,False,False,
            'TABLE(actor_id uuid, company_id uuid, ledger_role name, backend_pid integer, allowed boolean)'):raise ValueError
        locks=conn.execute(_WRITER_LOCKS).fetchall()
        expected_locks={('lajur_identity',name) for name in ('django_runtime_company','django_runtime_companyrole',
            'django_runtime_membership','django_runtime_hostedadminadmission','django_runtime_user')}
        expected_locks.add(('lajur_private','principal_registry'))
        if len(locks)!=6 or {(row[0],row[1]) for row in locks}!=expected_locks or any(tuple(row[2:])!=('O',62,False,True,False,False) for row in locks):raise ValueError
        if tuple(conn.execute(_ACCOUNTS).fetchone() or ())!=('r',True,True,False,False,False,5):raise ValueError
        account_policies=conn.execute(_ACCOUNT_POLICIES).fetchall()
        if len(account_policies)!=1:raise ValueError
        command,permissive,qual,check=account_policies[0]
        if command!='*' or permissive is not True or _expr(qual)!='company_id=lajur_private.current_company' or _expr(check)!='company_id=lajur_private.current_company':raise ValueError
        columns=dict(conn.execute(_COLUMNS).fetchall())
        required={'date_text','description','lines','revision','updated_at','archived_at'}
        if not required.issubset(columns) or {k for k,v in columns.items() if v}!=required:raise ValueError
        if tuple(conn.execute(_PUBLIC).fetchone() or ())!=(0,):raise ValueError
        company='company_id=lajur_private.current_company'
        actor='created_by_id=lajur_private.current_actor'
        expected={'draft_select':('r',company,None),'draft_insert':('a',None,company+'and'+actor),
                  'draft_update':('w',company,company),'draft_delete':('d',company,None)}
        policies=conn.execute(_POLICIES).fetchall()
        if len(policies)!=len(expected):raise ValueError
        for name,cmd,permissive,qual,check in policies:
            if name not in expected or permissive is not True or (cmd,_expr(qual),_expr(check))!=expected.pop(name):raise ValueError
        if expected:raise ValueError
        if conn.info.backend_pid!=pid or conn.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
    except Exception:
        raise ValueError('Draft catalog unavailable') from None
