"""One-shot SCRAM provisioning for the verified disposable pilot only.

The entrypoint must already hold the guarded socket/admin scope. Never log a
password or verifier. Existing credentials are rejected rather than replaced.
Each role update is part of one transaction; exceptions roll it all back.
"""
import re
from psycopg import sql
from psycopg.pq import TransactionStatus
import allocate_qa
from dedicated_install_context import DedicatedContext

_PASSWORD=re.compile(r'[A-Za-z0-9_-]{24,256}\Z')
_VERIFIER=re.compile(r'SCRAM-SHA-256\$[0-9]{4,8}:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+:[A-Za-z0-9+/=]+\Z')


def provision(admin,registry,context,values):
    if (type(context) is not DedicatedContext or context.registry is not registry or type(values) is not dict
        or not admin.autocommit or admin.info.host!='/var/run/postgresql' or admin.info.port!=5432
        or admin.info.transaction_status!=TransactionStatus.IDLE):
        raise ValueError('dedicated role credentials unavailable')
    roles=(allocate_qa.MIGRATOR,*context.roles_for(registry))
    passwords=(values.get('LAJUR_QA_MIGRATOR_PASSWORD'),values.get('LAJUR_PILOT_IDENTITY_PASSWORD'),
               *(binding.secret() for binding in registry.bindings))
    if len(roles)!=4 or len(passwords)!=4 or any(type(p) is not str or not _PASSWORD.fullmatch(p) for p in passwords):
        raise ValueError('dedicated role credentials unavailable')
    if len(set(passwords))!=4:raise ValueError('dedicated role credentials unavailable')
    with admin.transaction():
        # A live query logger can disclose a password verifier. Refuse if an
        # extension or preload hook can independently observe statements, and
        # disable PostgreSQL's own statement/duration logging in this transaction.
        admin.execute("SET LOCAL log_statement='none'")
        admin.execute("SET LOCAL log_min_duration_statement=-1")
        admin.execute("SET LOCAL log_min_duration_sample=-1")
        admin.execute("SET LOCAL log_statement_sample_rate=0")
        admin.execute("SET LOCAL log_duration=off")
        admin.execute("SET LOCAL log_min_error_statement='PANIC'")
        logging=admin.execute("""SELECT current_setting('log_statement'),current_setting('log_min_duration_statement'),
          current_setting('log_min_duration_sample'),current_setting('log_statement_sample_rate'),current_setting('log_duration'),
          current_setting('log_min_error_statement'),current_setting('shared_preload_libraries'),
          current_setting('session_preload_libraries'),current_setting('local_preload_libraries')""").fetchone()
        if tuple(logging or ())!=('none','-1','-1','0','off','panic','','',''):
            raise ValueError('dedicated logging controls unavailable')
        if admin.execute("SELECT count(*) FROM pg_catalog.pg_extension WHERE extname<>'plpgsql'").fetchone()!=(0,):
            raise ValueError('dedicated logging controls unavailable')
        rows=admin.execute("""SELECT r.rolname,r.rolcanlogin,r.rolinherit,r.rolsuper,r.rolcreatedb,r.rolcreaterole,
          r.rolreplication,r.rolbypassrls,
          EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.roleid=r.oid OR m.member=r.oid),
          r.rolpassword IS NULL FROM pg_catalog.pg_authid r WHERE r.rolname=ANY(%s)""",(list(roles),)).fetchall()
        if len(rows)!=4 or set(rows)!={(role,True,False,False,False,False,False,False,False,True) for role in roles}:
            raise ValueError('dedicated role credentials unavailable')
        # libpq computes the salted SCRAM verifier locally. No plaintext
        # password is sent as SQL or a command-line argument.
        verifiers=[]
        for role,password in zip(roles,passwords,strict=True):
            raw=admin.pgconn.encrypt_password(password.encode('ascii'),role.encode('ascii'),b'scram-sha-256')
            if type(raw) is not bytes:raise ValueError('dedicated role credentials unavailable')
            verifier=raw.decode('ascii')
            if len(verifier)>512 or not _VERIFIER.fullmatch(verifier):raise ValueError('dedicated role credentials unavailable')
            verifiers.append(verifier)
        context.recheck(context.target.receipt)
        for role,verifier in zip(roles,verifiers,strict=True):
            admin.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(role),sql.Literal(verifier)))
        result=admin.execute("""SELECT count(*) FROM pg_catalog.pg_authid WHERE rolname=ANY(%s)
          AND rolpassword LIKE 'SCRAM-SHA-256$%%'""",(list(roles),)).fetchone()
        if result!=(4,):raise ValueError('dedicated role credentials unavailable')
        context.recheck(context.target.receipt)
    return True
