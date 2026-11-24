"""Stage only the existing Lajur web after verifying Railway and the old receipt.
Never accepts deployments. Never prints secrets or payloads.
"""
import argparse, fcntl, getpass, hmac, json, os, re, subprocess, sys, warnings
from pathlib import Path
import orchestrate_release as r
import stage_config
import web_release_gate as gate

RESTART='9562ed18-dbf2-4394-a843-b308bc244286'
OLD_WEB='71b4b187-cd49-47ff-b66d-9b148ff55925'
OLD_SHA='088b0d346d8c2dfdd551c505a33cfe513b17fce2'

def verify_helper(root,helper,run=subprocess.run):
    if not re.fullmatch('[0-9a-f]{40}',helper or ''): raise ValueError('helper')
    root=str(Path(root).resolve())
    def git(*args):
        p=run(['git','-C',root,*args],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=False,timeout=10)
        if p.returncode: raise ValueError('checkout')
        return p.stdout
    if git('rev-parse','--verify','HEAD').decode().strip()!=gate.WEB_SHA: raise ValueError('source')
    git('diff','--quiet','HEAD','--','rebuild')
    git('merge-base','--is-ancestor',gate.WEB_SHA,'refs/remotes/origin/rebuild/jurnal-inti')
    git('merge-base','--is-ancestor',helper,'refs/remotes/origin/support/lajur-readonly-diagnostic')
    for actual,path in ((Path(__file__),'rebuild/tools/followup_release.py'),(Path(r.__file__),'rebuild/tools/orchestrate_release.py'),(Path(stage_config.__file__),'rebuild/tools/stage_config.py'),(Path(gate.__file__),'rebuild/tools/web_release_gate.py')):
        expected=git('show',helper+':'+path)
        if len(expected)>1000000 or not hmac.compare_digest(actual.resolve().read_bytes(),expected): raise ValueError('helper bytes')

def prompt_master():
    try: fd=os.open('/dev/tty',os.O_RDWR | getattr(os,'O_NOCTTY',0))
    except OSError: raise ValueError('tty') from None
    try:
        if not os.isatty(fd): raise ValueError('tty')
    finally: os.close(fd)
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        try: return getpass.getpass('Kunci operator yang sama: ')
        except (getpass.GetPassWarning,EOFError,OSError): raise ValueError('tty') from None

def read_receipt(path):
    flags=os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)
    fd=os.open(path,flags)
    try:
        st=os.fstat(fd)
        if not __import__('stat').S_ISREG(st.st_mode) or st.st_size>65536: raise ValueError('receipt')
        with os.fdopen(fd,'r',encoding='utf-8') as f:
            fd=-1
            return json.load(f)
    finally:
        if fd!=-1: os.close(fd)

def preflight(client,master,receipt,run=subprocess.run):
    host=r.read_private_host(run=run)
    if host!=r.PRIVATE_HOST: raise ValueError('host')
    args={'projectId':r.PROJECT,'environmentId':r.ENVIRONMENT}
    status=client.call(('get-status','get_status'),args)
    pending=client.call(('get-staged-changes','get_staged_changes'),args)
    if pending.get('environment',{}).get('id')!=r.ENVIRONMENT or pending.get('staged') is not None or pending.get('resources')!=[] or pending.get('sharedVariables')!=[] or pending.get('privateNetworkDisabled') is not None: raise ValueError('pending')
    db=client.call(('get-service-config','get_service_config'),dict(args,serviceId=r.DB))
    web=client.call(('get-service-config','get_service_config'),dict(args,serviceId=r.WEB))
    logs=client.call(('get-logs','get_logs'),{'projectId':r.PROJECT,'deploymentId':RESTART,'types':['deploy'],'limit':200})
    services=status.get('services') or []
    selected=[s for s in services if s.get('id')==r.WEB]
    if len(selected)!=1 or selected[0].get('latestDeployment',{}).get('id')!=OLD_WEB or selected[0].get('latestDeployment',{}).get('status')!='SUCCESS' or selected[0].get('volumes')!=[]: raise ValueError('web status')
    if web.get('service',{}).get('id')!=r.WEB or web.get('environment',{}).get('id')!=r.ENVIRONMENT or web.get('staged') is not None: raise ValueError('web config')
    cfg=web.get('config') or {}; source=cfg.get('source') or {}
    if source.get('repo')!=r.REPO or source.get('branch')!='railway/lajur-027-readonly-beta' or source.get('commitSha')!=OLD_SHA: raise ValueError('web source')
    domains=(cfg.get('networking') or {}).get('serviceDomains') or {}
    if set(domains)!={r.DOMAIN}: raise ValueError('web domain')
    patch=gate.web_patch(master,receipt,status,db,logs,RESTART)
    patch['services'][r.WEB]['configFile']='/railway.json'
    return patch

def stage(client,patch,run=subprocess.run):
    if set(patch.get('services',{}))!={r.WEB}: raise ValueError('scope')
    command=['railway','environment','edit','--project',r.PROJECT,'--environment',r.ENVIRONMENT,'--stage','--json']
    p=run(command,input=json.dumps(patch,separators=(',',':')).encode(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=False,timeout=60)
    if p.returncode: raise ValueError('stage')
    reply=json.loads(p.stdout)
    if reply.get('staged') is not True or reply.get('committed') is not False or reply.get('environmentId')!=r.ENVIRONMENT or reply.get('environmentName')!='accounting': raise ValueError('reply')
    args={'projectId':r.PROJECT,'environmentId':r.ENVIRONMENT}
    pending=client.call(('get-staged-changes','get_staged_changes'),args)
    resources=pending.get('resources')
    if pending.get('environment',{}).get('id')!=r.ENVIRONMENT or pending.get('destructive') is not False or pending.get('sharedVariables')!=[] or pending.get('privateNetworkDisabled') is not None or (pending.get('staged') or {}).get('status')!='STAGED' or not isinstance(resources,list) or len(resources)!=1: raise ValueError('readback')
    item=resources[0]; prefix='services.'+r.WEB+'.'
    if item.get('id')!=r.WEB or item.get('kind')!='service' or item.get('action')!='update': raise ValueError('resource')
    allowed={'LAJUR_PUBLIC_HOST','LAJUR_DB_HOST','LAJUR_DB_NAME','LAJUR_DB_USER','LAJUR_DB_SERVICE_ID','LAJUR_POSTING_ENABLED','LAJUR_DB_CA_PEM','LAJUR_CSRF_SECRET','LAJUR_DB_PASSWORD','LAJUR_ROLE_PASSWORDS_JSON'}
    found=set()
    sealed={'LAJUR_CSRF_SECRET','LAJUR_DB_PASSWORD','LAJUR_ROLE_PASSWORDS_JSON'}
    expected={(name,'encryptedValue') for name in allowed}|{(name,'isSealed') for name in sealed}
    for change in item.get('changes',[]):
        path=change.get('path','')
        if not path.startswith(prefix) or change.get('destructive') is True: raise ValueError('field')
        rest=path[len(prefix):]
        if rest.startswith('variables.'):
            parts=rest.split('.')
            if len(parts)!=3 or change.get('type') not in ('added','updated'): raise ValueError('variable')
            field=(parts[1],parts[2])
            if field not in expected or field in found: raise ValueError('variable')
            found.add(field)
        elif not (rest=='configFile' or rest.startswith('source.') or rest.startswith('build.') or rest in ('deploy.startCommand','deploy.healthcheckPath')): raise ValueError('field')
    if found!=expected: raise ValueError('variables')
    detail=client.call(('get-service-config','get_service_config'),dict(args,serviceId=r.WEB))
    staged=(detail.get('staged') or {}).get('config') or {}; source=staged.get('source') or {}
    if source.get('repo')!=r.REPO or source.get('branch')!=r.BRANCH or source.get('commitSha')!=gate.WEB_SHA or source.get('image') is not None or (staged.get('build') or {}).get('dockerfilePath')!='rebuild/Dockerfile' or (staged.get('deploy') or {}).get('healthcheckPath')!='/health': raise ValueError('web source readback')
    return (pending.get('staged') or {}).get('patchId')

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--checkout',required=True);parser.add_argument('--helper-commit',required=True);parser.add_argument('--receipt',required=True);args=parser.parse_args()
    verify_helper(args.checkout,args.helper_commit);receipt=read_receipt(args.receipt);master=prompt_master()
    client=r.RailwayMCP()
    try:
        patch=preflight(client,master,receipt)
        # Repeat every live check immediately before staging.
        patch=preflight(client,master,receipt)
        patch_id=stage(client,patch)
        if not patch_id: raise ValueError('patch')
        print('WEB_STAGE=PASS PATCH_ID='+patch_id+'; belum diterapkan.')
    finally: client.close()

if __name__=='__main__':
    try: main()
    except Exception:
        print('WEB_STAGE=HOLD; periksa perubahan tertunda Railway sebelum mencoba lagi.',file=sys.stderr)
        raise SystemExit(1) from None
