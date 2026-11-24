"""Run the deployed dedicated shell entrypoint using synthetic inputs only."""
import json,os,re,stat,subprocess,sys
from pathlib import Path

_KEYS=frozenset(('RAILWAY_PROJECT_ID','RAILWAY_ENVIRONMENT_ID','RAILWAY_SERVICE_ID',
 'RAILWAY_DEPLOYMENT_ID','RAILWAY_VOLUME_NAME','RAILWAY_VOLUME_MOUNT_PATH',
 'LAJUR_RELEASE_ANCHOR_B64','LAJUR_RELEASE_ANCHOR_SIGNATURE_B64','LAJUR_RELEASE_ANCHOR_SIGNER_B64',
 'LAJUR_RELEASE_RECEIPT_B64','LAJUR_RELEASE_RECEIPT_SIGNATURE_B64','LAJUR_RELEASE_RECEIPT_SIGNER_B64','LAJUR_CONFIG_JSON_B64',
 'LAJUR_CONFIG_SIGNATURE_B64','LAJUR_CONFIG_SIGNER_B64','LAJUR_DATABASE_CA_B64',
 'LAJUR_LEDGER_0_PASSWORD','LAJUR_LEDGER_1_PASSWORD','LAJUR_QA_MIGRATOR_PASSWORD','LAJUR_PILOT_IDENTITY_PASSWORD',
 'LAJUR_QA_DEMO_0_EMAIL','LAJUR_QA_DEMO_0_PASSWORD','LAJUR_QA_DEMO_1_EMAIL','LAJUR_QA_DEMO_1_PASSWORD'))


def invoke(action,mode,values,root):
    if action not in ('allocate','migrate','authority','seed','provision-credentials','check-credentials') or mode not in ('valid','wrong','badseed','badpassword'):
        raise ValueError('fixture action unavailable')
    if type(values) is not dict or set(values)!=_KEYS or any(type(v) is not str or '\x00' in v for v in values.values()):
        raise ValueError('fixture input unavailable')
    env={'PATH':'/usr/lib/postgresql/18/bin:/usr/local/bin:/usr/bin:/bin','HOME':str(root),'LANG':'C.UTF-8',**values}
    try:
        result=subprocess.run(['/usr/local/bin/lajur-dedicated-disposable',action],stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=75,env=env)
    except (OSError,subprocess.TimeoutExpired):
        raise RuntimeError('fixture executable unavailable') from None
    if mode=='valid':
        if result.returncode!=0 or result.stdout!=b'DEDICATED_DISPOSABLE_PHASE_PASSED\n' or result.stderr!=b'':
            raise RuntimeError('fixture phase unavailable')
    elif result.returncode!=1 or result.stdout!=b'' or result.stderr!=b'dedicated installer unavailable\n':
        raise AssertionError('fixture rejection unavailable')


def main():
    if len(sys.argv)!=4:raise ValueError
    root=Path(sys.argv[1]).resolve(strict=True);st=root.lstat()
    if root.parent!=Path('/tmp') or not re.fullmatch(r'lajur-dedicated-smoke\.[A-Za-z0-9]+',root.name) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o700:raise ValueError
    values=json.loads((root/'env.json').read_text());action,mode=sys.argv[2:]
    if mode=='wrong':values['RAILWAY_SERVICE_ID']='fixture-wrong-service'
    if mode=='badseed':values['LAJUR_QA_DEMO_1_PASSWORD']='short'
    if mode=='badpassword':values['LAJUR_PILOT_IDENTITY_PASSWORD']='short'
    invoke(action,mode,values,root)
    print('PASS dedicated fixture '+(action if mode=='valid' else mode+' rejected'),flush=True)
if __name__=='__main__':
    try:main()
    except Exception as e:
        name=type(e).__name__
        if name not in ('ValueError','AssertionError','OperationalError','ProgrammingError','IntegrityError','RuntimeError'):name='OTHER'
        state=getattr(e,'sqlstate',None)
        if not isinstance(state,str) or not re.fullmatch(r'[0-9A-Z]{5}',state):state='NONE'
        print('DEDICATED_FIXTURE_FAILURE category='+name+' sqlstate='+state,file=sys.stderr)
        raise SystemExit('dedicated fixture unavailable') from None
