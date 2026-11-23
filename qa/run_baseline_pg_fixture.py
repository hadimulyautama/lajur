"""Build-only PostgreSQL 18.7 fixture; never contacts a Railway service."""
import hashlib
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import shutil
import tempfile
from unittest.mock import patch

import baseline_envelope as envelope
import fixture_capture_restore as capture
import fixture_pg_cli as cli

BIN=Path('/usr/lib/postgresql/18/bin')
OPENSSL=Path('/usr/bin/openssl')
ENV={'PATH':'/usr/lib/postgresql/18/bin:/usr/bin:/bin','HOME':'/tmp','LANG':'C'}


def command(args,**kwargs):
    return subprocess.run([str(x) for x in args],env=ENV,stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,check=True,**kwargs)


def main():
    if os.geteuid()==0 or any(k.startswith(('PG','RAILWAY_','LAJUR_')) for k in os.environ):
        raise ValueError('fixture process unavailable')
    image_pins={}
    for name in ('initdb','pg_ctl','postgres','psql','pg_dump','pg_restore'):
        binary=BIN/name;info=binary.lstat()
        if binary.resolve()!=binary or not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode & 0o022:
            raise ValueError('fixture binary unavailable')
        image_pins[name]=hashlib.sha256(binary.read_bytes()).hexdigest()
        version=subprocess.run([str(binary),'--version'],env=ENV,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=5,check=True).stdout
        if len(version)>256 or re.search(rb'(?:^|\s)18\.7(?:\s|$)',version) is None:
            raise ValueError('fixture version unavailable')
    root=Path(tempfile.mkdtemp(prefix='lajur-baseline-fixture.',dir='/tmp')).resolve()
    def interrupted(signum,frame):raise RuntimeError('fixture interrupted')
    handlers={sig:signal.signal(sig,interrupted) for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP)}
    started=[]
    try:
        for name in ('one','two'):
            cluster=root/name;cluster.mkdir(mode=0o700);(cluster/'socket').mkdir(mode=0o700)
            started.append(cluster)
            command([BIN/'initdb','-D',cluster/'data','--username=postgres','--auth-local=trust',
                     '--auth-host=reject','--encoding=UTF8','--no-locale','--no-sync'])
            command([BIN/'pg_ctl','-D',cluster/'data','-l',cluster/'log','-o',
                '-c listen_addresses= -c unix_socket_directories='+str(cluster/'socket')+' -c port=55431', '-w','start'])
        # Both executable and recipient pins are computed only from this
        # pinned disposable image and freshly generated fixture cert.
        cli.CLI_PINS={n:image_pins[n] for n in ('psql','pg_dump','pg_restore')}
        envelope.OPENSSL_SHA256=hashlib.sha256(OPENSSL.read_bytes()).hexdigest()
        key=root/'fixture.key';cert=root/'fixture.crt'
        command([OPENSSL,'req','-x509','-newkey','rsa:2048','-nodes','-keyout',key,'-out',cert,
                 '-days','1','-subj','/CN=disposable-fixture'])
        key.chmod(0o600);cert.chmod(0o600)
        envelope.RECIPIENT_CERT_SHA256=hashlib.sha256(cert.read_bytes()).hexdigest()
        backend=cli.FixtureCLI()
        def decrypt(ciphertext,database):
            result=subprocess.run([str(OPENSSL),'cms','-decrypt','-binary','-inform','DER','-recip',str(cert),'-inkey',str(key)],
                input=ciphertext,env=ENV,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True)
            if len(result.stdout)>envelope.MAX_ARCHIVE_BYTES:raise ValueError('fixture archive unavailable')
            return result.stdout
        encrypted,catalog,receipt=capture.run_fixture(root,capture.SOURCE,capture.RESTORE,cert,backend,decrypt)
        if set(encrypted)!={'postgres','template1'} or b'fixture-only' not in catalog or receipt['signed'] is not False:
            raise AssertionError('fixture receipt unavailable')
        print('PASS synthetic encrypted dump and second-cluster restore; receipt nonauthorizing',flush=True)
        with patch.object(backend,'server_identity',side_effect=AssertionError('unexpected fixture connection')):
            try:capture.run_fixture(root,capture.SOURCE,capture.SOURCE,cert,backend,decrypt)
            except ValueError:pass
            else:raise AssertionError('same fixture target accepted')
        with patch.object(backend,'restore_schema',side_effect=AssertionError('changed archive reached restore')):
            try:capture.run_fixture(root,capture.SOURCE,capture.RESTORE,cert,backend,lambda blob,database:b'changed')
            except ValueError:pass
            else:raise AssertionError('changed archive accepted')
        destination=root/'two'
        command([BIN/'psql','-X','-q','-v','ON_ERROR_STOP=1',*backend._args(destination,'postgres'),
                 '-c','CREATE TABLE public.fixture_probe (id integer)'])
        if backend.read_sql(destination,'postgres',capture._verified_sql()['empty_catalog.sql'])!='0':
            raise AssertionError('dirty fixture control unavailable')
        with patch.object(backend,'dump_schema',side_effect=AssertionError('dirty fixture reached dump')):
            try:capture.run_fixture(root,capture.SOURCE,capture.RESTORE,cert,backend,decrypt)
            except ValueError:pass
            else:raise AssertionError('dirty fixture accepted')
        print('PASS same target, changed archive and dirty target rejected',flush=True)
    finally:
        for sig in handlers:signal.signal(sig,signal.SIG_IGN)
        failure=False
        for cluster in reversed(started):
            if not (cluster/'data'/'postmaster.pid').exists():continue
            try:command([BIN/'pg_ctl','-D',cluster/'data','-m','fast','-w','stop'])
            except Exception:failure=True
        if not failure:shutil.rmtree(root)
        for sig,handler in handlers.items():signal.signal(sig,handler)
        if failure:raise RuntimeError('fixture cleanup unavailable')


if __name__=='__main__':main()
