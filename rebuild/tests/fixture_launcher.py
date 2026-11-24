"""Run the actual DB launcher on a build-only tmpfs and a fresh PostgreSQL."""
import os
import pathlib
import pwd
import secrets
import signal
import socket
import subprocess
import tempfile
import time
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

ROOT = pathlib.Path('/var/lib/postgresql')
DATA = ROOT / '18' / 'docker'
BIN = pathlib.Path('/usr/lib/postgresql/18/bin')
SCRIPT = '/usr/local/bin/lajur-pg-start'


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=60, env={'PATH':'/usr/local/bin:/usr/bin:/bin', 'HOME':'/tmp', 'LANG':'C'})


def check_fixture_scope():
    if os.geteuid() != 0 or any(k.startswith(('RAILWAY_', 'LAJUR_')) for k in os.environ):
        raise ValueError('fixture scope')
    mounts = pathlib.Path('/proc/self/mountinfo').read_text().splitlines()
    if not any(line.split()[4] == str(ROOT) for line in mounts):
        raise ValueError('fixture mount')
    if not ROOT.is_dir() or ROOT.is_symlink() or any(ROOT.iterdir()):
        raise ValueError('fixture volume is not empty')
    with socket.socket(socket.AF_INET6) as probe:
        probe.bind(('::1', 0))


def main():
    check_fixture_scope()
    print('STAGE launcher_fixture_scope', flush=True)
    postgres = pwd.getpwnam('postgres')
    os.chown(ROOT, postgres.pw_uid, postgres.pw_gid)
    with tempfile.TemporaryDirectory(prefix='lajur-launcher-') as temp:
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
        (ROOT/'18').mkdir()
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
        diag = tempfile.TemporaryFile(mode='w+')
        proc = subprocess.Popen(['/bin/sh', SCRIPT], env=values, stdout=diag,
                                stderr=diag, start_new_session=True)
        try:
            print('STAGE launcher_fixture_started', flush=True)
            base = dict(host='fixture-beta.railway.internal', hostaddr='::1', port=5432,
                        dbname='postgres', user='lajur_pilot_a', password=passwords[1],
                        sslmode='verify-full', sslrootcert=str(ca), connect_timeout=2)
            connected = False
            for _ in range(100):
                if proc.poll() is not None:
                    diag.seek(0)
                    for line in diag:
                        line = line.strip()
                        if ('FATAL:' in line or 'Error:' in line or 'Permission denied' in line or 'not found' in line):
                            print('FIXTURE_POSTGRES_ERROR='+line[-220:], flush=True)
                        if line in {'STAGE scope_ready','STAGE tls_verified','STAGE socket_ready','STAGE installation_complete','Lajur database startup held','Pemasangan pilot ditahan; periksa target dan konfigurasi.'}:
                            print(line, flush=True)
                    raise RuntimeError('launcher exited')
                try:
                    with psycopg.connect(**base) as connection:
                        if not connection.pgconn.ssl_in_use:
                            raise ValueError('fixture TLS')
                        actor_a, company_a = connection.execute(
                            'SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
                        assert connection.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (0,)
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
                assert connection.execute('SELECT count(*) FROM lajur.rekening').fetchone() == (0,)
            for changed in ({'host':'wrong.railway.internal'}, {'sslmode':'disable'},
                            {'sslrootcert':str(cert)}, {'user':'postgres'}):
                changed_config = dict(base); changed_config.update(changed)
                try:
                    with psycopg.connect(**changed_config): pass
                except psycopg.OperationalError: pass
                else: raise AssertionError('negative connection accepted')
            draft=uuid4()
            with psycopg.connect(**base) as connection:
                connection.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)',
                                   (draft,company_a,actor_a,'Draf contoh bertahan',Jsonb([])))
            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=15)
            values['LAJUR_PILOT_ACTION']='verify-existing'
            for name in ('IDENTITY_PASSWORD','A_ROLE_PASSWORD','B_ROLE_PASSWORD','A_LOGIN_PASSWORD','B_LOGIN_PASSWORD'):
                values.pop('LAJUR_PILOT_'+name,None)
            proc=subprocess.Popen(['/bin/sh',SCRIPT],env=values,stdout=diag,stderr=diag,start_new_session=True)
            ready_again=False
            for _ in range(100):
                if proc.poll() is not None:
                    diag.seek(0)
                    for line in diag:
                        line=line.strip()
                        if line.startswith('STAGE ') or 'held' in line or 'ditahan' in line or 'FATAL:' in line:
                            print(line[-220:],flush=True)
                    raise RuntimeError('restart verification failed')
                try:
                    with psycopg.connect(**base) as connection:
                        assert connection.execute('SELECT keterangan FROM lajur.draf WHERE id=%s',(draft,)).fetchone()==('Draf contoh bertahan',)
                    ready_again=True
                    break
                except psycopg.OperationalError:
                    time.sleep(0.5)
            if not ready_again: raise RuntimeError('restart not ready')
            print('PASS same-volume restart verified existing installation and retained draft',flush=True)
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
