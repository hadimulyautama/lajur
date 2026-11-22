"""Disposable build fixture installer; not an installer for a hosted database."""
from django.db import transaction
from django.db.migrations.executor import MigrationExecutor
from django.core.management import call_command

MIGRATIONS=('0011_hostedadminadmission_consolecompanybinding_and_more',
            '0012_manual_journal_draft','0013_manualjournaldraft_archived_at')
MARKER='11111111-1111-4111-8111-111111111111'


def check_target(connection):
    if connection.vendor!='postgresql':raise ValueError('fixture target unavailable')
    with connection.cursor() as cur:
        cur.execute("SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,current_setting('server_version_num'),current_schema()")
        if tuple(cur.fetchone() or ())!=('lajur_draft_fixture','lajur_fixture_migrator','lajur_fixture_migrator',True,'180007','lajur_identity'):
            raise ValueError('fixture target unavailable')


def install_schema(connection):
    check_target(connection)
    for migration in MIGRATIONS:
        MigrationExecutor(connection).migrate([('django_runtime',migration)])
    call_command('migrate',verbosity=0,interactive=False)
    with connection.cursor() as cur:
        cur.execute("SELECT count(*) FROM django_migrations WHERE app='django_runtime' AND name IN (%s,%s)",MIGRATIONS[1:])
        if cur.fetchone()!=(2,):raise ValueError('fixture migrations unavailable')


def install_marker(connection):
    check_target(connection)
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("SELECT pg_catalog.to_regclass('lajur_private.fixture_target_marker')")
            if cur.fetchone()[0] is None:
                cur.execute("CREATE TABLE lajur_private.fixture_target_marker (singleton boolean PRIMARY KEY CHECK (singleton), target_id uuid NOT NULL, generation integer NOT NULL CHECK (generation=1))")
                cur.execute('INSERT INTO lajur_private.fixture_target_marker(singleton,target_id,generation) VALUES (true,%s,1)',(MARKER,))
            cur.execute("SELECT pg_catalog.pg_get_userbyid(c.relowner),c.relkind FROM pg_catalog.pg_class c WHERE c.oid='lajur_private.fixture_target_marker'::pg_catalog.regclass")
            if cur.fetchone()!=('lajur_fixture_migrator','r'):raise ValueError('fixture marker owner unavailable')
            cur.execute('SELECT singleton,target_id::text,generation FROM lajur_private.fixture_target_marker')
            if cur.fetchall()!=[(True,MARKER,1)]:raise ValueError('fixture marker unavailable')
