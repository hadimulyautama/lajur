"""Read-only check of dedicated pilot database roles; never prints passwords.

The caller must already hold the installer's guarded local admin scope. This
is not provisioning and does not authorize network access or a TLS listener.
"""
from psycopg.pq import TransactionStatus
import allocate_qa
from dedicated_install_context import DedicatedContext


def check(admin,registry,context):
    if type(context) is not DedicatedContext or context.registry is not registry:
        raise ValueError('dedicated credentials unavailable')
    if (not admin.autocommit or admin.info.host!='/var/run/postgresql' or admin.info.port!=5432
        or admin.info.transaction_status!=TransactionStatus.IDLE):
        raise ValueError('dedicated credentials unavailable')
    roles=(allocate_qa.MIGRATOR,*context.roles_for(registry))
    with admin.transaction():
        admin.execute('SET TRANSACTION READ ONLY')
        context.check_session(admin,context.target.receipt,empty=False)
        rows=admin.execute("""SELECT r.rolname,r.rolcanlogin,r.rolinherit,r.rolsuper,r.rolcreatedb,r.rolcreaterole,
          r.rolreplication,r.rolbypassrls,
          EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.roleid=r.oid OR m.member=r.oid),
          COALESCE(r.rolpassword LIKE 'SCRAM-SHA-256$%%',false)
          FROM pg_catalog.pg_authid r WHERE r.rolname=ANY(%s)""",(list(roles),)).fetchall()
        if len(rows)!=len(roles) or set(rows)!={(role,True,False,False,False,False,False,False,False,True) for role in roles}:
            raise ValueError('dedicated credentials unavailable')
        context.recheck(context.target.receipt)
    return True
