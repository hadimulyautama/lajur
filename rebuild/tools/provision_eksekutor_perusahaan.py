"""Explicit administrative provisioning of System subjects, never run at startup.

The release operator supplies a sealed company/password manifest over a private
channel. This helper does not discover targets, generate passwords, connect to a
host, modify human credentials, enable schedulers, or post financial events.
"""
import os
from uuid import UUID,uuid5
from psycopg import sql
NAMESPACE=UUID('578c97d2-f1d8-461b-9f49-adabacb8e2c9')

def identity(company):
    company=UUID(str(company))
    return uuid5(NAMESPACE,'lajur/system/'+str(company)),'lajur_sistem_'+company.hex

def provision(connection,company,password,*,enable=False,fixture_database=None):
    company=UUID(str(company));actor,role=identity(company)
    if type(password)is not str or len(password)<32 or any(ord(v)<33 or ord(v)>126 for v in password):
        raise ValueError('Credential Sistem tidak sah.')
    if type(enable)is not bool:raise ValueError('Status Sistem tidak sah.')
    database_name='postgres'
    if fixture_database is not None:
        # Root must attest the exact owned Docker clone ID and approved labels
        # before calling this fixture-only branch. No authentication is faked.
        if type(fixture_database)is not str or fixture_database!='sales56_fixture':
            raise ValueError('Database fixture tidak disetujui.')
        if any(name.startswith('RAILWAY_')for name in os.environ):
            raise ValueError('Provisioning fixture tidak tersedia di environment Railway.')
        database_name=fixture_database
        if connection.execute("SELECT session_user,current_user,current_database(),inet_server_addr()IS NULL,r.rolsuper FROM pg_roles r WHERE rolname=session_user").fetchone()!=('postgres','postgres',database_name,True,True):
            raise ValueError('Provisioning fixture hanya melalui socket postgres yang sah.')
    elif connection.execute("SELECT session_user,current_database(),inet_server_addr()IS NULL,r.rolsuper FROM pg_roles r WHERE rolname=session_user").fetchone()!=('postgres','postgres',True,True):
        raise ValueError('Provisioning hanya melalui socket administrasi yang sah.')
    with connection.transaction():
        connection.execute('SELECT pg_advisory_xact_lock(%s)',(714602983771,))
        if not connection.execute('SELECT 1 FROM lajur.perusahaan WHERE id=%s',(company,)).fetchone():raise ValueError('Perusahaan tidak tersedia.')
        existing=connection.execute('SELECT pengguna_id,role_name,role_oid,aktif FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=%s',(company,)).fetchone()
        if existing:
            if existing[:2]!=(actor,role)or existing[3]!=enable:raise ValueError('Binding sudah ada dengan keadaan berbeda; periksa manifest.')
            got=connection.execute('SELECT oid,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolinherit FROM pg_roles WHERE rolname=%s',(role,)).fetchone()
            if got!=(existing[2],True,False,False,False,False,False,True):raise ValueError('Role yang sudah ada berbeda.')
            # A replay never resets a credential. Verify transport separately.
            return dict(actor=str(actor),role=role,oid=existing[2],created=False,enabled=enable)
        if connection.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone()or connection.execute('SELECT 1 FROM lajur.pengguna WHERE id=%s',(actor,)).fetchone():
            raise ValueError('Identitas sudah terpakai tanpa registry; tidak diambil alih.')
        # Verifiers are secrets too; suppress statement/error SQL logging only
        # within this explicit provisioning transaction, as in the pilot installer.
        connection.execute("SET LOCAL log_statement='none'")
        connection.execute("SET LOCAL log_min_error_statement='fatal'")
        # Store only a SCRAM verifier in PostgreSQL, not a plaintext role command.
        verifier=connection.pgconn.encrypt_password(password.encode(),role.encode(),b'scram-sha-256').decode()
        connection.execute(sql.SQL('CREATE ROLE {} LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 4 PASSWORD {}').format(sql.Identifier(role),sql.Literal(verifier)))
        connection.execute(sql.SQL('GRANT lajur_automation_executor TO {} WITH ADMIN FALSE, INHERIT TRUE, SET FALSE').format(sql.Identifier(role)))
        connection.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(database_name),sql.Identifier(role)))
        connection.execute('SET LOCAL ROLE lajur_pilot_owner')
        connection.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash,aktif,jenis_subjek)VALUES(%s,%s,'!system-no-human-login',false,'sistem')",(actor,'sistem+'+company.hex+'@lajur.invalid'))
        connection.execute('INSERT INTO lajur.eksekutor_perusahaan41(perusahaan_id,pengguna_id,role_name,role_oid,aktif)SELECT %s,%s,rolname,oid,%s FROM pg_roles WHERE rolname=%s',(company,actor,enable,role))
        oid=connection.execute('SELECT role_oid FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=%s',(company,)).fetchone()[0]
    return dict(actor=str(actor),role=role,oid=oid,created=True,enabled=enable)
