"""QA-only Django migration step; never invoked by web or on import.

The target marker and migration principal must already exist. This module does
not create databases, roles, credentials, ledger tables, admissions or grants.
"""
import hashlib
import importlib
import json
from pathlib import Path

GRAPH_SHA='42fd860d0ef6852e2d53f295c59fb455fb1e8296232bcc99e730cfeef19bb8d8'
MIGRATOR='lajur_qa_migrator'
DATABASE='lajur_pilot_qa'
SOCKET='/var/run/postgresql'
PORT=5432
ROOTS=(('django_runtime','0013_manualjournaldraft_archived_at'),
       ('auth','0012_alter_user_first_name_max_length'),
       ('contenttypes','0002_remove_content_type_name'),
       ('sessions','0001_initial'))


def check_graph():
    """Validate dependency graph and migration module bytes without a connection."""
    import django
    from django.db.migrations.loader import MigrationLoader
    file=Path(__file__).with_name('migration-graph.json')
    if file.is_symlink():raise ValueError('migration graph unavailable')
    raw=file.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=GRAPH_SHA:raise ValueError('migration graph unavailable')
    expected=json.loads(raw)
    if (expected.get('format')!='lajur-draft-django-graph-v1' or
        django.get_version()!=expected.get('django_version') or
        set(map(tuple,expected.get('roots',[])))!=set(ROOTS)):
        raise ValueError('migration graph unavailable')
    loader=MigrationLoader(None,ignore_no_migrations=False)
    nodes=sorted({n for root in ROOTS for n in loader.graph.forwards_plan(root)})
    rows=[]
    for app,name in nodes:
        module=importlib.import_module(loader.disk_migrations[(app,name)].__module__)
        path=Path(module.__file__)
        if path.is_symlink():raise ValueError('migration graph unavailable')
        rows.append({'app':app,'name':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                     'parents':sorted([list(p.key) for p in loader.graph.node_map[(app,name)].parents if p.key in nodes])})
    if rows!=expected.get('nodes'):raise ValueError('migration graph unavailable')
    return frozenset(nodes)


def _target(connection,registry):
    if connection.vendor!='postgresql' or not connection.in_atomic_block:raise ValueError('QA target unavailable')
    if registry.target.database!=DATABASE:raise ValueError('QA target unavailable')
    # The privileged bootstrap pins data_directory. This role independently
    # checks its configured and actual libpq Unix socket and port.
    info=getattr(getattr(connection,'connection',None),'info',None)
    configured=getattr(connection,'settings_dict',{})
    if (info is None or info.host!=SOCKET or info.port!=PORT or
        configured.get('HOST')!=SOCKET or str(configured.get('PORT'))!=str(PORT)):
        raise ValueError('QA target unavailable')
    with connection.cursor() as cur:
        cur.execute("""SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,
          current_setting('server_version_num'),current_setting('listen_addresses'),
          current_schema(),r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,r.rolreplication,
          pg_catalog.pg_get_userbyid(d.datdba)
          FROM pg_catalog.pg_roles r JOIN pg_catalog.pg_database d ON d.datname=current_database()
          WHERE r.rolname=session_user""")
        if tuple(cur.fetchone() or ())!=(DATABASE,MIGRATOR,MIGRATOR,True,'180007','','lajur_identity',
                                           False,False,False,False,False,MIGRATOR):
            raise ValueError('QA target unavailable')
        from verified_standalone import _MARKER_SQL,_marker
        cur.execute(_MARKER_SQL)
        rows=cur.fetchall()
        if len(rows)!=1:raise ValueError('QA target unavailable')
        _marker(rows[0],registry)


def install():
    """Upgrade only after both existing recovery and postinstall proofs."""
    nodes=check_graph()
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from pilot_registry_installation import verify_recovery_proofs
    from phase_evidence import verify_postinstall
    import os
    registry=load_server_registry();_assert_qa_registry(registry)
    if verify_recovery_proofs(registry) is not True:raise ValueError('QA recovery proof unavailable')
    verify_postinstall(registry,dict(os.environ))
    _install_verified(registry,nodes)


def install_first():
    """First install requires independently signed baseline backup/restore."""
    nodes=check_graph()
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from phase_evidence import verify_preinstall
    import os
    registry=load_server_registry();_assert_qa_registry(registry)
    verify_preinstall(registry,dict(os.environ))
    _install_verified(registry,nodes)


def _install_verified(registry,nodes):
    from django.db import connection,transaction
    from django.db.migrations.executor import MigrationExecutor
    if connection.in_atomic_block:raise ValueError('QA transaction unavailable')
    with transaction.atomic():
        _target(connection,registry)
        executor=MigrationExecutor(connection)
        if set(executor.loader.applied_migrations)-nodes:raise ValueError('unexpected installed migration')
        plan=executor.migration_plan(ROOTS)
        if any(reverse or (m.app_label,m.name) not in nodes for m,reverse in plan):
            raise ValueError('unexpected migration plan')
        executor.migrate(ROOTS)
        after=MigrationExecutor(connection)
        if not nodes.issubset(after.loader.applied_migrations):raise ValueError('migration verification unavailable')
