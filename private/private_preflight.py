"""Read-only QA private-listener planning and postcheck; never writes settings.

Call only in the designated DB container with two explicitly opened local
admin socket connections. Return values are necessary checks, not authority to
change a listener. No secrets or role metadata are printed.
"""
import ipaddress
import hashlib
import os
import pwd
import stat
import re
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path

HOST=None  # A separately verified Beta private host must be release-pinned.
CA_SHA256=None  # An independent Beta CA digest must also be release-pinned.
SOCKET='/var/run/postgresql'
DATABASE='lajur_pilot_qa'
MIGRATOR='lajur_qa_migrator'
NAME=re.compile(r'[a-z_][a-z0-9_]{0,62}\Z')
RESERVED=frozenset({'all','sameuser','samerole','samegroup','replication','postgres',MIGRATOR})
ULA=ipaddress.IPv6Network('fc00::/7')

@dataclass(frozen=True,repr=False)
class PrivatePlan:
    address: str
    hba: str
    apply_allowed: bool=False


def _binding(dns_records, interface_lines):
    """DNS must identify exactly one local non-loopback IPv6 ULA address."""
    addresses=set()
    for record in dns_records:
        try:address=ipaddress.IPv6Address(record)
        except (ValueError,TypeError):raise ValueError('private binding unavailable') from None
        if address not in ULA:raise ValueError('private binding unavailable')
        addresses.add(address)
    local=set()
    for line in interface_lines:
        fields=line.split()
        if len(fields)!=6 or not re.fullmatch(r'[0-9a-f]{32}',fields[0]):raise ValueError('private binding unavailable')
        if fields[-1]=='lo':continue
        try:local.add(ipaddress.IPv6Address(int(fields[0],16)))
        except (ValueError,TypeError):raise ValueError('private binding unavailable') from None
    if len(addresses)!=1 or not addresses.issubset(local):raise ValueError('private binding unavailable')
    return str(next(iter(addresses)))


def _roles(registry):
    if (type(HOST) is not str or re.fullmatch(r'[a-z0-9-]+\.railway\.internal',HOST) is None
        or not HOST.startswith('fixture-')
        or type(CA_SHA256) is not str or re.fullmatch(r'[0-9a-f]{64}',CA_SHA256) is None):
        raise ValueError('beta private TLS pins unavailable')
    # This allocator only provisions the original identity and draft roles.
    # Never accept a v2 report-capable registry while its reader ACLs and
    # matching ledger schema have not been installed and verified.
    if getattr(registry, 'reader_bindings', ()):
        raise ValueError('report reader installation unavailable')
    bindings=registry.bindings
    if (registry.target.host!=HOST or registry.target.ca_sha256!=CA_SHA256 or registry.target.port!=5432 or registry.target.database!=DATABASE
        or registry.identity_role!='lajur_identity_web' or len(bindings)!=2
        or len({b.actor for b in bindings})!=2 or len({b.company for b in bindings})!=2):
        raise ValueError('private roles unavailable')
    roles=(registry.identity_role,*(b.role for b in bindings))
    if len(set(roles))!=3 or any(not isinstance(r,str) or not NAME.fullmatch(r) or r in RESERVED for r in roles):
        raise ValueError('private roles unavailable')
    return roles


def _hba(roles):
    lines=['local all postgres peer',f'local {DATABASE} {MIGRATOR} scram-sha-256','local all all reject',
           'hostnossl all all 0.0.0.0/0 reject','hostnossl all all ::/0 reject']
    lines.extend(f'hostssl {DATABASE} {role} ::/0 scram-sha-256' for role in roles)
    lines.extend(('host all all 0.0.0.0/0 reject','host all all ::/0 reject'))
    return '\n'.join(lines)+'\n'


def _tls_material(expected):
    """Unprivileged postgres checks only the fixed existing volume material."""
    root=Path('/var/lib/postgresql/lajur-tls')
    try:
        if os.geteuid()!=pwd.getpwnam('postgres').pw_uid:raise ValueError
        info=root.lstat()
        if not stat.S_ISDIR(info.st_mode) or root.resolve()!=root or info.st_mode & 0o022:raise ValueError
        path=root/'root.crt'
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid not in (0,os.geteuid()) or info.st_mode&0o022 or not 0<info.st_size<=1048576:raise ValueError
            with os.fdopen(fd,'rb') as stream:
                fd=-1;data=stream.read(1048577)
        finally:
            if fd!=-1:os.close(fd)
        if hashlib.sha256(data).hexdigest()!=expected:raise ValueError
        subprocess.run(['/usr/local/bin/lajur-tls-preflight',HOST,str(root/'server.crt'),str(root/'server.key'),str(path)],
            env={'PATH':'/usr/local/bin:/usr/bin:/bin'},check=True,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        raise ValueError('private TLS material unavailable') from None


def prepare(admin_connection,target_connection):
    """Read real target metadata and produce an inert plan; never start TCP."""
    import psycopg
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from pilot_registry_installation import verify_recovery_proofs
    from phase_evidence import verify_postinstall
    from socket_target_preflight import inspect_existing_socket
    registry=load_server_registry();_assert_qa_registry(registry)
    if verify_recovery_proofs(registry) is not True:raise ValueError('private proof unavailable')
    verify_postinstall(registry,dict(os.environ))
    evidence=inspect_existing_socket(admin_connection)
    if not evidence.socket_checks_passed or not evidence.pilot_database_exists:raise ValueError('private target unavailable')
    from psycopg.pq import TransactionStatus
    if (not isinstance(target_connection,psycopg.Connection) or
        target_connection.info.transaction_status!=TransactionStatus.IDLE or
        admin_connection.info.transaction_status!=TransactionStatus.IDLE):raise ValueError('private target unavailable')
    if (target_connection.info.host!=SOCKET or target_connection.info.port!=5432
        or admin_connection.info.host!=SOCKET or admin_connection.info.port!=5432):
        raise ValueError('private target unavailable')
    roles=_roles(registry)
    _tls_material(registry.target.ca_sha256)
    with target_connection.transaction():
        target_connection.execute('SET TRANSACTION READ ONLY')
        row=target_connection.execute("""SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,
          current_setting('server_version_num'),current_setting('data_directory'),current_setting('listen_addresses'),
          pg_catalog.pg_get_userbyid(d.datdba) FROM pg_catalog.pg_database d WHERE d.datname=current_database()""").fetchone()
        if row!=(DATABASE,'postgres','postgres',True,'180007','/var/lib/postgresql/18/docker','',MIGRATOR):
            raise ValueError('private target unavailable')
        found=target_connection.execute("""SELECT r.rolname,r.rolcanlogin,r.rolsuper,r.rolbypassrls,r.rolcreatedb,
          r.rolcreaterole,r.rolreplication,r.rolinherit,
          EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid),
          COALESCE(r.rolpassword LIKE 'SCRAM-SHA-256$%%',false),
          pg_catalog.has_database_privilege(r.rolname,current_database(),'CONNECT'),
          pg_catalog.has_database_privilege(r.rolname,current_database(),'CREATE,TEMP')
          FROM pg_catalog.pg_authid r WHERE r.rolname=ANY(%s)""",(list(roles),)).fetchall()
        good={r[0] for r in found if tuple(r[1:])==(True,False,False,False,False,False,False,False,True,True,False)}
        if len(found)!=3 or good!=set(roles):raise ValueError('private roles unavailable')
        for b in registry.bindings:
            rows=target_connection.execute("""SELECT b.actor_id::text,b.company_id::text FROM lajur_private.principal_registry b
              JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=%s""",(b.role,)).fetchall()
            if rows!=[(b.actor,b.company)]:raise ValueError('private binding unavailable')
        # The marker's owner and privileges are checked for the actual web role.
        for role in roles:
            rows=target_connection.execute("""SELECT m.target_id::text,m.generation,c.relkind,c.relrowsecurity,r.rolcanlogin,r.rolsuper,r.rolbypassrls,
          pg_catalog.pg_has_role(%s,c.relowner,'MEMBER'),pg_catalog.has_table_privilege(%s,c.oid,'SELECT'),
          pg_catalog.has_table_privilege(%s,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES'),
          EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
            AND (pg_catalog.has_column_privilege(%s,c.oid,a.attname,'INSERT') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'UPDATE') OR pg_catalog.has_column_privilege(%s,c.oid,a.attname,'REFERENCES'))),
          (EXISTS(SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl,pg_catalog.acldefault('r',c.relowner))) x WHERE x.grantee=0)
           OR EXISTS(SELECT 1 FROM pg_catalog.pg_attribute a CROSS JOIN LATERAL pg_catalog.aclexplode(a.attacl) x WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND x.grantee=0))
          FROM lajur_private.deployment_identity m JOIN pg_catalog.pg_class c ON c.oid='lajur_private.deployment_identity'::pg_catalog.regclass
          JOIN pg_catalog.pg_roles r ON r.oid=c.relowner WHERE m.singleton IS TRUE""",(role,)*6).fetchall()
            if rows!=[(registry.target_id,registry.generation,'r',False,False,False,False,False,True,False,False,False)]:raise ValueError('private marker unavailable')
    dns={row[4][0] for row in socket.getaddrinfo(HOST,5432,socket.AF_INET6,socket.SOCK_STREAM)}
    address=_binding(dns,Path('/proc/net/if_inet6').read_text().splitlines())
    return PrivatePlan(address,_hba(roles))


def postcheck(identity_secret):
    """Check TLS connections and exact tenant principals; no writes or retry."""
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from pilot_registry_installation import verify_recovery_proofs
    from phase_evidence import verify_postinstall
    from standalone_target_registry import server_role
    from verified_standalone import _ledger_marker
    from draft_catalog_guard import check_necessary_draft_catalog
    registry=load_server_registry();_assert_qa_registry(registry);_roles(registry)
    if verify_recovery_proofs(registry) is not True:raise ValueError('private proof unavailable')
    verify_postinstall(registry,dict(os.environ))
    identity=server_role(registry.target,registry.identity_role,identity_secret).open_connection()
    try:
        with identity.transaction():
            if not identity.pgconn.ssl_in_use:raise ValueError('private TLS unavailable')
            if identity.execute('SELECT session_user,current_user,current_database()').fetchone()!=(registry.identity_role,registry.identity_role,DATABASE):
                raise ValueError('private identity unavailable')
            _ledger_marker(identity,registry)
    finally:identity.close()
    for binding in registry.bindings:
        conn=server_role(registry.target,binding.role,binding.secret).open_connection()
        try:
            with conn.transaction():
                if not conn.pgconn.ssl_in_use:raise ValueError('private TLS unavailable')
                row=conn.execute("SELECT session_user,current_user,current_database(),lajur_private.current_company()::text,lajur_private.current_actor()::text").fetchone()
                if row!=(binding.role,binding.role,DATABASE,binding.company,binding.actor):raise ValueError('private binding unavailable')
                _ledger_marker(conn,registry)
                check_necessary_draft_catalog(conn,binding.role,binding.company,binding.actor)
        finally:conn.close()
