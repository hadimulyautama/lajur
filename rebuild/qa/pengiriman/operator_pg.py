"""Focused Pengiriman46 operator rehearsal on the already-owned GitHub PostgreSQL fixture.

No business-flow cases are copied here. The immutable maintenance core and the
module46 official renderer own freeze, backup/restore, migration and cleanup.
The caller supplies its existing Docker transport, connection and ExitStack.
"""
from contextlib import ExitStack
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
IMAGE = 'postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
CORE_SHA = '50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
NAMESPACE = '/var/lib/postgresql/lajur-release-pengiriman46'


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def _native_startup_source():
    # No frozen45 code or hash is rewritten here. The selected frozen module
    # supplies its own exact catalogue expectations for the actual schema.
    return """import hashlib,json,pathlib,sys,psycopg
sys.path.insert(0,'/app')
from app.verify_pilot import verify
from app import pengiriman_startup46 as shipment,dp_pemesanan_startup45 as dp,pemesanan_startup44 as order,penawaran_startup43 as quote,otomasi_perusahaan_startup41 as system
schema=int(sys.argv[1])
if schema not in(45,46):raise AssertionError('Unexpected native schema')
sources=[(pathlib.Path('/app/migrations')/name).read_bytes()for name in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
def require(ok,message):
 if not ok:raise AssertionError(message)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as conn:
 def positive():
  with conn.transaction():
   conn.execute('SET TRANSACTION READ ONLY');conn.execute("SET LOCAL statement_timeout='15s'");conn.execute("SET LOCAL lock_timeout='2s'")
   require(conn.execute('SHOW transaction_read_only').fetchone()==('on',),'Verifier transaction is not read-only')
   require(verify(conn,sources)is True,'Actual startup verifier rejected installation')
   selected=shipment.expected_system_catalogue(conn)
   require((selected is None)==(schema==45),'Wrong shipment startup footprint for schema')
   expected=dp.expected_system_catalogue(conn)if selected is None else selected
   actual=conn.execute(system.CATALOG).fetchone()[0]
   require(expected==(dp.SYSTEM_AFTER if schema==45 else shipment.SYSTEM_AFTER)and actual==expected,'Frozen System catalogue differs')
   observed={}
   for name,query,before,after in(
    ('dp45',dp.CATALOG,dp.EXPECTED,shipment.DP_AFTER),
    ('order44',order.CATALOG,dp.ORDER_AFTER,shipment.ORDER_AFTER),
    ('quote43',quote.CATALOG,order.QUOTE_AFTER,shipment.QUOTE_AFTER),
    ('stock34',dp.STOCK_CATALOG,dp.STOCK_AFTER,shipment.STOCK_AFTER),
    ('number37',dp.NUMBER_CATALOG,dp.NUMBER_AFTER,shipment.NUMBER_AFTER)):
    observed[name]=conn.execute(query).fetchone()[0]
    require(observed[name]==(before if schema==45 else after),'Frozen catalogue differs: '+name)
   observed['shipment46']=conn.execute(shipment.CATALOG).fetchone()[0]if schema==46 else None
   require(schema==45 or observed['shipment46']==shipment.EXPECTED,'Shipment46 frozen catalogue differs')
   return dict(system_catalogue=actual,expected_system_catalogue=expected,catalogues=observed,read_only=True,listen_addresses=conn.execute('SHOW listen_addresses').fetchone()[0])
 def must_reject(label):
  try:verify(conn,sources)
  except ValueError:return
  raise AssertionError('Startup verifier accepted '+label)
 result=positive()
 with conn.transaction(force_rollback=True):
  if schema==45:conn.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(shipment.VERSION,shipment.MIGRATION_SHA))
  else:conn.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(shipment.VERSION,))
  must_reject('partial shipment46 marker/footprint')
 require(positive()==result,'Startup verifier changed after partial rollback')
 if schema==45:
  with conn.transaction(force_rollback=True):
   conn.execute("CREATE FUNCTION lajur._isian_pengiriman46(jsonb)RETURNS integer LANGUAGE sql AS 'SELECT 1'")
   must_reject('private-only shipment46 function')
  require(positive()==result,'Startup verifier changed after private-function rollback')
 else:
  with conn.transaction(force_rollback=True):
   conn.execute('GRANT EXECUTE ON FUNCTION lajur._isian_pengiriman46(jsonb)TO PUBLIC')
   must_reject('tampered shipment46 ACL')
  require(positive()==result,'Startup verifier changed after ACL rollback')
  with conn.transaction(force_rollback=True):
   conn.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',('0'*64,shipment.VERSION))
   must_reject('wrong shipment46 marker')
  require(positive()==result,'Startup verifier changed after wrong own marker rollback')
 for contract in(quote,order,dp):
  for corruption in('missing','wrong-sha'):
   with conn.transaction(force_rollback=True):
    if corruption=='missing':conn.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(contract.VERSION,))
    else:conn.execute('UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi=%s',('0'*64,contract.VERSION))
    must_reject(corruption+' prerequisite '+contract.VERSION)
   require(positive()==result,'Startup verifier changed after prerequisite rollback')
 names=('verify_pilot.py','pengiriman_startup46.py','dp_pemesanan_startup45.py','pemesanan_startup44.py','penawaran_startup43.py','otomasi_perusahaan_startup41.py')
 result.update(status='PASS_ACTUAL_NATIVE_STARTUP_FUNCTION',schema=schema,partial46_denied=True,private_only46_denied=(schema==45),acl_tamper_denied=(schema==46),wrong_own46_marker_denied=(schema==46),prerequisite43_44_45_missing_and_wrong_denied=True,sources_sha256={name:hashlib.sha256((pathlib.Path('/app/app')/name).read_bytes()).hexdigest()for name in names})
 print(json.dumps(result))
"""


def rehearse(*, docker, container, connection, reopen, resources, base, out, root=ROOT):
    """Return ``(fresh_connection, proof)``; call on45 before installing/writing46.

    ``docker(*args, input_data=None, timeout=seconds)`` returns stdout or raises;
    ``reopen()`` returns the caller's loopback verified-TLS admin connection;
    ``resources`` is the caller's ExitStack. Never retries an uncertain operator.
    """
    need(os.environ.get('GITHUB_ACTIONS') == 'true'
         and os.environ.get('LAJUR_PENGIRIMAN_QA_FIXTURE') == 'PENGIRIMAN46_CORE_ONLY', 'Owned GitHub Pengiriman46 fixture only')
    need(not any(key.startswith('RAILWAY_') for key in os.environ), 'No Railway context permitted')
    need(re.fullmatch('[0-9a-f]{64}', container) is not None, 'Exact fixture container ID required')
    need(isinstance(resources, ExitStack), 'Caller-owned connection cleanup stack required')
    need(base.get('host') == 'fixture-quote43.railway.internal' and base.get('hostaddr') == '127.0.0.1'
         and base.get('port') == 5432 and base.get('dbname') == 'postgres' and base.get('sslmode') == 'verify-full',
         'Existing loopback PostgreSQL TLS fixture required')
    temp = Path(os.environ['RUNNER_TEMP']).resolve()
    out, root = Path(out).resolve(), Path(root).resolve()
    need(out.is_relative_to(temp) and Path(base['sslrootcert']).resolve().is_relative_to(temp), 'Disposable runner material only')
    out.mkdir(parents=True, exist_ok=True)
    need(docker('inspect', '--format', '{{.Config.Image}}', container) == IMAGE, 'Wrong fixture image')
    sys.path.insert(0, str(root / 'tools'))
    bundle = importlib.import_module('pengiriman_bundle')
    operator = importlib.import_module('pengiriman_maintenance')
    shared = importlib.import_module('maintenance_core')
    from app import pengiriman_gate as target_gate, dp_pemesanan_gate as prior_gate
    need(operator.CORE_SHA == CORE_SHA and hashlib.sha256((root / 'tools/maintenance_core.py').read_bytes()).hexdigest() == CORE_SHA,
         'Shared maintenance core changed')
    c = connection
    parameters = c.info.get_parameters()
    need(c.autocommit and c.pgconn.ssl_in_use and parameters.get('hostaddr') == '127.0.0.1'
         and parameters.get('host') == base['host'] and parameters.get('sslmode') == 'verify-full'
         and parameters.get('sslrootcert') == base['sslrootcert']
         and c.execute("SELECT current_database(),session_user,current_setting('server_version_num')").fetchone()
         == ('postgres', 'postgres', '180007'), 'Native loopback verified-TLS admin fixture required')
    need(target_gate.pinned()and operator.pinned(), 'Do not run Pengiriman46 operator with unreviewed pins')
    need(not target_gate.installed(c) and prior_gate.ready(c), 'Rehearsal must begin on exact45 before46')
    # prepare() validates reviewed SQL render/source pins BEFORE any fixture FS work.
    bundle.prepare('fixture', shared.system_bindings41(c))
    baseline = shared.read_snapshot(c, time.monotonic() + 30)
    need(len(baseline['tables']) == 110 and baseline['tables']['migrasi_modul']['count'] == 42,
         'Exact110-table source45 required')
    checks = []

    def write_receipt(name, value):
        (out / name).write_text(json.dumps(value, indent=2, default=str))

    def cold_start(schema):
        nonlocal c
        need(schema in (45, 46), 'Unexpected cold-start schema')
        data_dir = '/var/lib/postgresql/18/docker'
        config_path = data_dir + '/postgresql.conf'
        need(json.loads(docker('inspect', '--format', '{{json .Config.Cmd}}', container)) == ['postgres'], 'Fixture command changed')
        mounts = json.loads(docker('inspect', '--format', '{{json .Mounts}}', container))
        need(any(row.get('Destination') == '/var/lib/postgresql' and row.get('Type') == 'volume'
                 and row.get('RW') is True for row in mounts), 'Owned PostgreSQL volume missing')
        docker('exec', '--user', 'postgres', container, 'test', '!', '-L', config_path)
        ownership = docker('exec', '--user', 'postgres', container, 'stat', '-c', '%u %g %a', config_path).split()
        need(len(ownership) == 3 and ownership[:2] == ['999', '999'] and re.fullmatch('[0-7]{3}', ownership[2]), 'Configuration ownership differs')
        mode = int(ownership[2], 8)
        need(mode & 0o077 == 0, 'Configuration must remain private')
        private = Path(tempfile.mkdtemp(prefix='pengiriman46-cold-config-', dir=temp))
        original_file = private / 'postgresql.conf'
        docker('cp', container + ':' + config_path, str(original_file))
        os.chmod(original_file, 0o600)
        original = original_file.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        listen = c.execute('SHOW listen_addresses').fetchone()[0]
        need(listen == '*', 'Unexpected original TLS fixture listen scope')
        before = shared.read_snapshot(c, time.monotonic() + 30)
        security, bindings = shared.system_security41(c), shared.system_bindings41(c)
        receipt = dict(status='STARTED', schema=schema, config_sha256=digest,
                       scope='Actual verify_pilot.verify on cold native read-only Unix socket; not Railway pg-start/main scope')

        def write_config(value):
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode='w') as tar:
                entry = tarfile.TarInfo('postgresql.conf')
                entry.size, entry.uid, entry.gid, entry.mode = len(value), 999, 999, mode
                entry.uname = entry.gname = 'postgres'
                tar.addfile(entry, io.BytesIO(value))
            result = subprocess.run(['docker', 'cp', '-a', '-', container + ':' + data_dir + '/'],
                                    input=archive.getvalue(), capture_output=True, timeout=20)
            need(result.returncode == 0, 'Owned fixture configuration copy failed')

        def restart():
            running = docker('inspect', '--format', '{{.State.Running}}', container)
            if running == 'true':
                docker('stop', '--time', '30', container, timeout=40)
            else:
                need(running == 'false', 'Fixture running state unknown')
            docker('start', container, timeout=30)
            for _ in range(40):
                ready = subprocess.run(['docker', 'exec', '--user', 'postgres', container,
                                        '/usr/lib/postgresql/18/bin/pg_isready', '-q', '-h', '/var/run/postgresql', '-U', 'postgres', '-d', 'postgres'],
                                       stdin=subprocess.DEVNULL, capture_output=True, timeout=3)
                if ready.returncode == 0:
                    return
                need(docker('inspect', '--format', '{{.State.Running}}', container) == 'true', 'Fixture exited during restart')
                time.sleep(.25)
            raise AssertionError('Fixture socket did not become ready')

        c.close()
        restored = verified = False
        try:
            write_config(original + b"\n# Isolated Pengiriman46 cold-start probe\nlisten_addresses = ''\n")
            restart()
            native = json.loads(docker('exec', '--user', 'postgres', container, '/usr/local/bin/python', '-I', '-B', '-c',
                                       _native_startup_source(), str(schema), timeout=60))
            need(native['status'] == 'PASS_ACTUAL_NATIVE_STARTUP_FUNCTION' and native['schema'] == schema
                 and native['listen_addresses'] == '', 'Native startup probe scope differs')
            need(all(native['sources_sha256'][name] == hashlib.sha256((root / 'app' / name).read_bytes()).hexdigest()
                     for name in native['sources_sha256']), 'Native startup source differs')
            receipt['native'], verified = native, True
        finally:
            try:
                write_config(original)
                restart()
                need(docker('exec', '--user', 'postgres', container, 'sha256sum', config_path).split()[0] == digest,
                     'Original configuration bytes not restored')
                need(docker('exec', '--user', 'postgres', container, 'stat', '-c', '%u %g %a', config_path).split() == ownership,
                     'Original configuration ownership/mode not restored')
                need(json.loads(docker('inspect', '--format', '{{json .Mounts}}', container)) == mounts, 'Fixture volume changed')
                c = resources.enter_context(reopen())
                need(c.pgconn.ssl_in_use and c.execute('SHOW listen_addresses').fetchone() == (listen,), 'Verified TLS transport not recovered')
                need(shared.read_snapshot(c, time.monotonic() + 30) == before
                     and shared.system_security41(c) == security and shared.system_bindings41(c) == bindings,
                     'Cold restart changed canonical data, metadata or security')
                restored = True
                receipt.update(config_restored_exact=True, same_container_and_volume=True,
                               verified_tls_recovered=True, all_rows_sequences_metadata_unchanged=True)
            finally:
                receipt.update(status='PASS' if restored and verified else 'FAIL_OR_UNCERTAIN', restoration_proven=restored)
                write_receipt('COLDSTART' + str(schema) + '-REPORT.json', receipt)
                if restored:
                    shutil.rmtree(private)
        checks.append('cold-start' + str(schema) + '-actual-verifier-partial-acl-and-tls-recovery')

    helper = None
    token = secrets.token_hex(16)
    stage = Path(tempfile.mkdtemp(prefix='pengiriman46-sealed-', dir=temp))
    native = Path(tempfile.mkdtemp(prefix='pengiriman46-python-', dir=temp))
    code = NAMESPACE + '/code'
    try:
        # Reuse the production-pinned Python dependency stage, never a new server.
        image, name = 'lajur-pengiriman46-python:' + token, 'pengiriman46_python_' + token
        docker('build', '--platform', 'linux/amd64', '--target', 'python_deps', '-f', str(root / 'Dockerfile.pg-runtime'),
               '-t', image, str(root.parent), timeout=180)
        helper = docker('create', '--name', name, image, 'true')
        need(re.fullmatch('[0-9a-f]{64}', helper), 'Invalid stopped Python helper identity')
        docker('cp', helper + ':/usr/local/.', str(native))
        docker('cp', str(native) + '/.', container + ':/usr/local/')
        docker('rm', helper)
        helper = None
        docker('exec', '--user', 'root', container, 'install', '-d', '-m', '755', '/app/app', '/app/migrations')
        docker('cp', str(root / 'app') + '/.', container + ':/app/app/')
        for name in ('0001_draf.sql', '0002_sesi_rekening.sql', '0003_jurnal.sql'):
            docker('cp', str(root / 'migrations' / name), container + ':/app/migrations/' + name)
        cold_start(45)
        docker('exec', '--user', 'root', container, 'test', '!', '-e', code)
        docker('exec', '--user', 'root', container, 'test', '!', '-e', '/var/lib/postgresql/lajur-maintenance/owner.json')
        docker('exec', '--user', 'root', container, 'install', '-d', '-m', '700', '-o', '999', '-g', '999', NAMESPACE, code,
               '/var/lib/postgresql/lajur-maintenance')
        for interrupted in (True, False):
            # Create the next normal operation only after the intentional SIGTERM
            # has an unambiguous FAILED + UNFROZEN receipt and exact source45.
            config, rendered = bundle.prepare('fixture', shared.system_bindings41(c))
            operation = config['operation']
            need(re.fullmatch('[0-9a-f]{32}', operation), 'Invalid operation identity')
            if interrupted:
                config['fixture_signal_before_migration'] = True
            prefix = 'SIGNAL46-' if interrupted else 'MAINTENANCE46-'
            run_path = NAMESPACE + '/runs/' + operation
            sealed = json.dumps(config, sort_keys=True, indent=2).encode()
            config_sha = hashlib.sha256(sealed).hexdigest()
            payloads = {'config.json': sealed, 'migration0046.sql': rendered,
                        'maintenance_core.py': (root / 'tools/maintenance_core.py').read_bytes(),
                        'pengiriman_maintenance.py': (root / 'tools/pengiriman_maintenance.py').read_bytes()}
            for name, data in payloads.items():
                path = stage / name
                path.write_bytes(data)
                os.chmod(path, 0o600)
                docker('cp', str(path), container + ':' + code + '/' + name)
            paths = [code + '/' + name for name in payloads]
            docker('exec', '--user', 'root', container, 'chown', '999:999', *paths)
            docker('exec', '--user', 'root', container, 'chmod', '600', *paths)
            execution_error = None
            try:
                docker('exec', '--user', 'postgres', container, 'env', 'GITHUB_ACTIONS=true', 'LAJUR_PENGIRIMAN_QA_FIXTURE=PENGIRIMAN46_CORE_ONLY',
                       '/usr/local/bin/python', '-I', '-B', '-c', bundle.bootstrap(config_sha), timeout=120)
            except Exception as error:
                execution_error = error
            names = ('backup-summary.json', 'operation-finished.json', 'fixture-signal-intent.json') if interrupted else (
                'metadata-transition46.json', 'migration-verified.json', 'backup-summary.json', 'operation-finished.json')
            captured = []
            for name in names:
                copied = subprocess.run(['docker', 'cp', container + ':' + run_path + '/' + name, str(out / (prefix + name))],
                                        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
                if copied.returncode == 0:
                    captured.append(name)
            if set(captured) != set(names) or (not interrupted and execution_error is not None):
                write_receipt(prefix + 'CALL.json', dict(status='FAIL_OR_UNCERTAIN_OPERATOR_CALL',
                              error_type=type(execution_error).__name__ if execution_error else 'MissingProof', captured=captured, no_retry=True))
                raise AssertionError('Operator46 outcome not proven; no retry')
            result = json.loads((out / (prefix + 'operation-finished.json')).read_text())
            if interrupted:
                intent = json.loads((out / (prefix + 'fixture-signal-intent.json')).read_text())
                need(isinstance(execution_error, AssertionError) and result['status'] == 'FAILED' and result['phase'] == 'CALLBACK'
                     and result['error_type'] == 'MaintenanceStopped'
                     and intent == dict(operation=operation, signal='SIGTERM', phase='AFTER_BACKUP_BEFORE_SQL'),
                     'Expected SIGTERM outcome not proven; no retry')
                docker('exec', '--user', 'postgres', container, 'test', '!', '-e', run_path + '/migration-intent.json')
            else:
                need(execution_error is None and result['status'] == 'PASS' and result['phase'] == 'COMPLETED'
                     and result['callback']['status'] == 'PASS_SCHEMA46', 'Normal operator46 completion not proven')
            need(result['backup']['status'] == 'PASS_INTERNAL_BACKUP_RESTORE' and result['cleanup']['status'] == 'UNFROZEN',
                 'Backup or owned unfreeze failed')
            need(shared.database_overrides(c) == [], 'Database readonly override remained')
            docker('exec', '--user', 'postgres', container, 'test', '!', '-e', '/var/lib/postgresql/lajur-maintenance/owner.json')
            with reopen() as fresh:
                need(fresh.execute('SHOW transaction_read_only').fetchone() == ('off',), 'Fresh connection remained read-only')
            quarantine = result['backup']['restore_database']
            need(quarantine == 'lajur_restore_indeks32_' + operation[:16], 'Unknown quarantine name')
            state = c.execute("SELECT d.oid,pg_get_userbyid(d.datdba),d.datallowconn,shobj_description(d.oid,'pg_database')FROM pg_database d WHERE d.datname=%s", (quarantine,)).fetchone()
            need(state and state[1:] == ('postgres', False, 'lajur-index32-backup:' + operation), 'Quarantine ownership not proven; do not drop')
            c.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(quarantine)))
            need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)', (quarantine,)).fetchone() == (True,), 'Owned fixture quarantine remains')
            if interrupted:
                need(shared.read_snapshot(c, time.monotonic() + 30) == baseline and not target_gate.installed(c)
                     and prior_gate.ready(c), 'Interrupted operation changed canonical45 state')
                checks.append('sigterm-after-backup-before-sql-unfreezes-with45-identical')
            else:
                need(len(shared.read_snapshot(c, time.monotonic() + 30)['tables']) == 114 and target_gate.ready(c),
                     'Normal operator46 did not produce ready114-table successor')
                checks.append('shared-core-official46-backup-restore-golden-and-unfreeze')
            write_receipt(prefix + 'FIXTURE-CLEANUP.json', dict(status='PASS', claim_released=True,
                          default_readonly_restored=True, owned_quarantine_removed=True,
                          source45_unchanged=interrupted, dump_scope='Retained only inside disposable fixture until job cleanup'))
        cold_start(46)
        before_replay = shared.read_snapshot(c, time.monotonic() + 30)
        _, rendered = bundle.prepare('fixture', shared.system_bindings41(c))
        completed = docker('exec', '-i', '--user', 'postgres', container, 'psql', '-X', '-qAtw', '-v', 'ON_ERROR_STOP=1',
                           '-U', 'postgres', '-h', '/var/run/postgresql', '-d', 'postgres', input_data=rendered.decode())
        need('LAJUR_MIGRATION_0046_PENGIRIMAN_OK' in completed, 'Official installer46 replay did not confirm completion')
        need(shared.read_snapshot(c, time.monotonic() + 30) == before_replay and target_gate.ready(c),
             'Official installer46 replay changed canonical state')
        checks.append('official-installer46-replay-no-change')
        proof = dict(status='PASS_NATIVE_PENGIRIMAN46_OPERATOR_FIXTURE', checks=checks,
                     source_sha=os.environ['LAJUR_QUOTE_QA_SHA'], tables_before=110, tables_after=114,
                     old_nonregistry_tables_unchanged=109, sequences_retained=3,
                     limits=['not full CI', 'not Beta or Railway startup-scope proof',
                             'fixture golden metadata must be reviewed before a sealed Beta bundle',
                             'same-cluster restore only; not lost-volume/PITR recovery'])
        write_receipt('OPERATOR46-REPORT.json', proof)
        return c, proof
    finally:
        if helper is not None:
            docker('rm', helper)
        shutil.rmtree(stage)
        shutil.rmtree(native)
