"""Run the actual DB launcher on a build-only tmpfs and a fresh PostgreSQL."""
import os
from contextlib import contextmanager
import pathlib
import pwd
import secrets
import signal
import socket
import subprocess
import tempfile
import time

import psycopg

ROOT = pathlib.Path('/var/lib/postgresql')
DATA = ROOT / '18' / 'docker'
BIN = pathlib.Path('/usr/lib/postgresql/18/bin')
SCRIPT = '/app/pg-start.sh'


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=60, env={'PATH':'/usr/local/bin:/usr/bin:/bin', 'HOME':'/tmp', 'LANG':'C'})


def check_fixture_scope():
    if os.geteuid() != 0 or any(k.startswith(('RAILWAY_', 'LAJUR_')) for k in os.environ):
        raise ValueError('fixture scope')
    mounts = pathlib.Path('/proc/self/mountinfo').read_text().splitlines()
    if any(line.split()[4] == str(ROOT) for line in mounts):
        raise ValueError('fixture must not use a mounted volume')
    if (not ROOT.is_dir() or ROOT.is_symlink() or (ROOT/'18').is_symlink() or DATA.is_symlink()
            or (DATA.exists() and (not DATA.is_dir() or any(DATA.iterdir())))):
        raise ValueError('fixture data directory is not empty')
    with socket.socket(socket.AF_INET6) as probe:
        probe.bind(('::1', 0))


@contextmanager
def simulated_mount_check():
    # Build-only shim: the real mount guard stays unchanged in pg-start.sh.
    # This fixture is not evidence that a Railway volume is mounted.
    shim = pathlib.Path('/usr/local/bin/awk')
    if shim.exists():
        raise ValueError('fixture shim already exists')
    shim.write_text('#!/bin/sh\n[ "$2" = /proc/self/mountinfo ] && exit 0\nexec /usr/bin/awk "$@"\n')
    shim.chmod(0o755)
    print('SCOPE fixture mount check simulated; real volume not verified', flush=True)
    try:
        yield
    finally:
        shim.unlink()


def main():
    check_fixture_scope()
    print('STAGE launcher_fixture_scope', flush=True)
    postgres = pwd.getpwnam('postgres')
    os.chown(ROOT, postgres.pw_uid, postgres.pw_gid)
    with simulated_mount_check(), tempfile.TemporaryDirectory(prefix='lajur-launcher-') as temp:
        work = pathlib.Path(temp)
        key = work/'server.key'; cert = work/'server.crt'; ca = work/'ca.crt'
        run('/usr/bin/openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=Fixture CA','-addext','basicConstraints=critical,CA:TRUE',
            '-keyout',str(work/'ca.key'),'-out',str(ca))
        run('/usr/bin/openssl','req','-newkey','rsa:2048','-nodes','-subj','/CN=Fixture Server',
            '-keyout',str(key),'-out',str(work/'server.csr'))
        (work/'leaf.ext').write_text('basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:fixture-beta.railway.internal\n')
        run('/usr/bin/openssl','x509','-req','-in',str(work/'server.csr'),'-CA',str(ca),
            '-CAkey',str(work/'ca.key'),'-set_serial','7','-days','1','-sha256',
            '-extfile',str(work/'leaf.ext'),'-out',str(cert))
        (ROOT/'18').mkdir(exist_ok=True)
        os.chown(ROOT/'18', postgres.pw_uid, postgres.pw_gid)
        run('/usr/local/bin/gosu','postgres',str(BIN/'initdb'),'-D',str(DATA),'-U','postgres',
            '--auth-local=peer','--auth-host=scram-sha-256','--no-locale','--encoding=UTF8','--no-sync')
        print('STAGE launcher_fixture_initialized', flush=True)
        passwords = [secrets.token_urlsafe(24) for _ in range(5)]
        values = {
            'PATH':'/usr/local/bin:/usr/bin:/bin', 'HOME':'/tmp', 'LANG':'C',
            'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
            'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
            'RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
            'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
            'RAILWAY_VOLUME_MOUNT_PATH':str(ROOT), 'RAILWAY_DEPLOYMENT_ID':'fixture',
            'RAILWAY_PRIVATE_DOMAIN':'fixture-beta.railway.internal',
            'LAJUR_PG_MODE':'private-tls', 'LAJUR_PILOT_ACTION':'install-synthetic',
            'LAJUR_PG_CA_PEM':ca.read_text(), 'LAJUR_PG_CERT_PEM':cert.read_text(),
            'LAJUR_PG_KEY_PEM':key.read_text(),
        }
        for name, value in zip(('IDENTITY_PASSWORD','A_ROLE_PASSWORD','B_ROLE_PASSWORD',
                                'A_LOGIN_PASSWORD','B_LOGIN_PASSWORD'), passwords, strict=True):
            values['LAJUR_PILOT_'+name] = value
        proc = subprocess.Popen(['/bin/sh', SCRIPT], env=values, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            print('STAGE launcher_fixture_started', flush=True)
            base = dict(host='fixture-beta.railway.internal', hostaddr='::1', port=5432,
                        dbname='lajur_beta_pilot', user='lajur_pilot_a', password=passwords[1],
                        sslmode='verify-full', sslrootcert=str(ca), connect_timeout=2)
            connected = False
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError('launcher exited')
                try:
                    with psycopg.connect(**base) as connection:
                        if not connection.pgconn.ssl_in_use:
                            raise ValueError('fixture TLS')
                        actor_a, company_a = connection.execute(
                            'SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
                        assert connection.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (2,)
                        connected = True
                    break
                except psycopg.OperationalError:
                    time.sleep(0.5)
            if not connected:
                raise RuntimeError('launcher not ready')
            print('STAGE launcher_fixture_tls_ready', flush=True)
            with psycopg.connect(**dict(base, user='lajur_pilot_b', password=passwords[2])) as connection:
                actor_b, company_b = connection.execute(
                    'SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
                assert actor_a != actor_b and company_a != company_b
                assert connection.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (2,)
            for changed in ({'host':'wrong.railway.internal'}, {'sslmode':'disable'},
                            {'sslrootcert':str(cert)}, {'user':'postgres'}):
                values = dict(base); values.update(changed)
                try:
                    with psycopg.connect(**values): pass
                except psycopg.OperationalError: pass
                else: raise AssertionError('negative connection accepted')
            print('PASS actual launcher, socket installer, private TLS and tenant role guards', flush=True)
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
                try: proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=5)
            if (DATA/'postmaster.pid').exists():
                run('/usr/local/bin/gosu','postgres',str(BIN/'pg_ctl'),'-D',str(DATA),'-m','immediate','-w','stop')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        kind = type(error).__name__
        if kind not in {'AssertionError','ValueError','OperationalError','RuntimeError','CalledProcessError','TimeoutExpired','OSError'}:
            kind = 'OTHER'
        print('LAUNCHER_FIXTURE_FAILURE category='+kind, flush=True)
        raise SystemExit('synthetic launcher fixture failed') from None
