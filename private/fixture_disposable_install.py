"""Exercise disposable allocator with synthetic, separately signed inputs.

Only invoked by the guarded temporary-cluster test. Fixture pins and receipt
are never accepted as platform evidence by a release build.
"""
import base64,hashlib,json,os,secrets,subprocess,sys,time
from pathlib import Path
from unittest.mock import patch
import disposable_allocate as installer
import disposable_binding as binding
import disposable_target as target
import private_preflight
import manual_pilot_trusted_source as trusted
from operator_registry import load_signed_registry


def run(admin,root,old_registry):
    root=Path(root).resolve(strict=True)
    if root.parent!=Path('/tmp').resolve() or not root.name.startswith('lajur-build-smoke.') or root.stat().st_uid!=os.geteuid():raise ValueError('fixture unavailable')
    directory=root/'fixture-disposable-registry';directory.mkdir(mode=0o700)
    config=directory/'config';secret=directory/'secrets';config.mkdir(mode=0o700);secret.mkdir(mode=0o700)
    ca=b'synthetic fixture CA placeholder for socket-only bootstrap'
    (config/'ca.pem').write_bytes(ca);(config/'ca.pem').chmod(0o600)
    for i in range(2):
        p=secret/('ledger-'+str(i)+'.secret');p.write_text(secrets.token_urlsafe(24));p.chmod(0o600)
    now=int(time.time());host='fixture-beta.railway.internal';fingerprint=hashlib.sha256(ca).hexdigest()
    payload={'version':1,'purpose':'lajur-manual-pilot-registry','target_id':old_registry.target_id,'generation':1,'host':host,'port':5432,'database':'lajur_pilot_qa','ca_sha256':fingerprint,'identity_role':'lajur_identity_web','public_host':'lajur.example.test','ingress_profile':'canonical-browser-v1','bindings':[{'actor':b.actor,'company':b.company,'role':b.role} for b in old_registry.bindings],'issued_at':now-1,'expires_at':now+600}
    raw=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
    process=subprocess.run([sys.executable,'-I','-B','/opt/lajur-private/fixture_http_sign.py'],input=raw,capture_output=True,check=True,timeout=30,env={'PATH':'/usr/bin:/bin','HOME':str(root),'LANG':'C'})
    signed=json.loads(process.stdout)
    for name,data in (('config.json',raw),('config.sig',base64.b64decode(signed['signature_b64'],validate=True)),('signer.pem',base64.b64decode(signed['public_b64'],validate=True))):
        p=config/name;p.write_bytes(data);p.chmod(0o600)
    registry=load_signed_registry(config_root=config,secrets_root=secret,owner_uid=os.getuid(),service_group=os.getgid(),config_key_sha256=hashlib.sha256((config/'signer.pem').read_bytes()).hexdigest(),openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    system=admin.execute('SELECT system_identifier::text FROM pg_catalog.pg_control_system()').fetchone()[0]
    pins=dict(PROJECT='fixture-project',ENVIRONMENT='fixture-environment',SERVICE='fixture-service',VOLUME='fixture-volume',SOCKET=str(root),PGDATA=str(root/'data'))
    env=dict(RAILWAY_PROJECT_ID=pins['PROJECT'],RAILWAY_ENVIRONMENT_ID=pins['ENVIRONMENT'],RAILWAY_SERVICE_ID=pins['SERVICE'],RAILWAY_VOLUME_NAME=pins['VOLUME'])
    doc=dict(version=1,purpose='lajur-disposable-pilot-target-v1',project=pins['PROJECT'],environment=pins['ENVIRONMENT'],service=pins['SERVICE'],deployment='fixture-deployment',volume_id='fixture-volume-id',volume_name=pins['VOLUME'],mount='/var/lib/postgresql',image_sha256='a'*64,public_domains=0,tcp_proxies=0,system_identifier=system,issued_at=now-1,expires_at=now+240)
    receipt=json.dumps(doc,sort_keys=True,separators=(',',':')).encode();digest=hashlib.sha256(receipt).hexdigest()
    bound=dict(TRUSTED_RECEIPT_SHA256=digest,DEPLOYMENT_ID='fixture-deployment',VOLUME_ID='fixture-volume-id',IMAGE_SHA256='a'*64,SYSTEM_IDENTIFIER=system)
    with patch.multiple(target,**pins),patch.multiple(binding,**bound),patch.dict(os.environ,env,clear=True),patch.object(private_preflight,'CA_SHA256',fingerprint),patch.object(trusted,'_QA_HOST',host),patch.object(trusted,'_QA_CA_SHA256',fingerprint),patch.object(trusted,'load_server_registry',return_value=registry),patch.object(installer,'APPROVED_INSTALL_RECEIPT_SHA256',digest):
        try:installer.allocate(receipt+b' ')
        except ValueError:pass
        else:raise AssertionError('fixture wrong receipt accepted')
        if admin.execute("SELECT count(*) FROM pg_catalog.pg_database WHERE datname='lajur_pilot_qa'").fetchone()!=(0,):raise AssertionError('fixture rejection allocated database')
        installer.allocate(receipt)
    print('PASS signed synthetic disposable allocator entrypoint and wrong-receipt denial',flush=True)
    # Subsequent phases run in distinct processes, as they do in the DB
    # container. They reuse the same signed synthetic registry and target.
    phase_input=json.dumps({'root':str(root),'receipt':base64.b64encode(receipt).decode()},separators=(',',':')).encode()
    child_env={'PATH':'/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8','PYTHONPATH':'/app:/opt/lajur-private','PYTHONDONTWRITEBYTECODE':'1'}
    for action,mode in (('migrate','wrong'),('migrate','valid'),('migrate','valid'),('authority','valid'),('authority','valid'),('seed','valid'),('seed','valid')):
        process=subprocess.run([sys.executable,'-B','/opt/lajur-private/fixture_disposable_phase.py',action,mode],input=phase_input,capture_output=True,timeout=75,env=child_env)
        if process.returncode:
            print('FIXTURE_PHASE_FAILURE phase='+action+' status=failed',flush=True)
            import re
            for line in process.stderr.decode('ascii',errors='replace').splitlines():
                if re.fullmatch(r'FIXTURE_PHASE_FAILURE category=(?:ValueError|AssertionError|OperationalError|ProgrammingError|IntegrityError|RuntimeError|OTHER) sqlstate=(?:[0-9A-Z]{5}|NONE)',line):print(line,flush=True)
            raise RuntimeError('synthetic installer phase unavailable')
        output=process.stdout.decode('ascii').strip()
        expected='PASS synthetic phase wrong target rejected' if mode=='wrong' else 'PASS synthetic installer '+action
        if output!=expected:raise ValueError('fixture phase result unavailable')
        print(output,flush=True)
        if mode=='wrong':
            if admin.execute("SELECT count(*) FROM pg_catalog.pg_database WHERE datname='lajur_pilot_qa'").fetchone()!=(1,):raise AssertionError('fixture denial removed database')
            if admin.execute("SELECT count(*) FROM pg_catalog.pg_roles WHERE rolname LIKE 'lajur\\_%' ESCAPE '\\'").fetchone()!=(8,):raise AssertionError('fixture denial removed roles')
    return registry
