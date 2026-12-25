"""Proposed first-party Beta77 operator/startup entry; REVIEW ONLY until admitted.

Code review/publication never authorizes execution. Installation is permitted
only in a separately reviewed invocation inside the exact existing DB service,
with the web service stopped by its normal platform control first. This module
does not stop services, change roles/passwords/HBA, create a DB, reset data, or
claim an external approval. It is not an implementation of source120 permission.
"""
from contextlib import contextmanager
import argparse, hashlib, importlib.util, json, os, pathlib, platform, pwd, re
import subprocess, sys, tempfile, time, types

PROJECT = '5518c07b-e1c9-4876-ae5c-89ac304ca476'
ENVIRONMENT = 'd88245f4-e0cc-4040-83ea-4ea6406ff50b'
DB = '83038144-9a2f-47f7-9644-7346cea62ea6'
WEB = 'f5691230-a590-4b31-aa3a-374a4d10633c'
DB_DEPLOYMENT = '298feac5-9b95-44aa-b6f1-5d906c089365'
CONTRACT = '050444962c1e3253558ad7aceef24e227840eed0fbd78433f215387a20a6b8d8'
PAYLOAD = '9e2abc446f432bd83d2e7b32a401f0d761596f71d02d4544ceac9dcf76bb66e6'
CORE = '50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
PGDATA = '/var/lib/postgresql/18/docker'
SCOPE = 'CANONICAL76_TO77_PRESERVE_EXISTING_NO_NEW_DB'
MAX_ARCHIVE = 64 * 1024 * 1024
PURCHASING_FENCE = 714602983771

class EntryHold(RuntimeError):
    pass

def need(value, label):
    if not value:
        raise EntryHold(label)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))

def operation_id(value):
    need(type(value) is str and re.fullmatch('[0-9a-f]{32}', value), 'operation nonce')
    return value

def target_environment(environ, mode):
    need(mode in ('install', 'startup', 'recover'), 'mode')
    target = {'RAILWAY_PROJECT_ID': PROJECT, 'RAILWAY_ENVIRONMENT_ID': ENVIRONMENT,
              'RAILWAY_SERVICE_ID': DB if mode == 'install' else WEB}
    if mode == 'install':
        target.update(RAILWAY_DEPLOYMENT_ID=DB_DEPLOYMENT,
                      RAILWAY_VOLUME_NAME='lajur-postgres-beta-volume',
                      RAILWAY_VOLUME_MOUNT_PATH='/var/lib/postgresql', PGDATA=PGDATA)
    need(all(environ.get(k) == v for k, v in target.items()), 'actual Railway target')
    # Genuine execution authority is checked outside this process by the native
    # platform. This predicate is target validation, never an approval issuer.
    return target

def recovery_environment(environ):
    child = dict(environ)
    # Keep normal posting/feature prerequisites intact for canonical /health.
    # A separate enforced ASGI boundary blocks business mutations.
    child['LAJUR_RECOVERY_MODE'] = 'readonly-v1'
    for key in child:
        if key.startswith('LAJUR_') and key.endswith('_RUNNER_ENABLED'):
            child[key] = '0'
    return child

def require_recovery_manifest(manifest):
    value = manifest.get('recovery_boundary_sha256')
    need(type(value) is str and re.fullmatch('[0-9a-f]{64}', value),
         'recovery mutation boundary manifest missing')
    return value

def private_file(path, digest):
    p = pathlib.Path(path)
    need(p.is_absolute() and p.resolve() == p and p.is_file() and not p.is_symlink(),
         'sealed path')
    data = p.read_bytes()
    need(sha(data) == digest, 'sealed bytes')
    return data

def load_modules(root, core_path):
    """Load only descriptor-pinned public operator code, never app/web/startup76."""
    root = pathlib.Path(root)
    need(root.is_absolute() and root.resolve() == root, 'bundle root')
    m = json.loads((root / 'PORTABLE-MANIFEST319.json').read_text())
    need(sha(canonical(m['descriptor']).encode()) == CONTRACT, 'descriptor pin')
    need(m['contract_sha256'] == CONTRACT and m['sql_sha256'] == PAYLOAD, 'bundle identity')
    for name, key in [('catalogue319.py', 'catalogue_projector_sha256'),
                      ('installer319.py', 'installer_adapter_sha256'),
                      ('recovery_forward319.py', 'recovery_reader_sha256')]:
        private_file(root / name, m['descriptor'][key])
    private_file(core_path, CORE)
    loaded = []
    def load(name, path):
        need(name not in sys.modules, 'module collision')
        # Execute the already hash-verified bytes, not a second path read.
        data = pathlib.Path(path).read_bytes()
        expected = CORE if name == '_canonical_core432' else m['descriptor'][
            'catalogue_projector_sha256' if name == 'catalogue319' else 'installer_adapter_sha256']
        need(sha(data) == expected, 'operator module bytes')
        mod = types.ModuleType(name)
        mod.__file__ = str(path)
        sys.modules[name] = mod
        loaded.append(name)
        exec(compile(data, str(path), 'exec'), mod.__dict__)
        return mod
    try:
        load('catalogue319', root / 'catalogue319.py')
        installer = load('installer319', root / 'installer319.py')
        core = load('_canonical_core432', core_path)
        bundle = installer.load_bundle(root)
        return installer, core, bundle
    finally:
        for name in loaded:
            sys.modules.pop(name, None)

class BetaOperatorFactory:
    """Concrete host/peer/lease adapter, not a platform-admission issuer.

    Caller must obtain native execution approval and stop WEB using its official
    service control. The held purchasing fence serializes future canonical
    purchasing writers; the held core mutex excludes canonical maintenance.
    Instantaneous client counts are additional observations, never the fence.
    Unrelated tables remain protected by the installer's locked-snapshot checks.
    This does not exclude a privileged administrator ignoring canonical leases;
    such concurrent operations remain outside the admitted scope.
    """
    def __init__(self, core, bundle, operation, out):
        self.canonical_core = core
        self.canonical_core_sha256 = CORE
        self.bundle = bundle
        self.operation = operation_id(operation)
        self.out = pathlib.Path(out)
        self.connection = None
        self.archive = None

    def require_purchasing_fence(self, c):
        # Same key used SHARED by canonical purchasing writers. Session-level
        # EXCLUSIVE ownership survives backup transactions and installer COMMIT.
        key = PURCHASING_FENCE
        need(c.execute("""SELECT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()
          AND locktype='advisory' AND mode='ExclusiveLock' AND granted
          AND classid=%s::oid AND objid=%s::oid AND objsubid=1)""",
          (key >> 32, key & 0xffffffff)).fetchone() == (True,), 'held purchasing writer fence')

    def quiet(self, c):
        # No termination, SET ROLE, SESSION AUTHORIZATION or credential fallback.
        need(c.execute("""SELECT count(*) FROM pg_stat_activity
          WHERE datname=current_database() AND backend_type='client backend'
          AND pid<>pg_backend_pid()""").fetchone() == (0,), 'other clients; stop/reconcile WEB')

    def record(self, kind, facts):
        need(re.fullmatch('[a-z_]+', kind), 'receipt kind')
        self.canonical_core.record(self.out / (kind + '.json'), facts)

    @contextmanager
    def admitted_candidate_execution(self, **request):
        need(request == dict(operation=self.operation, contract_sha256=CONTRACT,
             payload_sha256=PAYLOAD, scope=SCOPE), 'operator scope')
        target_environment(os.environ, 'install')
        need(platform.system() == 'Linux' and os.getuid() != 0
             and pwd.getpwuid(os.getuid()).pw_name == 'postgres', 'existing postgres OS actor')
        need(os.path.ismount('/var/lib/postgresql'), 'existing mounted volume')
        p = pathlib.Path(PGDATA) / 'PG_VERSION'
        need(p.is_file() and not p.is_symlink() and p.read_text().strip() == '18',
             'existing PG_VERSION; never initialize')
        import psycopg
        c = psycopg.connect(host='/var/run/postgresql', user='postgres', dbname='postgres',
             autocommit=True, connect_timeout=3, application_name='lajur-combined77-operator',
             options='-c lock_timeout=5000 -c statement_timeout=30000')
        self.connection = c
        try:
            self.canonical_core.physical(c)
            self.canonical_core.acquire_mutex(c)  # excludes other canonical maintenance
            need(c.execute('SELECT pg_try_advisory_lock(%s)', (PURCHASING_FENCE,)).fetchone() == (True,),
                 'purchasing writer active; no wait or retry')
            self.require_purchasing_fence(c)
            self.quiet(c)
            yield self
        finally:
            # Session closure releases only this connection's advisory lock.
            c.close()
            self.connection = None

    def verify_target_and_preservation(self, **requirements):
        need(requirements == dict(require_backup=True,
             require_worker_and_writer_quiescence=True, no_new_database=True,
             no_role_or_access_change=True, recovery='FORWARD_ONLY_KEEP77'), 'preservation scope')
        c = self.connection
        self.canonical_core.require_mutex(c)
        self.require_purchasing_fence(c)
        self.quiet(c)
        # Current bounded backup stays private in the DB service's /tmp.
        # No Railway paid-backup API, restore, new database or shared volume write.
        archive = self.out / 'source.private.dump'
        need(not archive.exists(), 'archive exists; reconcile')
        env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'}
        with c.transaction():
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            before = self.canonical_core.snapshot(c, time.monotonic() + 60)
            snapshot = c.execute('SELECT pg_export_snapshot()').fetchone()[0]
            with archive.open('xb') as dst:
                os.chmod(archive, 0o600)
                proc = subprocess.Popen([
                    '/usr/lib/postgresql/18/bin/pg_dump', '-w', '-h', '/var/run/postgresql',
                    '-U', 'postgres', '-d', 'postgres', '-Fc', '--lock-wait-timeout=5s',
                    '--snapshot=' + snapshot], stdout=dst, stderr=subprocess.DEVNULL, env=env)
                deadline = time.monotonic() + 60
                try:
                    while proc.poll() is None:
                        if archive.stat().st_size > MAX_ARCHIVE or time.monotonic() > deadline:
                            raise EntryHold('backup bound; no retry')
                        time.sleep(0.05)
                    need(proc.returncode == 0 and 0 < archive.stat().st_size <= MAX_ARCHIVE,
                         'current backup')
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
        subprocess.run(['/usr/lib/postgresql/18/bin/pg_restore', '--list', str(archive)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=env, check=True, timeout=10)
        self.archive = archive
        self.quiet(c)
        actual = self.canonical_core.read_snapshot(c, time.monotonic() + 60)
        need(sha(canonical(before).encode()) == sha(canonical(actual).encode()), 'backup source drift')
        self.record('current_backup', dict(source_snapshot_sha256=sha(canonical(before).encode()),
             archive_sha256=sha(archive.read_bytes()), restore_executed=False,
             application_recovery_verified=False))

    def claim_unknown_outcome_safe_operation(self, operation, manifest):
        need(operation == self.operation and manifest['contract_sha256'] == CONTRACT, 'operation identity')
        self.record('operation', dict(operation=operation, contract_sha256=CONTRACT,
                    payload_sha256=PAYLOAD, automatic_retry=False))

    def verify_exclusive_lifecycle(self, c):
        need(c is self.connection, 'owned connection')
        self.canonical_core.require_mutex(c)
        self.require_purchasing_fence(c)
        self.quiet(c)
        need(self.archive is not None and self.archive.is_file(), 'current backup missing')

def application_start(mode, manifest_path, manifest_sha):
    """Proposed normal/recovery wiring; uses the reviewed canonical launcher.

    The normal Railway build supplies the manifest. This wrapper does not assert
    that protected host/startup code is admitted, nor replace its readiness.
    Actual HTTP health and reviewer admission remain required.
    """
    need(mode in ('startup', 'recover'), 'application mode')
    target_environment(os.environ, mode)
    need(platform.system() == 'Linux' and os.getuid() == 65532, 'existing app actor')
    manifest = json.loads(private_file(manifest_path, manifest_sha))
    need(manifest.get('contract_sha256') == CONTRACT
         and manifest.get('candidate_sha') == os.environ.get('RAILWAY_GIT_COMMIT_SHA'),
         'runtime candidate manifest')
    need(manifest.get('backend_readiness_sha256') ==
         '6e4eef7b9141c902b647e2dd129c8eec3e82a3d85574a2b73bc528e5f91e6b07',
         'schema77 compatible backend source')
    private_file('/app/bin/lajur-api', manifest['backend_binary_sha256'])
    # Launcher remains the canonical service entry; recovery adds only a reviewed ASGI boundary.
    need(pathlib.Path('/app/start.py').is_file(), 'existing canonical launcher')
    child = dict(os.environ)
    child.pop('LAJUR_RECOVERY_MODE', None)
    if mode == 'recover':
        private_file('/app/app/recovery_boundary434.py', require_recovery_manifest(manifest))
        child = recovery_environment(child)
    os.execve(sys.executable, [sys.executable, '-B', '/app/start.py'], child)

def main():
    p = argparse.ArgumentParser(description='Proposed Beta77 release entry; native execution approval required')
    p.add_argument('mode', choices=['install', 'startup', 'recover'])
    p.add_argument('--entry-sha256', required=True)
    p.add_argument('--operation')
    p.add_argument('--bundle')
    p.add_argument('--core')
    p.add_argument('--manifest')
    p.add_argument('--manifest-sha256')
    a = p.parse_args()
    private_file(pathlib.Path(__file__).resolve(), a.entry_sha256)
    if a.mode != 'install':
        need(a.manifest and a.manifest_sha256, 'application manifest')
        application_start(a.mode, a.manifest, a.manifest_sha256)
        return
    operation = operation_id(a.operation)
    target_environment(os.environ, 'install')
    need(a.bundle and a.core, 'sealed bundle and canonical core')
    installer, core, bundle = load_modules(a.bundle, a.core)
    out = pathlib.Path(tempfile.mkdtemp(prefix='lajur77-' + operation + '-', dir='/tmp'))
    os.chmod(out, 0o700)
    factory = BetaOperatorFactory(core, bundle, operation, out)
    result = installer.install(factory, a.bundle, operation)
    # Metadata only. Archive and source rows are never emitted/uploaded.
    print(json.dumps({'status': result['status'], 'operation': operation,
                      'contract_sha256': CONTRACT, 'release_ready': False,
                      'application_health_verified': False}))
if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # No raw SQL, connection exceptions, business values or credentials.
        print(json.dumps({'status': 'HOLD', 'error_class': type(exc).__name__,
                          'automatic_retry': False,
                          'reason': str(exc) if isinstance(exc, EntryHold) else 'inspect private operator receipt'}), file=sys.stderr)
        raise SystemExit(2)
