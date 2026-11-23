"""QA-only route exercise against real PG; never a production admission proof.

The synthetic registry is verified cryptographically. Its installation into the
test request path and its loopback hostaddr are fixture-only substitutions;
production ingress/restore receipts and production startup remain untested.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import UUID, uuid4

from operator_registry import load_signed_registry


def _hash(value):
    return hashlib.sha256(value).hexdigest()


def run(base, ca, actor_ids, company_ids, passwords, admin, *, port=55432, reopen=None):
    if port not in (55432,55433) or (port==55433) != (reopen is not None):
        raise ValueError('fixture scope unavailable')
    base = Path(base).resolve(strict=True)
    if base.parent != Path('/tmp').resolve() or not base.name.startswith('hosted-login-fixture-'):
        raise ValueError('fixture scope unavailable')
    row = admin.execute("SELECT current_database(),session_user,inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num')").fetchone()
    if row != ('lajur_draft_fixture','lajur_fixture_admin',True,'127.0.0.1','180007'):
        raise ValueError('fixture database unavailable')
    root = base / ('signed-registry' if port==55432 else 'signed-registry-restore')
    config, secrets = root / 'config', root / 'secrets'
    root.mkdir(mode=0o700); config.mkdir(mode=0o700); secrets.mkdir(mode=0o700)
    ca_bytes = Path(ca).read_bytes()
    (config/'ca.pem').write_bytes(ca_bytes)
    (config/'ca.pem').chmod(0o600)
    bindings = []
    for suffix in ('a','b'):
        for capability,role,password_key in (('draft_write','lajur_fixture_'+suffix,suffix),('report_read','lajur_fixture_read_'+suffix,'read_'+suffix)):
            index=len(bindings)
            bindings.append({'actor':str(actor_ids[suffix]),'company':str(company_ids[suffix]),'role':role,'capability':capability})
            secret=secrets/('ledger-'+str(index)+'.secret')
            secret.write_text(passwords[password_key]);secret.chmod(0o600)
    now = int(time.time())
    payload = {'version':2,'purpose':'lajur-manual-pilot-registry','target_id':str(uuid4()),'generation':1,
        'host':'identity.railway.internal','port':port,'database':'lajur_draft_fixture',
        'ca_sha256':_hash(ca_bytes),'identity_role':'fixture_identity_web','public_host':'lajur.example.test',
        'ingress_profile':'canonical-browser-v1','bindings':bindings,'issued_at':now-1,'expires_at':now+600}
    raw = json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
    # The separate signer has exited and removed its private key before the
    # Django client below is created. Only public key and signature remain.
    signer = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('fixture_sign.py'))],
                            input=raw,capture_output=True,check=True,timeout=30,
                            env={'PATH':'/usr/bin:/bin','HOME':str(base),'LANG':'C'})
    output = json.loads(signer.stdout)
    if set(output) != {'public_b64','signature_b64'}:
        raise ValueError('fixture signature unavailable')
    public = base64.b64decode(output['public_b64'],validate=True)
    signature = base64.b64decode(output['signature_b64'],validate=True)
    for name, data in (('signer.pem',public),('config.json',raw),('config.sig',signature)):
        (config/name).write_bytes(data); (config/name).chmod(0o600)
    registry = load_signed_registry(config_root=config,secrets_root=secrets,owner_uid=os.getuid(),service_group=os.getgid(),
        config_key_sha256=_hash(public),openssl_sha256=_hash(Path('/usr/bin/openssl').read_bytes()))

    # Fixture-only function pins. Production uses immutable release pins and
    # never accepts these values from a request or fixture input.
    function_rows=admin.execute("""SELECT n.nspname,p.proname,pg_catalog.pg_get_functiondef(p.oid),r.rolname,p.prosecdef
        FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
        JOIN pg_catalog.pg_roles r ON r.oid=p.proowner WHERE p.pronargs=0 AND
        ((n.nspname='ledger' AND p.proname='current_company') OR
         (n.nspname='lajur_private' AND p.proname IN ('current_actor','current_company')) OR
         (n.nspname='lajur_identity' AND p.proname='lock_draft_authority'))""").fetchall()
    expected_owners={'ledger.current_company':('lajur_fixture_migrator',False),
        'lajur_private.current_actor':('lajur_report_resolver',True),
        'lajur_private.current_company':('lajur_report_resolver',True),
        'lajur_identity.lock_draft_authority':('lajur_draft_fence_owner',True)}
    fixture_pins={}
    for schema,name,definition,owner,definer in function_rows:
        key=schema+'.'+name
        if key in fixture_pins or (owner,definer)!=expected_owners.get(key):raise ValueError('fixture function unavailable')
        fixture_pins[key]={'sha256':_hash(definition.encode()),'owner':owner,'security_definer':definer}
    if set(fixture_pins)!=set(expected_owners):raise ValueError('fixture function unavailable')

    # Run the web test in a separate process after the signer has exited. The
    # child receives only synthetic identity/tenant credentials, never the
    # fixture administrator connection or migrator password.
    app_root = Path(__file__).resolve().parent.parent
    worker = Path(__file__).with_name('route_pg_worker.py')
    program = ('import runpy,sys;sys.path.insert(0,sys.argv[1]+"/runtime");sys.path.insert(0,sys.argv[1]);'
               'runpy.run_path(sys.argv[2],run_name="__main__")')
    env = {'PATH':'/usr/bin:/bin','HOME':str(base),'LANG':'C','LC_ALL':'C',
        'DJANGO_SETTINGS_MODULE':'hosted_profile.settings','LAJUR_HOSTED_HOST':'lajur.example.test',
        'LAJUR_HOSTED_DJANGO_SECRET':passwords['django_secret'],
        'LAJUR_HOSTED_IDENTITY_HOST':'identity.railway.internal','LAJUR_HOSTED_IDENTITY_DB':'lajur_draft_fixture',
        'LAJUR_HOSTED_IDENTITY_USER':'fixture_identity_web','LAJUR_HOSTED_IDENTITY_PASSWORD':passwords['identity'],
        'LAJUR_HOSTED_IDENTITY_CA':str(ca)}
    data=json.dumps({'base':str(base),'company_a':str(company_ids['a']),
                     'company_b':str(company_ids['b']),'login_password':passwords['login'],'port':port,'reopen':reopen,'fixture_function_pins':fixture_pins}).encode()
    result=subprocess.run([sys.executable,'-I','-B','-c',program,str(app_root),str(worker)],
                          env=env,input=data,capture_output=True,timeout=120)
    if result.returncode:
        lines=result.stderr.decode('ascii',errors='replace').splitlines()
        diagnostic=lines[-1] if lines else ''
        if re.fullmatch(r'WORKER_FAILURE stage=(?:worker_setup|django_setup|signed_registry|identity_probe|admin_denial|reader_preflight_a|reader_preflight_b|login_a|company_a|draft_form_a|draft_save_a|logout_relogin_a|draft_reopen_a|login_company_b|draft_isolation_b|draft_save_b|report_a_before|report_a_after|report_b|viewer_denied|reader_missing) category=(?:AssertionError|ValueError|PermissionDenied|OperationalError|ProgrammingError|IntegrityError|OTHER) sqlstate=(?:[0-9A-Z]{5}|NONE) admin=(?:not_applicable|not_attempted|unclassified_error|password_denied|unexpected_success) http=(?:[1-5][0-9]{2}|NONE) checkpoint=(?:none|(?:membership|access|registry|registry_validate|identity|role_connect|fence|catalog|accounts|reader_guard|report_query)_(?:entered|passed)|reader_guard_(?:pins|principal|tables|policies|writes|schemas|execute_acl)|access_denied)',diagnostic):
            print(diagnostic,flush=True)
        raise RuntimeError('fixture web worker failed')
    value=json.loads(result.stdout)
    if (set(value)!={'draft_id','draft_b_id'} or str(UUID(value['draft_id']))!=value['draft_id']
        or str(UUID(value['draft_b_id']))!=value['draft_b_id'] or value['draft_id']==value['draft_b_id']):
        raise ValueError('fixture worker result unavailable')
    identity=value['draft_id']
    if admin.execute("SELECT count(*) FROM lajur_identity.django_runtime_auditevent WHERE action='manual_draft.created' AND payload->>'draft_id'=%s",(identity,)).fetchone()!=(1,):
        raise AssertionError('fixture audit unavailable')
    if admin.execute("SELECT count(*) FROM lajur_identity.django_runtime_auditevent WHERE action='manual_draft.created' AND payload->>'draft_id'=%s",(value['draft_b_id'],)).fetchone()!=(1,):
        raise AssertionError('fixture audit unavailable')
    if admin.execute("SELECT count(*) FROM ledger.journal_entries").fetchone()!=(4,):
        raise AssertionError('fixture posting boundary unavailable')
    print('PASS synthetic route login, draft, atomic audit and reopen; operational admission not tested',flush=True)
    return value
