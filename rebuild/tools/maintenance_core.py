"""Private maintenance core. Bounded hashes; source data/dumps remain on the DB service."""
import hashlib,json,os,pathlib,subprocess,time,tempfile
import psycopg
from psycopg import sql
PHYSICAL=('postgres','postgres','180007','/var/lib/postgresql/18/docker',True)
QUERIES = {'definitions': "SELECT 'table',c.relname::text,jsonb_build_array(pg_get_userbyid(c.relowner),c.relrowsecurity,c.relforcerowsecurity,c.reloptions) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND c.relkind IN('r','v','S','m','p','f')\n      UNION ALL SELECT 'function',p.proname||'('||pg_get_function_identity_arguments(p.oid)||')',jsonb_build_array(pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,md5(pg_get_functiondef(p.oid))) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'\n      UNION ALL SELECT 'trigger',c.relname||'.'||t.tgname,jsonb_build_array(t.tgenabled,pg_get_triggerdef(t.oid)) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur' AND NOT t.tgisinternal\n      UNION ALL SELECT 'policy',tablename||'.'||policyname,jsonb_build_array(permissive,roles,cmd,qual,with_check) FROM pg_policies WHERE schemaname='lajur'\n      UNION ALL SELECT 'view',viewname,jsonb_build_array(md5(definition)) FROM pg_views WHERE schemaname='lajur'\n      UNION ALL SELECT 'index',indexname,jsonb_build_array(indexdef) FROM pg_indexes WHERE schemaname='lajur'\n      UNION ALL SELECT 'constraint',c.relname||'.'||k.conname,jsonb_build_array(k.contype,k.condeferrable,k.condeferred,k.convalidated,k.conenforced,k.connoinherit,k.conislocal,k.coninhcount,k.conperiod,pg_get_constraintdef(k.oid,true)) FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'\n      UNION ALL SELECT 'sequence',c.relname::text,jsonb_build_array(format_type(s.seqtypid,NULL),s.seqstart,s.seqincrement,s.seqmin,s.seqmax,s.seqcache,s.seqcycle) FROM pg_sequence s JOIN pg_class c ON c.oid=s.seqrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'\n      UNION ALL SELECT 'column',c.relname||'.'||a.attname,jsonb_build_array(a.attnum,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attidentity,a.attgenerated,pg_get_expr(d.adbin,d.adrelid)) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped LEFT JOIN pg_attrdef d ON (d.adrelid,d.adnum)=(a.attrelid,a.attnum) WHERE n.nspname='lajur' ORDER BY 1,2,3", 'acl': 'WITH objs AS(\n      SELECT \'relation\' kind,c.relname::text name,coalesce(c.relacl,acldefault((CASE WHEN c.relkind=\'S\' THEN \'s\' ELSE \'r\' END)::"char",c.relowner)) acl FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=\'lajur\' AND c.relkind IN(\'r\',\'v\',\'S\',\'m\',\'p\',\'f\')\n      UNION ALL SELECT \'schema\',n.nspname,coalesce(n.nspacl,acldefault(\'n\',n.nspowner)) FROM pg_namespace n WHERE n.nspname=\'lajur\'\n      UNION ALL SELECT \'column\',c.relname||\'.\'||a.attname,a.attacl FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=\'lajur\' AND a.attnum>0 AND NOT a.attisdropped\n      UNION ALL SELECT \'function\',p.proname||\'(\'||pg_get_function_identity_arguments(p.oid)||\')\',coalesce(p.proacl,acldefault(\'f\',p.proowner)) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=\'lajur\'), nonempty AS MATERIALIZED (SELECT * FROM objs WHERE cardinality(acl)>0)\n      SELECT o.kind,o.name,coalesce(gr.rolname,\'PUBLIC\'),coalesce(ga.rolname,\'PUBLIC\'),a.privilege_type,a.is_grantable FROM nonempty o CROSS JOIN LATERAL aclexplode(o.acl) a LEFT JOIN pg_roles gr ON gr.oid=a.grantee LEFT JOIN pg_roles ga ON ga.oid=a.grantor ORDER BY 1,2,3,4,5,6'}

MUTEX = 714602983774
GLOBAL_OWNER = pathlib.Path('/var/lib/postgresql/lajur-maintenance/owner.json')
LOCALE_SQL = 'SELECT encoding,datlocprovider,datcollate,datctype,datlocale,daticurules,datcollversion FROM pg_database WHERE datname=%s'

class MaintenanceStopped(RuntimeError):
    pass


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def record(path, obj):
    """Atomic complete exclusive receipt; never truncate or overwrite history."""
    path = pathlib.Path(path)
    fd, temporary = tempfile.mkstemp(prefix='.'+path.name+'-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(obj, f, default=str, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.link(temporary, path)
        fsync_dir(path.parent)
    finally:
        os.unlink(temporary)
        fsync_dir(path.parent)


def connect(db='postgres', *, override=False, cleanup=False):
    options = '-c lock_timeout=5000 -c statement_timeout='+('5000' if cleanup else '30000')
    if override:
        options += ' -c default_transaction_read_only=off'
    return psycopg.connect(host='/var/run/postgresql', user='postgres', dbname=db,
                          autocommit=True, connect_timeout=3, options=options,
                          application_name='lajur-index32-operator')


def physical(c):
    if c.execute("SELECT current_database(),session_user,current_setting('server_version_num'),current_setting('data_directory'),inet_server_addr() IS NULL").fetchone() != PHYSICAL:
        raise MaintenanceStopped('Physical target mismatch')


def check_time(deadline):
    if time.monotonic() >= deadline:
        raise MaintenanceStopped('Maintenance cooperative time budget exceeded')


def mutex_owned(c):
    return c.execute("SELECT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND mode='ExclusiveLock' AND granted AND classid=%s::oid AND objid=%s::oid AND objsubid=1)", (MUTEX >> 32, MUTEX & 0xffffffff)).fetchone() == (True,)


def require_mutex(c):
    if not mutex_owned(c):
        raise MaintenanceStopped('Maintenance lease is not held by this connection')


def acquire_mutex(c, deadline=None):
    physical(c)
    while c.execute('SELECT pg_try_advisory_lock(%s)', (MUTEX,)).fetchone() != (True,):
        if deadline is None:
            raise MaintenanceStopped('Another maintenance lease is active')
        check_time(deadline)
        time.sleep(0.1)


def database_overrides(c):
    return c.execute("SELECT unnest(setconfig) FROM pg_db_role_setting WHERE setdatabase=(SELECT oid FROM pg_database WHERE datname='postgres') AND setrole=0 ORDER BY 1").fetchall()


def system_bindings41(c):
    """Registered System identities, raw actual role OIDs; never provision/rebind."""
    rows=c.execute("SELECT p.role_name::text,p.role_oid::bigint,p.pengguna_id::text,p.perusahaan_id::text,r.oid::bigint,u.jenis_subjek FROM lajur.eksekutor_perusahaan41 p LEFT JOIN pg_roles r ON r.rolname=p.role_name LEFT JOIN lajur.pengguna u ON u.id=p.pengguna_id ORDER BY p.role_name").fetchall()
    import re
    if any(not re.fullmatch(r'lajur_sistem_[a-z0-9_]{1,42}',x[0]) or x[1]!=x[4] or x[5]!='sistem' for x in rows):
        raise MaintenanceStopped('Registered System actual binding mismatch')
    names=[x[0] for x in rows]
    extra=c.execute("SELECT r.rolname FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid JOIN pg_roles r ON r.oid=m.member WHERE g.rolname='lajur_automation_executor' AND NOT(r.rolname=ANY(%s::text[]))",(names,)).fetchall()
    if extra:
        raise MaintenanceStopped('Unregistered System group member; do not guess drain scope')
    return [list(x[:4]) for x in rows]


def system_security41(c):
    """Verify existing41 least privilege and capture drift; never grants/ALTER."""
    group=c.execute("SELECT oid::bigint,rolcanlogin,rolinherit,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolconnlimit,rolvaliduntil::text,rolconfig FROM pg_roles WHERE rolname='lajur_automation_executor'").fetchone()
    if not group or any(group[1:8]):
        raise MaintenanceStopped('System executor group capability drift')
    if c.execute('SELECT EXISTS(SELECT FROM pg_auth_members WHERE member=%s)',(group[0],)).fetchone()!=(False,):
        raise MaintenanceStopped('System group inherits another role')
    # verify_pilot41 predicate + active LOGIN and direct manual35 denial.
    bad=c.execute("""SELECT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 p
        LEFT JOIN pg_roles r ON(r.oid,r.rolname)=(p.role_oid,p.role_name)
        LEFT JOIN lajur.pengguna u ON u.id=p.pengguna_id
        WHERE r.oid IS NULL OR u.id IS NULL OR u.jenis_subjek<>'sistem'OR u.aktif OR NOT r.rolinherit
        OR (p.aktif AND NOT r.rolcanlogin)
        OR r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolbypassrls OR r.rolreplication
        OR EXISTS(SELECT FROM lajur.keanggotaan WHERE pengguna_id=p.pengguna_id)
        OR EXISTS(SELECT FROM lajur.prinsipal WHERE role_oid=p.role_oid OR role_name=p.role_name)
        OR EXISTS(SELECT FROM pg_auth_members m WHERE m.member=r.oid AND(m.roleid<>%s OR m.admin_option OR m.set_option OR NOT m.inherit_option))
        OR NOT EXISTS(SELECT FROM pg_auth_members m WHERE m.member=r.oid AND m.roleid=%s)
        OR has_schema_privilege(r.oid,'lajur','CREATE')
        OR has_function_privilege(r.oid,'lajur.posting_draf(uuid,integer,date,uuid)','EXECUTE')
        OR has_function_privilege(r.oid,'lajur.simpan_biaya_dimuka40(uuid,integer,uuid,text,jsonb,uuid[],uuid)','EXECUTE')
        OR has_function_privilege(r.oid,'lajur.simpan_jurnal_manual35(uuid,integer,uuid,text,jsonb)','EXECUTE')
        OR EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relkind IN('r','p')AND has_table_privilege(r.oid,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE')))
        OR EXISTS(SELECT FROM pg_auth_members m WHERE m.roleid=%s AND NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 WHERE role_oid=m.member))""",(group[0],group[0],group[0])).fetchone()
    if bad!=(False,):
        raise MaintenanceStopped('System least-privilege or active LOGIN contract drift')
    roles=c.execute("SELECT p.role_name::text,p.role_oid::bigint,p.pengguna_id::text,p.perusahaan_id::text,p.aktif,u.jenis_subjek,u.aktif,r.rolcanlogin,r.rolinherit,r.rolsuper,r.rolcreatedb,r.rolcreaterole,r.rolreplication,r.rolbypassrls,r.rolconnlimit,r.rolvaliduntil::text,r.rolconfig FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON(r.oid,r.rolname)=(p.role_oid,p.role_name) JOIN lajur.pengguna u ON u.id=p.pengguna_id ORDER BY p.role_name").fetchall()
    memberships=c.execute("SELECT m.oid::bigint,m.roleid::bigint,m.member::bigint,m.grantor::bigint,m.admin_option,m.inherit_option,m.set_option FROM pg_auth_members m WHERE m.member=%s OR m.roleid=%s OR m.member IN(SELECT role_oid FROM lajur.eksekutor_perusahaan41) ORDER BY m.member,m.roleid,m.grantor,m.oid",(group[0],group[0])).fetchall()
    return json.loads(json.dumps(dict(group=list(group),roles=[list(x)for x in roles],memberships=[list(x)for x in memberships])))


def application_roles41(c):
    return ('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(x[0] for x in system_bindings41(c)))


def freeze(c, out, operation, deadline):
    system_before=system_bindings41(c)
    security_before=system_security41(c)
    app_roles=('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(x[0] for x in system_before))
    physical(c)
    require_mutex(c)
    if database_overrides(c) != []:
        raise MaintenanceStopped('Existing database override; do not take over')
    if c.execute("SELECT count(*) FROM pg_db_role_setting s CROSS JOIN LATERAL unnest(s.setconfig)x WHERE s.setrole<>0 AND x LIKE 'default_transaction_read_only=%'").fetchone() != (0,):
        raise MaintenanceStopped('Role database readonly override present')
    if c.execute("SELECT count(*) FROM pg_roles r CROSS JOIN LATERAL unnest(r.rolconfig)x WHERE (r.rolname LIKE 'lajur_pilot_%%' OR r.rolname=ANY(%s::text[])) AND x LIKE 'default_transaction_read_only=%%'",(list(app_roles),)).fetchone() != (0,):
        raise MaintenanceStopped('Pilot role readonly override present')
    own = dict(operation=operation, prior=[], physical=PHYSICAL, out=str(out.resolve()), status='PREPARED')
    record(GLOBAL_OWNER, own)  # Durable claim also survives a lost mutex connection.
    record(out/'freeze-prepared.json', own)
    check_time(deadline)
    c.execute('ALTER DATABASE postgres SET default_transaction_read_only=on')
    cutoff = c.execute('SELECT clock_timestamp()').fetchone()[0]
    drain_deadline = min(deadline, time.monotonic()+20)
    while c.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='postgres' AND (usename LIKE 'lajur_pilot_%%' OR usename=ANY(%s::text[])) AND backend_start<=%s", (list(app_roles),cutoff)).fetchone() != (0,):
        check_time(drain_deadline)
        time.sleep(0.2)
    for role in app_roles:
        check_time(deadline)
        with connect() as fresh:
            fresh.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
            if fresh.execute('SHOW transaction_read_only').fetchone() != ('on',):
                raise MaintenanceStopped('Fresh connection is not readonly')
    system_after=system_bindings41(c)
    security_after=system_security41(c)
    if system_after!=system_before:
        raise MaintenanceStopped('System actor/company/raw-OID binding changed while draining')
    if security_after!=security_before:
        raise MaintenanceStopped('System capability/group/membership signature changed while draining')
    record(out/'frozen.json', dict(operation=operation, status='FROZEN', prior=[], cutoff=cutoff, old_app_sessions=0, application_roles=list(app_roles), system_bindings_before=system_before, system_bindings_after_drain=system_after, system_security_before=security_before, system_security_after_drain=security_after))


def _release_claim(out, own):
    target = out/'ownership-released.json'
    if target.exists():
        if json.loads(target.read_text()) != own:
            raise MaintenanceStopped('Released ownership receipt mismatch')
    else:
        os.link(GLOBAL_OWNER, target)
        fsync_dir(out)
    if json.loads(GLOBAL_OWNER.read_text()) != own:
        raise MaintenanceStopped('Global maintenance owner changed')
    GLOBAL_OWNER.unlink()  # The original inode/history remains under the owned run.
    fsync_dir(GLOBAL_OWNER.parent)


def _unfreeze_locked(c, out, operation):
    physical(c)
    require_mutex(c)
    closed = out/'unfreeze.json'
    if not GLOBAL_OWNER.exists():
        if closed.exists() and json.loads(closed.read_text()).get('operation') == operation:
            return dict(status='OWN_FREEZE_ALREADY_RELEASED_NO_MUTATION', operation=operation)
        if (out/'freeze-prepared.json').exists():
            raise MaintenanceStopped('Missing global ownership claim; do not guess')
        return dict(status='NO_OWNED_FREEZE')
    own = json.loads(GLOBAL_OWNER.read_text())
    if own.get('operation') != operation or own.get('out') != str(out.resolve()):
        return dict(status='FOREIGN_MAINTENANCE_NO_MUTATION')
    if own.get('prior') != [] or tuple(own.get('physical', [])) != PHYSICAL:
        raise MaintenanceStopped('Freeze ownership receipt mismatch')
    now = database_overrides(c)
    result = dict(operation=operation, status='UNFROZEN', prior=[], restored='no database-specific override')
    if closed.exists():
        if json.loads(closed.read_text()) != result or now != []:
            raise MaintenanceStopped('Own freeze already released; current state changed')
    else:
        if now == [('default_transaction_read_only=on',)]:
            c.execute('ALTER DATABASE postgres RESET default_transaction_read_only')
        elif now != []:
            raise MaintenanceStopped('Unexpected override; reconcile without overwrite')
        with connect(cleanup=True) as fresh:
            if fresh.execute('SHOW transaction_read_only').fetchone() != ('off',):
                raise MaintenanceStopped('Readonly still enabled outside this operation')
        record(closed, result)
    _release_claim(out, own)
    return result


def unfreeze(out, operation, connection=None):
    """Source-independent cleanup; durable token prevents an old rescue releasing a new freeze."""
    out = pathlib.Path(out)
    if connection is not None and not connection.closed:
        try:
            connection.execute("SET statement_timeout='5s'")
            connection.execute("SET lock_timeout='5s'")
            return _unfreeze_locked(connection, out, operation)
        except psycopg.Error:
            connection.close()
    deadline = time.monotonic()+15
    with connect(override=True, cleanup=True) as fresh:
        acquire_mutex(fresh, min(deadline, time.monotonic()+5))
        return _unfreeze_locked(fresh, out, operation)


def read_snapshot(c, deadline):
    with c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        c.execute("SET LOCAL lock_timeout='5s'")
        c.execute("SET LOCAL statement_timeout='30s'")
        return snapshot(c, deadline)


def run_pg(argv, out, label, deadline, *, data=None, stdout=None, env=None):
    check_time(deadline)
    with (out/(label+'-stderr.private')).open('xb') as err:
        os.chmod(err.name, 0o600)
        return subprocess.run(argv, input=data, stdout=stdout if stdout is not None else subprocess.DEVNULL,
                              stderr=err, env=env, check=True, timeout=max(0.1, deadline-time.monotonic()))


def restore_state(c, name):
    return c.execute("SELECT d.oid,pg_get_userbyid(d.datdba),d.datallowconn,shobj_description(d.oid,'pg_database') FROM pg_database d WHERE d.datname=%s", (name,)).fetchone()


def quarantine_restore(out, operation, restore_name):
    """Reconcile through a new bounded connection, never CREATE again or DROP."""
    intent = json.loads((out/'restore-create-intent.json').read_text())
    if intent['operation'] != operation or intent['name'] != restore_name or intent['prior_exists'] is not False:
        raise MaintenanceStopped('Restore creation intent mismatch')
    stamp = 'lajur-index32-backup:'+operation
    with connect(override=True, cleanup=True) as fresh:
        physical(fresh)
        state = restore_state(fresh, restore_name)
        if state is None:
            return dict(status='RESTORE_ABSENT_NO_MUTATION')
        oid, owner, allowed, comment = state
        observed_path = out/'restore-create-observed.json'
        observed = json.loads(observed_path.read_text()) if observed_path.exists() else None
        owned = owner == 'postgres' and (comment == stamp or observed is not None and observed['oid'] == oid and observed['operation'] == operation)
        if not owned:
            if owner == 'postgres' and allowed is False:
                return dict(status='RESTORE_ALREADY_QUARANTINED_CREATION_IDENTITY_UNCONFIRMED_NO_MUTATION', oid=oid)
            raise MaintenanceStopped('Ambiguous restore ownership; do not alter an unknown database')
        with fresh.transaction():
            fresh.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(restore_name)))
            fresh.execute(sql.SQL('ALTER DATABASE {} ALLOW_CONNECTIONS false').format(sql.Identifier(restore_name)))
        if restore_state(fresh, restore_name)[2] is not False:
            raise MaintenanceStopped('Restore quarantine failed')
        return dict(status='RESTORE_QUARANTINED', oid=oid, operation=operation)


def backup_restore(c, out, restore_name, expected_modules, operation, deadline, *, expected_tables=94):
    physical(c)
    require_mutex(c)
    if database_overrides(c) != [('default_transaction_read_only=on',)]:
        raise MaintenanceStopped('Backup requires the owned freeze')
    if c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall() != [tuple(x) for x in expected_modules]:
        raise MaintenanceStopped('Backup source registry mismatch')
    if not restore_name.startswith('lajur_restore_indeks32') or len(restore_name) > 63:
        raise MaintenanceStopped('Restore identifier outside owned prefix')
    if restore_state(c, restore_name) is not None:
        raise MaintenanceStopped('Restore target exists; inspect outcome without retry')
    locale = c.execute(LOCALE_SQL, ('postgres',)).fetchone()
    template = c.execute(LOCALE_SQL, ('template0',)).fetchone()
    actual = c.execute("SELECT pg_database_collation_actual_version(oid) FROM pg_database WHERE datname='postgres'").fetchone()[0]
    # template0 normally has no recorded version. CREATE DATABASE computes the
    # new version from the provider; never stamp a version or alter the source.
    if locale[:-1] != template[:-1] or locale[-1] != actual or template[-1] not in (None, actual):
        raise MaintenanceStopped('Source/template0 locale differs or recorded source version is stale')
    archive = out/'source-frozen.dump'
    with c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        c.execute("SET LOCAL lock_timeout='5s'")
        c.execute("SET LOCAL statement_timeout='30s'")
        exported = c.execute('SELECT pg_export_snapshot()').fetchone()[0]
        before = snapshot(c, deadline)
        if len(before['tables']) != expected_tables or len(before['sequences']) != 3:
            raise MaintenanceStopped('Backup footprint mismatch')
        with archive.open('xb') as f:
            os.chmod(archive, 0o600)
            run_pg(['/usr/lib/postgresql/18/bin/pg_dump', '-w', '-h', '/var/run/postgresql', '-U', 'postgres', '-d', 'postgres', '-Fc', '--lock-wait-timeout=5s', '--snapshot='+exported], out, 'dump', deadline, stdout=f)
            f.flush()
            os.fsync(f.fileno())
        fsync_dir(out)
        if snapshot(c, deadline) != before:
            raise MaintenanceStopped('Source changed within backup snapshot')
    with archive.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    run_pg(['/usr/lib/postgresql/18/bin/pg_restore', '-l', str(archive)], out, 'archive-list', deadline)
    record(out/'restore-create-intent.json', dict(operation=operation, name=restore_name, prior_exists=False, initial_allow_connections=False, physical=PHYSICAL))
    try:
        check_time(deadline)
        # Even a lost successful CREATE response leaves an inaccessible, empty DB.
        c.execute(sql.SQL('CREATE DATABASE {} TEMPLATE template0 ALLOW_CONNECTIONS false').format(sql.Identifier(restore_name)))
        oid, owner, allowed, comment = restore_state(c, restore_name)
        if owner != 'postgres' or allowed is not False:
            raise MaintenanceStopped('New restore identity mismatch')
        record(out/'restore-create-observed.json', dict(operation=operation, name=restore_name, oid=oid))
        with c.transaction():
            c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(restore_name)))
            c.execute(sql.SQL('COMMENT ON DATABASE {} IS {}').format(sql.Identifier(restore_name), sql.Literal('lajur-index32-backup:'+operation)))
            c.execute(sql.SQL('ALTER DATABASE {} ALLOW_CONNECTIONS true').format(sql.Identifier(restore_name)))
        run_pg(['/usr/lib/postgresql/18/bin/pg_restore', '-w', '-h', '/var/run/postgresql', '-U', 'postgres', '--exit-on-error', '--single-transaction', '-d', restore_name, str(archive)], out, 'restore', deadline)
        with connect(restore_name) as restored:
            if read_snapshot(restored, deadline) != before:
                raise MaintenanceStopped('Isolated restore differs from source')
        if read_snapshot(c, deadline) != before:
            raise MaintenanceStopped('Source changed while frozen; halt before migration')
        for role in application_roles41(c):
            if c.execute("SELECT has_database_privilege(%s,%s,'CONNECT')", (role, restore_name)).fetchone() != (False,):
                raise MaintenanceStopped('Restore tenant CONNECT unexpectedly available')
    finally:
        q = quarantine_restore(out, operation, restore_name)
        record(out/'restore-quarantine.json', q)
    record(out/'snapshot-before.json', before)
    summary = dict(status='PASS_INTERNAL_BACKUP_RESTORE', sha256=digest, bytes=archive.stat().st_size,
                   tables=expected_tables, sequences=3, restore_database=restore_name, restore_quarantined=True,
                   scope='same-cluster; dump/data stay internal; bounded hashes; actual principal bindings checked; not cloud/PITR/lost-volume recovery')
    record(out/'backup-summary.json', summary)
    return before, summary


def frozen_operation(out, operation, expected_modules, callback=None, *, budget_seconds=90,
                     restore_name='lajur_restore_indeks32', preflight=None, expected_tables=94):
    """Cooperative deadline plus per-step timeouts; not a hard OS-failure wall-clock SLA."""
    out = pathlib.Path(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    deadline = time.monotonic()+budget_seconds
    result = dict(operation=operation, status='STARTED', phase='PREFLIGHT')
    record(out/'operation-started.json', result)
    control = None
    lease_acquired = False
    try:
        control = connect(override=True)
        acquire_mutex(control)  # Unused key774; installer771/772 and login773 remain independent.
        lease_acquired = True
        if control.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall() != [tuple(x) for x in expected_modules]:
            raise MaintenanceStopped('Expected source registry mismatch')
        if preflight is not None:
            check_time(deadline)
            preflight(control)
        usage = control.execute("SELECT pg_database_size('postgres')").fetchone()[0]
        fs = os.statvfs('/var/lib/postgresql')
        if fs.f_bavail*fs.f_frsize < max(512*1024*1024, 5*usage+256*1024*1024):
            raise MaintenanceStopped('Insufficient existing volume headroom')
        freeze(control, out, operation, deadline)
        result['phase'] = 'BACKUP_RESTORE'
        before, backup = backup_restore(control, out, restore_name, expected_modules, operation, deadline, expected_tables=expected_tables)
        result['backup'] = backup
        if callback is not None:
            result['phase'] = 'CALLBACK'
            check_time(deadline)
            result['callback'] = callback(control, before, out, deadline)
        result.update(status='PASS', phase='COMPLETED')
    except BaseException as exc:
        result.update(status='FAILED', error_type=type(exc).__name__)
        raise
    finally:
        try:
            result['cleanup'] = unfreeze(out, operation, connection=control) if lease_acquired else dict(status='NO_OWNED_LEASE_OR_FREEZE')
            if (out/'freeze-prepared.json').exists() and result['cleanup']['status'] not in ('UNFROZEN', 'OWN_FREEZE_ALREADY_RELEASED_NO_MUTATION'):
                raise MaintenanceStopped('Owned freeze release not confirmed')
        except BaseException as exc:
            result.update(status='CLEANUP_FAILED', cleanup_error_type=type(exc).__name__)
            raise
        finally:
            if control is not None:
                control.close()
            record(out/'operation-finished.json', result)
    return result

def snapshot(c, deadline):
    """Same bounded algorithm already tested at1m; no giant JSON string aggregate."""
    c.execute('SET LOCAL search_path=pg_catalog')
    c.execute("SET LOCAL TimeZone='UTC'")
    result = dict(tables={}, sequences={}, definitions=None, acl=None,
                  data_hash_algorithm='sha256 lengthprefix UTF8 PGJSONB orderedPK cursor4096 UTC; all columns raw role_oid preserved with completeactualbindingcheck')
    result['database_locale'] = list(c.execute(LOCALE_SQL, (c.info.dbname,)).fetchone())
    tables = c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' ORDER BY tablename").fetchall()
    for i, (table,) in enumerate(tables):
        check_time(deadline)
        keys = c.execute("SELECT a.attname FROM pg_index i CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY k(attnum,n) JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=k.attnum WHERE i.indrelid=%s::regclass AND i.indisprimary ORDER BY k.n", ('lajur.'+table,)).fetchall()
        order = sql.SQL(',').join(sql.Identifier(k) for k, in keys) if keys else sql.SQL('to_jsonb(t)::text')
        value = sql.SQL('to_jsonb(t)::text')
        query = sql.SQL('SELECT {} FROM lajur.{} t ORDER BY {}').format(value, sql.Identifier(table), order)
        digest = hashlib.sha256()
        count = 0
        with c.cursor(name='operator_fp_'+str(i)) as cur:
            cur.itersize = 4096
            cur.execute(query)
            for (raw,) in cur:
                data = raw.encode()
                digest.update(len(data).to_bytes(8, 'big'))
                digest.update(data)
                count += 1
                if count % 4096 == 0:
                    check_time(deadline)
        result['tables'][table] = dict(count=count, sha256=digest.hexdigest(), order='PK' if keys else 'JSONBtext_sorted')
    for (name,) in c.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur' ORDER BY sequencename"):
        result['sequences'][name] = list(c.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone())
    result['definitions'] = c.execute(QUERIES['definitions']).fetchall()
    result['acl'] = c.execute(QUERIES['acl']).fetchall()
    if c.execute('SELECT count(*)>0 AND bool_and(p.role_oid IS NOT NULL AND r.oid IS NOT NULL AND p.role_oid=r.oid) FROM lajur.prinsipal p LEFT JOIN pg_roles r ON r.rolname=p.role_name').fetchone() != (True,):
        raise MaintenanceStopped('Principal actual role binding mismatch')
    system_bindings41(c)  # Validate System raw OIDs alongside historical human principal bindings.
    system_security41(c)
    return json.loads(json.dumps(result))

