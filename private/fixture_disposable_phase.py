"""Run one real installer phase on the guarded build-only PG cluster.

All metadata, pins and user credentials here are synthetic. Each invocation is
a fresh process and the signed registry is verified before installing anything.
"""
import base64,hashlib,io,json,os,re,stat,sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


def main():
    if len(sys.argv)!=3 or sys.argv[1] not in ('migrate','authority','seed') or sys.argv[2] not in ('valid','wrong'):raise ValueError
    action,mode=sys.argv[1:]
    data=json.load(sys.stdin);root=Path(data['root']).resolve(strict=True);st=root.lstat()
    if root.parent!=Path('/tmp').resolve() or not re.fullmatch(r'lajur-build-smoke\.[A-Za-z0-9]+',root.name) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
    directory=root/'fixture-disposable-registry';config=directory/'config';secret=directory/'secrets'
    from operator_registry import load_signed_registry
    registry=load_signed_registry(config_root=config,secrets_root=secret,owner_uid=os.getuid(),service_group=os.getgid(),config_key_sha256=hashlib.sha256((config/'signer.pem').read_bytes()).hexdigest(),openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    receipt=base64.b64decode(data['receipt'],validate=True);doc=json.loads(receipt);digest=hashlib.sha256(receipt).hexdigest()
    import allocate_qa as allocation,disposable_target as target,disposable_binding as binding,disposable_allocate as allocator,disposable_installer as installer,private_preflight,manual_pilot_trusted_source as trusted
    allocation.SOCKET=str(root);allocation.PGDATA=root/'data'
    import install_draft_authority as authority,install_draft_migrations as migration
    authority.SOCKET=str(root);migration.SOCKET=str(root)
    pins=dict(PROJECT='fixture-project',ENVIRONMENT='fixture-environment',SERVICE='fixture-service',VOLUME='fixture-volume',SOCKET=str(root),PGDATA=str(root/'data'))
    env=dict(RAILWAY_PROJECT_ID=pins['PROJECT'],RAILWAY_ENVIRONMENT_ID=pins['ENVIRONMENT'],RAILWAY_SERVICE_ID=pins['SERVICE'],RAILWAY_VOLUME_NAME=pins['VOLUME'])
    bound=dict(TRUSTED_RECEIPT_SHA256=digest,DEPLOYMENT_ID='fixture-deployment',VOLUME_ID='fixture-volume-id',IMAGE_SHA256='a'*64,SYSTEM_IDENTIFIER=doc['system_identifier'])
    values={'LAJUR_QA_MIGRATOR_PASSWORD':'fixture-migrator-password',
      'LAJUR_QA_DEMO_0_EMAIL':'owner-a@fixture.invalid','LAJUR_QA_DEMO_0_PASSWORD':'fixture-password-A',
      'LAJUR_QA_DEMO_1_EMAIL':'owner-b@fixture.invalid','LAJUR_QA_DEMO_1_PASSWORD':'fixture-password-B'}
    supplied=receipt+b' ' if mode=='wrong' else receipt
    phase_env={**env,**values,'LAJUR_DISPOSABLE_INSTALL_RECEIPT_B64':base64.b64encode(supplied).decode()}
    with patch.multiple(target,**pins),patch.multiple(binding,**bound),patch.dict(os.environ,phase_env,clear=True),patch.object(private_preflight,'HOST','fixture-beta.railway.internal'),patch.object(private_preflight,'CA_SHA256',registry.target.ca_sha256),patch.object(trusted,'_QA_HOST','fixture-beta.railway.internal'),patch.object(trusted,'_QA_CA_SHA256',registry.target.ca_sha256),patch.object(trusted,'load_server_registry',return_value=registry),patch.object(allocator,'APPROVED_INSTALL_RECEIPT_SHA256',digest),patch.object(sys,'argv',['disposable_installer.py',action]):
        if mode=='wrong':
            try:allocator._check_install_approval(supplied)
            except ValueError:pass
            else:raise AssertionError('fixture wrong receipt pin accepted')
            try:installer.main()
            except SystemExit:pass
            else:raise AssertionError('fixture wrong target accepted')
            print('PASS synthetic phase wrong target rejected',flush=True);return
        output=io.StringIO()
        with redirect_stdout(output):installer.main()
        if output.getvalue().strip()!='DISPOSABLE_PHASE_PASSED':raise ValueError
    print('PASS synthetic installer '+action,flush=True)
if __name__=='__main__':
    try:main()
    except Exception as exc:
        category=type(exc).__name__
        if category not in {'ValueError','AssertionError','OperationalError','ProgrammingError','IntegrityError','RuntimeError'}:category='OTHER'
        state=getattr(exc,'sqlstate',None)
        if not isinstance(state,str) or not re.fullmatch(r'[0-9A-Z]{5}',state):state='NONE'
        print('FIXTURE_PHASE_FAILURE category='+category+' sqlstate='+state,file=sys.stderr)
        raise SystemExit('fixture phase unavailable') from None
