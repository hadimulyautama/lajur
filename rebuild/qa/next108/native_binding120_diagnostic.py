"""Scoped source120 binding proof; never replaces a required job/status.

Run the original substantive source, five-principal and immutable-image checks
through a genuine private GitHub push and the already approved owned PG18.7
socket factory. No forged pull_request event, network/TLS/clock change, upload,
grant, operational connection, workflow waiver or deployment.
"""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/source120-bindings'
SCOPES=('source','readiness','image')
MODULES={'source':'native_successor_contract110','readiness':'native_successor_readiness110','image':'native_runtime76_image110'}
PREFIXES={'source':'NEXT110_SUCCESSOR_CONTRACT_RESULT=','readiness':'NEXT110_SUCCESSOR_READINESS_RESULT=','image':'NEXT110_SUCCESSOR_INSTALLER_RESULT='}

def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  for line in r.stdout.splitlines():
   if line.startswith(('NEXT110_SUCCESSOR_','NEXT110_RUNTIME76_')):print(line,flush=True)
  raise RuntimeError('Scoped binding fixture failed: '+args[0])
 return r.stdout

def identity():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit()
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 return rid,attempt

def clean_one(scope,rid,attempt):
 name='lajur-binding120-'+scope+'-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0]
 assert info['Config']['Labels']['lajur.qa.run']==rid and info['Config']['Labels']['lajur.qa.scope']==scope
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_BINDING120_'+scope.upper()+'_FIXTURE_AND_VOLUME_REMOVED',flush=True)

def host():
 import secrets
 rid,attempt=identity();image=os.environ['PERIOD_QA_IMAGE'];observed=[]
 assert image=='lajur-binding120-qa:'+rid+'-'+attempt
 for scope in SCOPES:
  name='lajur-binding120-'+scope+'-'+rid+'-'+attempt
  try:
   run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--label','lajur.qa.scope='+scope,
    '--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),
    '-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,
    'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
   for _ in range(100):
    if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
    time.sleep(.1)
   else:raise TimeoutError('Owned source120 fixture startup')
   info=json.loads(run(['docker','inspect',name]))[0]
   assert info['Config']['Labels']['lajur.qa.run']==rid and info['Config']['Labels']['lajur.qa.scope']==scope
   assert info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
   assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
   run(['docker','exec',name,'mkdir','-p','/qa108/src'])
   for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
   output=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY',
    '-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B',
    '/qa108/src/rebuild/qa/next108/native_binding120_diagnostic.py','--inside',scope],600)
   lines=[x for x in output.splitlines()if x.startswith(PREFIXES[scope])];assert len(lines)==1
   result=json.loads(lines[0].split('=',1)[1]);assert result['beta_changed']is False and result['full_ci']is False
   assert all(x['status']=='PASS'for x in result['checks'])
   if scope=='image':assert 'NEXT110_RUNTIME76_IMAGE_RESOURCES_VERIFIED'in output
   observed.append(dict(scope=scope,result=result));print(lines[0],flush=True)
  finally:clean_one(scope,rid,attempt)
 print('NEXT110_BINDING120_DIAGNOSTIC_RESULT='+json.dumps(dict(status='VERIFIED_SCOPED_BINDING_NOT_REQUIRED_JOB_STATUS_OR_HTTP_TLS',
  candidate=os.environ['CANDIDATE_SHA'],scopes=observed,existing_workflows_changed=False,required_status_replaced=False,
  beta_changed=False,full_ci=False,limits=['No native RustHTTP/privateTLS proof','No required check or artifact-upload success substituted',
  'Original inside checks preserved; host is a genuine push with the same physical socket factory, not a forged PR event']),sort_keys=True),flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--cleanup']:
  rid,attempt=identity()
  for scope in SCOPES:clean_one(scope,rid,attempt)
 elif len(sys.argv)==3 and sys.argv[1]=='--inside':
  scope=sys.argv[2];assert scope in SCOPES
  assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
  assert not any(k.startswith('RAILWAY_')for k in os.environ)
  sys.path[:0]=['/qa108/src/rebuild/qa/next108']
  __import__(MODULES[scope]).inside()
 else:
  assert not sys.argv[1:];host()
