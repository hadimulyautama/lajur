"""Read-only necessary (not sufficient) PostgreSQL pilot catalog checks.

Unregistered review code; a successful check never sets readiness. It checks a
single existing, server-bound ledger connection and does not accept a DSN.
"""
from dataclasses import dataclass
from uuid import UUID
from psycopg.pq import TransactionStatus
from server_role_resolver import _check_connection

# Product pilot baseline only; its presence does not imply migration completeness.
_LEDGER=frozenset(('users','accounts','contacts','documents','journal_entries','journal_lines',
                  'idempotency_keys','company','tenant_metadata','number_counters',
                  'configuration_records','audit_events','sessions','document_logo_blobs',
                  'ledger_company_profile_versions','ledger_company_profile_projection','financial_document_parties',
                  'products','import_batches','source_records','assets','inventory_items','asset_profiles','contact_control_accounts'))
_IDENTITY=frozenset(('django_runtime_company','django_runtime_membership','django_runtime_companyrole',
                    'django_runtime_hostedadminadmission','django_runtime_user'))
_LEDGER_QUERY='''SELECT c.relname,c.relkind,c.relrowsecurity,c.relforcerowsecurity,
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
 pg_catalog.has_table_privilege(current_user,c.oid,'TRIGGER')
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_ledger' AND c.relname=ANY(%s)'''
# The application currently issues ordinary ledger DML. Until an audited database
# writer replaces it, require *no* effective mutation rights anywhere in the
# ledger schema. This is an intentional hard hold, not an enabling ACL.
_LEDGER_DML_QUERY="""SELECT count(*),coalesce(bool_or(
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER') OR
 pg_catalog.has_table_privilege(current_user,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER') OR
 EXISTS (SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
 AND (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT') OR
      pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE') OR
      pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'REFERENCES')))),false)
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_ledger' AND c.relkind IN ('r','p')"""
_IDENTITY_QUERY='''SELECT c.relname,pg_catalog.has_table_privilege(current_user,c.oid,'INSERT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'UPDATE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'DELETE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'TRUNCATE'),
 EXISTS (SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0
   AND NOT a.attisdropped AND (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE')
   OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT')
   OR pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'SELECT')))
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_identity' AND c.relname=ANY(%s)'''

_FENCE_QUERY="""SELECT p.prosecdef,p.provolatile,p.pronargs,
 (p.proconfig @> ARRAY['search_path=pg_catalog']),
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),
 pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 r.rolsuper,r.rolbypassrls,r.rolcanlogin,
 pg_catalog.pg_get_function_result(p.oid)
 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
 WHERE n.nspname='lajur_identity' AND p.proname='lock_manual_post'"""
_EXPECTED_FENCE=(True,'v',0,True,False,True,False,False,False,False,
                 'TABLE(actor_id uuid, company_id uuid, ledger_role name, backend_pid integer, allowed boolean)')

_REGISTRY_QUERY="""SELECT c.relkind,
 pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),
 pg_catalog.has_table_privilege(current_user,c.oid,'SELECT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'INSERT'),
 pg_catalog.has_table_privilege(current_user,c.oid,'UPDATE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'DELETE'),
 pg_catalog.has_table_privilege(current_user,c.oid,'TRUNCATE'),
 EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND
  (pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'SELECT') OR
   pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'INSERT') OR
   pg_catalog.has_column_privilege(current_user,c.oid,a.attname,'UPDATE'))),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) a WHERE a.grantee=0),
 EXISTS(SELECT 1 FROM pg_catalog.pg_trigger t WHERE t.tgrelid=c.oid AND t.tgname='principal_no_rebind'
        AND t.tgenabled='O' AND NOT t.tgisinternal AND t.tgtype::integer=27)
 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_private' AND c.relname='principal_registry'"""
_ACTOR_QUERY='SELECT lajur_private.current_actor()::text'
_PRINCIPAL_FUNCTION_QUERY="""SELECT p.proname,p.prosecdef,p.provolatile,p.pronargs,
 (p.proconfig @> ARRAY['search_path=pg_catalog']),
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),
 pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 r.rolsuper,r.rolbypassrls,r.rolcanlogin,pg_catalog.pg_get_function_result(p.oid)
 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
 WHERE n.nspname='lajur_private' AND p.proname IN ('current_company','current_actor')"""
_EXPECTED_PRINCIPAL_FUNCTION=(True,'s',0,True,False,True,False,False,False,False,'uuid')
_BINDING_LOCK_QUERY="""SELECT p.prosecdef,p.provolatile,p.pronargs,
 (p.proconfig @> ARRAY['search_path=pg_catalog']),
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),
 pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 r.rolsuper,r.rolbypassrls,r.rolcanlogin,pg_catalog.pg_get_function_result(p.oid),
 p.proowner=c.relowner
 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
 JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname='principal_registry' AND c.relkind='r'
 WHERE n.nspname='lajur_private' AND p.proname='lock_current_binding'"""
_EXPECTED_BINDING_LOCK=(True,'v',0,True,False,True,False,False,False,False,'uuid',True)
_HELPER_QUERY="""SELECT p.prosecdef,p.provolatile,p.pronargs,
 (p.proconfig @> ARRAY['search_path=pg_catalog']),
 pg_catalog.pg_has_role(current_user,p.proowner,'MEMBER'),
 pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE'),
 EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl,pg_catalog.acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
 r.rolsuper,r.rolbypassrls,r.rolcanlogin,pg_catalog.pg_get_function_result(p.oid)
 FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
 WHERE n.nspname='lajur_ledger' AND p.proname='journal_company_guard'
 AND pg_catalog.oidvectortypes(p.proargtypes)='uuid'"""
_EXPECTED_REGISTRY=('r',False,False,False,False,False,False,False,False,True)
_EXPECTED_HELPER=(False,'v',1,True,False,True,False,False,False,False,'void')

@dataclass(frozen=True)
class CatalogEvidence:
    necessary_checks_passed: bool
    readiness: bool = False


def check_necessary_catalog(connection,role,company,actor):
 """Check catalog with a real connection in a bounded read-only snapshot.

 This is only a negative/necessary gate, never proof of complete ACL, policies,
 authoritative target, migration equivalence, actor isolation or writer locks.
 Caller owns the connection; no SQL result or credentials are returned.
 """
 began=False
 try:
  if (not isinstance(role,str) or not role or not isinstance(company,str) or str(UUID(company))!=company
      or not isinstance(actor,str) or str(UUID(actor))!=actor):raise ValueError
  _check_connection(connection,role,company)
  pid=connection.info.backend_pid
  if type(pid) is not int or pid<=0:raise ValueError
  connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');began=True
  if connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  rows=connection.execute(_LEDGER_QUERY,(list(sorted(_LEDGER)),)).fetchall()
  if len(rows)!=len(_LEDGER) or {row[0] for row in rows}!=_LEDGER:raise ValueError
  if any(tuple(row[1:])!=('r',True,True,False,False) for row in rows):raise ValueError
  rows=connection.execute(_LEDGER_DML_QUERY).fetchall()
  if len(rows)!=1 or tuple(rows[0])!=(220,False):raise ValueError
  rows=connection.execute(_IDENTITY_QUERY,(list(sorted(_IDENTITY)),)).fetchall()
  if len(rows)!=len(_IDENTITY) or {row[0] for row in rows}!=_IDENTITY:raise ValueError
  if any(tuple(row[1:])!=(False,False,False,False,False,False) for row in rows):raise ValueError
  rows=connection.execute(_REGISTRY_QUERY).fetchall()
  if len(rows)!=1 or tuple(rows[0])!=_EXPECTED_REGISTRY:raise ValueError
  rows=connection.execute(_PRINCIPAL_FUNCTION_QUERY).fetchall()
  if len(rows)!=2 or {row[0] for row in rows}!={'current_company','current_actor'} or any(tuple(row[1:])!=_EXPECTED_PRINCIPAL_FUNCTION for row in rows):raise ValueError
  if tuple(connection.execute(_ACTOR_QUERY).fetchone() or ())!=(actor,):raise ValueError
  rows=connection.execute(_BINDING_LOCK_QUERY).fetchall()
  if len(rows)!=1 or tuple(rows[0])!=_EXPECTED_BINDING_LOCK:raise ValueError
  rows=connection.execute(_HELPER_QUERY).fetchall()
  if len(rows)!=1 or tuple(rows[0])!=_EXPECTED_HELPER:raise ValueError
  rows=connection.execute(_FENCE_QUERY).fetchall()
  if len(rows)!=1 or tuple(rows[0])!=_EXPECTED_FENCE:raise ValueError
  if connection.info.backend_pid!=pid or connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  connection.execute('ROLLBACK');began=False
  return CatalogEvidence(True)
 except Exception:
  raise ValueError('Pilot catalog unavailable') from None
 finally:
  if began:
   try:connection.execute('ROLLBACK')
   except Exception:
    try:connection.close()
    except Exception:pass
