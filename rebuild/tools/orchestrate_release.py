"""Stage the database phase only; reads actual status through Railway MCP.

No deployment is accepted here. All credentials stay in memory and are sent
to Railway CLI via stdin. The terminal prompts do not echo. The MCP proxy and
CLI must already be authenticated; this program never starts authentication.
"""
import argparse
import base64
import getpass
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time
import warnings

import stage_config as _stage_config
from stage_config import (PROJECT,ENVIRONMENT,DB,WEB,DOMAIN,VOLUME,PG_DEPLOYMENT,
                          WEB_DEPLOYMENT,generate_tls,validate_status)

PRIVATE_HOST='lajur-postgres-beta.railway.internal'
REPO='hadimulyautama/lajur'
BRANCH='rebuild/jurnal-inti'
CURRENT_PHASE='SETUP'


def derive(master,label):
    if not isinstance(master,str) or len(master)<24: raise ValueError('Master terlalu pendek')
    digest=hmac.new(master.encode('utf-8'),(ENVIRONMENT+':'+label).encode('ascii'),hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode('ascii').rstrip('=')


def sealed(value): return {'value':value,'isSealed':True}


def build_db_patch(commit,host,certificate,key,master,tester_a,tester_b):
    if not re.fullmatch(r'[0-9a-f]{40}',commit): raise ValueError('Commit tidak sesuai')
    if host!=PRIVATE_HOST: raise ValueError('Hostname tidak sesuai')
    for value in (tester_a,tester_b):
        if not isinstance(value,str) or not 16<=len(value)<=256 or any(c in value for c in '\x00\r\n'):
            raise ValueError('Kata sandi penguji tidak sesuai')
    if tester_a==tester_b or tester_a==master or tester_b==master: raise ValueError('Kata sandi harus berbeda')
    if 'BEGIN CERTIFICATE' not in certificate or 'PRIVATE KEY' not in key: raise ValueError('Sertifikat tidak sesuai')
    v={'LAJUR_PG_MODE':{'value':'private-tls'},
       'LAJUR_PILOT_ACTION':{'value':'install-synthetic'},
       'LAJUR_PG_CERT_PEM':{'value':certificate},'LAJUR_PG_CA_PEM':{'value':certificate},
       'LAJUR_PG_KEY_PEM':sealed(key),
       'LAJUR_PILOT_IDENTITY_PASSWORD':sealed(derive(master,'identity')),
       'LAJUR_PILOT_A_ROLE_PASSWORD':sealed(derive(master,'tenant-a')),
       'LAJUR_PILOT_B_ROLE_PASSWORD':sealed(derive(master,'tenant-b')),
       'LAJUR_PILOT_A_LOGIN_PASSWORD':sealed(tester_a),
       'LAJUR_PILOT_B_LOGIN_PASSWORD':sealed(tester_b)}
    return {'services':{DB:{
       'source':{'repo':REPO,'branch':BRANCH,'commitSha':commit},
       'configFile':'/rebuild/railway-pg.json',
       'build':{'builder':'DOCKERFILE','dockerfilePath':'rebuild/Dockerfile.pg-runtime'},
       'deploy':{'startCommand':'/usr/local/bin/lajur-pg-start'},
       'variables':v}}}


def signed_receipt(master,commit,host,certificate,patch_id):
    if not patch_id or host!=PRIVATE_HOST or not re.fullmatch(r'[0-9a-f]{40}',commit):
        raise ValueError('Receipt tidak sesuai')
    public={'environmentId':ENVIRONMENT,'serviceId':DB,'volumeId':VOLUME,
            'commit':commit,'privateHost':host,'certificate':certificate,'patchId':patch_id}
    raw=json.dumps(public,sort_keys=True,separators=(',',':')).encode('utf-8')
    public['mac']=hmac.new(derive(master,'receipt').encode('ascii'),raw,hashlib.sha256).hexdigest()
    return public


def verify_receipt(master,receipt):
    if not isinstance(receipt,dict) or set(receipt)!={'environmentId','serviceId','volumeId','commit','privateHost','certificate','patchId','mac'}:
        raise ValueError('Receipt tidak sesuai')
    public={k:v for k,v in receipt.items() if k!='mac'}
    expected=signed_receipt(master,public['commit'],public['privateHost'],public['certificate'],public['patchId'])
    if public['environmentId']!=ENVIRONMENT or public['serviceId']!=DB or public['volumeId']!=VOLUME or not hmac.compare_digest(str(receipt['mac']),expected['mac']):
        raise ValueError('Receipt tidak sesuai')
    return public


def build_web_patch(master,receipt):
    public=verify_receipt(master,receipt)
    v={'LAJUR_PUBLIC_HOST':{'value':DOMAIN},'LAJUR_DB_HOST':{'value':PRIVATE_HOST},
       'LAJUR_DB_NAME':{'value':'postgres'},'LAJUR_DB_USER':{'value':'lajur_pilot_identity'},
       'LAJUR_DB_SERVICE_ID':{'value':DB},'LAJUR_POSTING_ENABLED':{'value':'1'},
       'LAJUR_DB_CA_PEM':{'value':public['certificate']},
       'LAJUR_CSRF_SECRET':sealed(derive(master,'csrf')),
       'LAJUR_DB_PASSWORD':sealed(derive(master,'identity')),
       'LAJUR_ROLE_PASSWORDS_JSON':sealed(json.dumps({'lajur_pilot_a':derive(master,'tenant-a'),
                                                      'lajur_pilot_b':derive(master,'tenant-b')},separators=(',',':')))}
    return {'services':{WEB:{
       'source':{'repo':REPO,'branch':BRANCH,'commitSha':public['commit']},
       'configFile':'railway.json','build':{'builder':'DOCKERFILE','dockerfilePath':'rebuild/Dockerfile'},
       'deploy':{'startCommand':'python -B /app/start.py','healthcheckPath':'/health'},
       'variables':v}}}


class RailwayMCP:
    def __init__(self):
        self.proc=subprocess.Popen(['railway','mcp'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL,bufsize=0)
        self.counter=0
        self._request('initialize',{'protocolVersion':'2025-03-26','capabilities':{},
                                    'clientInfo':{'name':'lajur-release','version':'1'}})
        self._send({'jsonrpc':'2.0','method':'notifications/initialized'})
        data=self._request('tools/list',{})
        self.names={x.get('name') for x in data.get('tools',[]) if isinstance(x,dict)}
    def _send(self,value):
        self.proc.stdin.write(json.dumps(value,separators=(',',':')).encode()+b'\n')
        self.proc.stdin.flush()
    def _request(self,method,params):
        self.counter+=1; request_id=self.counter
        self._send({'jsonrpc':'2.0','id':request_id,'method':method,'params':params})
        selector=selectors.DefaultSelector()
        selector.register(self.proc.stdout,selectors.EVENT_READ)
        deadline=time.monotonic()+20
        try:
            while time.monotonic()<deadline:
                if not selector.select(max(0,deadline-time.monotonic())): break
                line=self.proc.stdout.readline(2_000_001)
                if not line or len(line)>2_000_000: break
                response=json.loads(line)
                if response.get('id')!=request_id: continue
                if 'error' in response: raise ValueError('Pembacaan Railway gagal')
                return response.get('result',{})
        finally: selector.close()
        raise TimeoutError('Pembacaan Railway terhenti') if time.monotonic()>=deadline else ValueError('Pembacaan Railway terhenti')
    def call(self,names,args):
        name=next((name for name in names if name in self.names),None)
        if name is None: raise ValueError('Pembacaan Railway tidak tersedia')
        result=self._request('tools/call',{'name':name,'arguments':args})
        if result.get('isError'): raise ValueError('Pembacaan Railway gagal')
        structured=result.get('structuredContent')
        if not isinstance(structured,dict): raise ValueError('Format Railway tidak sesuai')
        return structured
    def close(self):
        self.proc.terminate()
        try: self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait(timeout=5)


def read_scope(client,host):
    status=client.call(('get-status','get_status'),{'projectId':PROJECT,'environmentId':ENVIRONMENT})
    staged=client.call(('get-staged-changes','get_staged_changes'),{'projectId':PROJECT,'environmentId':ENVIRONMENT})
    if staged.get('environment',{}).get('id')!=ENVIRONMENT or staged.get('staged') is not None or staged.get('resources')!=[] or staged.get('sharedVariables')!=[]:
        raise ValueError('Ada patch lain atau status tidak lengkap')
    status['observedAt']=time.time()
    by_id={s.get('id'):s for s in status.get('services',[])}
    if DB not in by_id: raise ValueError('Database tidak tersedia')
    # The platform-provided domain is read separately by the caller using
    # railway run, never supplied by a manually edited status document.
    by_id[DB]['privateDomain']=host
    validate_status(status,host)
    return status


def read_private_host(run=subprocess.run):
    cmd=['railway','run','--project',PROJECT,'--environment',ENVIRONMENT,'--service',DB,'--no-local',
         'python3','-c','import os; print(os.environ.get("RAILWAY_PRIVATE_DOMAIN",""))']
    result=run(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=False,timeout=30)
    host=result.stdout.decode('ascii','strict').strip()
    if result.returncode or host!=PRIVATE_HOST: raise ValueError('Hostname Railway belum terverifikasi')
    return host


class SafeFailure(ValueError):
    def __init__(self,stage,category):
        self.stage=stage
        self.category=category
        super().__init__('Pemeriksaan ditahan')


def phase_call(stage,operation):
    try: return operation()
    except SafeFailure: raise
    except (subprocess.TimeoutExpired,TimeoutError):
        raise SafeFailure(stage,'TIMEOUT') from None
    except Exception:
        raise SafeFailure(stage,'REJECTED') from None


def validate_inputs(master,tester_a,tester_b):
    if not isinstance(master,str) or len(master)<24:
        raise SafeFailure('INPUT','KEY_INVALID')
    for value in (tester_a,tester_b):
        if not isinstance(value,str) or not 16<=len(value)<=256 or any(c in value for c in '\x00\r\n'):
            raise SafeFailure('INPUT','TESTER_INVALID')
    if tester_a==tester_b or tester_a==master or tester_b==master:
        raise SafeFailure('INPUT','DUPLICATE')


def run_preflight(client,*,run=subprocess.run):
    # This path has no credentials, staging command, receipt or deploy.
    host=phase_call('PREFLIGHT_HOST',lambda: read_private_host(run=run))
    phase_call('PREFLIGHT_STATUS',lambda: read_scope(client,host))
    phase_call('PREFLIGHT_TLS',lambda: generate_tls(host,run=run))
    return True


def stage_database(status,commit,host,master,tester_a,tester_b,*,run=subprocess.run):
    # Validation must finish before TLS generation or any staging command.
    validate_inputs(master,tester_a,tester_b)
    phase_call('STATUS_RECHECK',lambda: validate_status(status,host))
    key,cert=phase_call('TLS',lambda: generate_tls(host,run=run))
    patch=phase_call('INPUT',lambda: build_db_patch(commit,host,cert,key,master,tester_a,tester_b))
    cmd=['railway','environment','edit','--project',PROJECT,'--environment',ENVIRONMENT,'--stage','--json']
    result=phase_call('CLI_STAGE',lambda: run(cmd,input=json.dumps(patch).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=60))
    if result.returncode: raise SafeFailure('CLI_STAGE','REJECTED')
    def verify_reply():
        response=json.loads(result.stdout)
        if response.get('staged') is not True or response.get('committed') is not False or response.get('environmentId')!=ENVIRONMENT or response.get('environmentName')!='accounting':
            raise ValueError('Receipt tidak sesuai')
    phase_call('RECEIPT',verify_reply)
    return cert



def prompt_credentials():
    # getpass can otherwise fall back to echoed stdin in unattended sessions.
    try:
        tty=os.open('/dev/tty',os.O_RDWR | getattr(os,'O_NOCTTY',0))
    except OSError:
        raise ValueError('Terminal terlindung tidak tersedia') from None
    try:
        if not os.isatty(tty): raise ValueError('Terminal terlindung tidak tersedia')
    finally:
        os.close(tty)
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        try:
            master=getpass.getpass('Kunci dari penyimpan rahasia: ')
            first=getpass.getpass('Kata sandi penguji A: ')
            second=getpass.getpass('Kata sandi penguji B: ')
        except (getpass.GetPassWarning,EOFError,OSError):
            raise ValueError('Input tersembunyi tidak tersedia') from None
    return master,first,second



def verify_checkout(root,helper_commit,source_commit,*,run=subprocess.run):
    if not re.fullmatch(r'[0-9a-f]{40}',helper_commit or '') or not re.fullmatch(r'[0-9a-f]{40}',source_commit or ''):
        raise ValueError('Commit tidak sesuai')
    root=str(Path(root).resolve())
    def git(*args):
        result=run(['git','-C',root,*args],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=False,timeout=10)
        if result.returncode: raise ValueError('Checkout atau referensi tidak sesuai')
        return result.stdout
    if git('rev-parse','--verify','HEAD').decode('ascii','strict').strip()!=source_commit:
        raise ValueError('Checkout source tidak sesuai')
    git('diff','--quiet','HEAD','--','rebuild')
    git('merge-base','--is-ancestor',source_commit,'refs/remotes/origin/rebuild/jurnal-inti')
    git('merge-base','--is-ancestor',helper_commit,'refs/remotes/origin/support/lajur-readonly-diagnostic')
    for actual,repo_path in ((Path(__file__).resolve(),'rebuild/tools/orchestrate_release.py'),
                             (Path(_stage_config.__file__).resolve(),'rebuild/tools/stage_config.py')):
        expected=git('show',helper_commit+':'+repo_path)
        if len(expected)>1_000_000 or not hmac.compare_digest(actual.read_bytes(),expected):
            raise ValueError('Helper tidak sesuai dengan commit')
    return True


def main():
    global CURRENT_PHASE
    parser=argparse.ArgumentParser(description='Siapkan patch database Lajur; tidak menerapkan deployment.')
    parser.add_argument('--preflight',action='store_true',help='Hanya pemeriksaan baca-saja dan TLS sintetis')
    parser.add_argument('--commit',help='SHA source database yang telah direview')
    parser.add_argument('--helper-commit',help='SHA helper diagnostik yang telah direview')
    parser.add_argument('--checkout',default='.',help='Checkout source database yang sudah ada')
    parser.add_argument('--receipt-fd',type=int,help='FD penyimpanan receipt publik yang sah')
    args=parser.parse_args()
    if args.preflight:
        client=phase_call('PREFLIGHT_CONNECTION',RailwayMCP)
        try:
            run_preflight(client)
            print('PREFLIGHT=PASS')
        finally: client.close()
        return
    if args.commit is None or args.helper_commit is None or args.receipt_fd is None: raise ValueError('Commit tidak sesuai')
    os.fstat(args.receipt_fd)
    if fcntl.fcntl(args.receipt_fd,fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY:
        raise ValueError('FD receipt tidak dapat ditulis')
    client=RailwayMCP()
    try:
        verify_checkout(args.checkout,args.helper_commit,args.commit)
        host=read_private_host()
        status=read_scope(client,host)
        CURRENT_PHASE='PROMPT'
        master,first,second=prompt_credentials()
        # Refresh hostname, target and pending-work immediately after prompts.
        validate_inputs(master,first,second)
        if phase_call('HOST_RECHECK',read_private_host)!=host: raise SafeFailure('HOST_RECHECK','REJECTED')
        status=phase_call('STATUS_RECHECK',lambda: read_scope(client,host))
        cert=stage_database(status,args.commit,host,master,first,second)
        CURRENT_PHASE='READBACK'
        staged=phase_call('READBACK',lambda: client.call(('get-staged-changes','get_staged_changes'),{'projectId':PROJECT,'environmentId':ENVIRONMENT}))
        resources=staged.get('resources')
        if staged.get('environment',{}).get('id')!=ENVIRONMENT or not staged.get('staged') or not isinstance(resources,list) or len(resources)!=1 or resources[0].get('id')!=DB or resources[0].get('action')!='update' or staged.get('sharedVariables')!=[] or staged.get('destructive') is not False:
            raise ValueError('Patch Railway perlu diperiksa')
        changes=resources[0].get('changes')
        if not isinstance(changes,list) or not changes: raise ValueError('Patch Railway perlu diperiksa')
        prefix='services.'+DB+'.'
        allowed_vars={'LAJUR_PG_MODE','LAJUR_PILOT_ACTION','LAJUR_PG_CERT_PEM','LAJUR_PG_CA_PEM',
                      'LAJUR_PG_KEY_PEM','LAJUR_PILOT_IDENTITY_PASSWORD','LAJUR_PILOT_A_ROLE_PASSWORD',
                      'LAJUR_PILOT_B_ROLE_PASSWORD','LAJUR_PILOT_A_LOGIN_PASSWORD','LAJUR_PILOT_B_LOGIN_PASSWORD'}
        def approved_path(path):
            if not isinstance(path,str) or not path.startswith(prefix): return False
            suffix=path[len(prefix):]
            if suffix.startswith('variables.'):
                return suffix.split('.')[1] in allowed_vars
            return suffix=='configFile' or suffix.startswith('source.') or suffix.startswith('build.') or suffix=='deploy.startCommand'
        if any(change.get('destructive') or not approved_path(change.get('path')) for change in changes):
            raise ValueError('Patch Railway berisi perubahan lain')
        seen_vars={change['path'][len(prefix):].split('.')[1] for change in changes
                   if change['path'][len(prefix):].startswith('variables.')}
        if seen_vars!=allowed_vars: raise ValueError('Variabel patch tidak lengkap')
        detail=phase_call('READBACK',lambda: client.call(('get-service-config','get_service_config'),{'projectId':PROJECT,'environmentId':ENVIRONMENT,'serviceId':DB}))
        staged_cfg=(detail.get('staged') or {}).get('config') or {}
        source=staged_cfg.get('source') or {}
        build=staged_cfg.get('build') or {}
        deploy=staged_cfg.get('deploy') or {}
        if source.get('repo')!=REPO or source.get('branch')!=BRANCH or source.get('commitSha')!=args.commit or source.get('image') is not None or build.get('dockerfilePath')!='rebuild/Dockerfile.pg-runtime' or build.get('builder')!='DOCKERFILE' or staged_cfg.get('configFile')!='/rebuild/railway-pg.json' or deploy.get('startCommand')!='/usr/local/bin/lajur-pg-start':
            raise ValueError('Source database belum cocok')
        patch_id=staged['staged']['patchId']
        CURRENT_PHASE='RECEIPT'
        receipt=phase_call('RECEIPT',lambda: signed_receipt(master,args.commit,host,cert,patch_id))
        def write_receipt():
            with os.fdopen(os.dup(args.receipt_fd),'w',encoding='utf-8') as handle:
                json.dump(receipt,handle,separators=(',',':'))
        phase_call('RECEIPT',write_receipt)
        print('Patch database disiapkan untuk review; belum diterapkan.')
    finally: client.close()


if __name__=='__main__':
    try: main()
    except SafeFailure as failure:
        print('DIAG_STAGE='+failure.stage+' CATEGORY='+failure.category,file=sys.stderr)
        print('Periksa patch tertunda sebelum tindakan berikutnya. Deployment belum diterapkan.',file=sys.stderr)
        raise SystemExit(1) from None
    except Exception:
        print('DIAG_STAGE='+CURRENT_PHASE+' CATEGORY=REJECTED',file=sys.stderr)
        print('Periksa patch tertunda sebelum tindakan berikutnya. Deployment belum diterapkan.',file=sys.stderr)
        raise SystemExit(1) from None
