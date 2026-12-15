"""NEW reviewed fixture-only component temporal job, no production or old workflow change."""
import json,os,sys,time,subprocess,hashlib,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def inside():
 from native_asset_financial import inside as shared
 def callback(ctx):
  from native_component_due110_case import run as case
  try:
   result=case(ctx)
   print('NEXT110_COMPONENT_DUE_RESULT='+json.dumps(dict(status='VERIFIED_COMPONENT_POSITIVE_DUE_NOT_RELEASE',result=result,checks=ctx['checks'],source_catalogue_sha256=ctx['catalogue_sha256'],host_clock_changed=False,beta_changed=False,full_ci=False,limits=['No final successor startup/identity ACL/RustHTTP or DB recovery claim','No full common Reports oracle']),sort_keys=True,default=str),flush=True)
  except BaseException as e:
   print('NEXT110_COMPONENT_DUE_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1400],passed=ctx['checks'])),flush=True);raise
 shared(extra_case=callback)

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 for line in r.stdout.splitlines():
  if line.startswith(('NEXT110_COMPONENT_SQLSTATE=','NEXT110_COMPONENT_RACE=')):print(line,flush=True)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_COMPONENT_DUE_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_','LD_','ASSET105_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']==BASE and event['head']['repo']['private']and event['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert event['head']['sha']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-component110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
 assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip(),'Uncertain previous operation; reconcile first'
 clock_tmp=tempfile.TemporaryDirectory(prefix='component110-clock-');directory=Path(clock_tmp.name);directory.chmod(0o755)
 try:
  import secrets
  source=ROOT/'rebuild/qa/next108/fixture_clock110.c'
  assert hashlib.sha256(source.read_bytes()).hexdigest()=='c08d74ff71f629d2c6bc365ad51f6c2c3fa4787a4cd9f28e7f09f958cdb5cd96'
  lib=directory/'libfixture_clock.so';run(['cc','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(lib),'-ldl']);lib.chmod(0o555)
  print('NEXT110_COMPONENT_CLOCK='+json.dumps(dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),library_sha256=hashlib.sha256(lib.read_bytes()).hexdigest(),scope='OWNED_DISPOSABLE_POSTMASTER_CHILD_ONLY')),flush=True)
  launcher="printf '0\\n' > /qa-clock-state/offset; chown postgres:postgres /qa-clock-state /qa-clock-state/offset; chmod 600 /qa-clock-state/offset; exec env LD_PRELOAD=/qa-clock/libfixture_clock.so ASSET105_FIXTURE_CLOCK=OWNED_SYNTHETIC_PG_ONLY ASSET105_CLOCK_FILE=/qa-clock-state/offset /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses= -c unix_socket_permissions=0770"
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+run_id,'--network','none','--cpus','.5','--memory','500000000','--memory-swap','500000000',
   '--mount','type=bind,source='+str(directory)+',target=/qa-clock,readonly','--tmpfs','/qa-clock-state:rw,noexec,nosuid,nodev,size=65536,mode=0700',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer',
   '--entrypoint','/bin/sh',image,'-ec',launcher])
  started=True
  for _ in range(100):
   r=subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True)
   if r.returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['Config']['Labels']['lajur.qa.run']==run_id and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
  assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  assert not any(x.startswith('LD_PRELOAD=')for x in info['Config']['Env']),'docker exec must retain real clock'
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in ['rebuild','backend','docs']:run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','ASSET110_TEMPORAL_REVIEW=OWNED_SYNTHETIC_PG_ONLY','-e','GITHUB_RUN_ID='+run_id,
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_component_due110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_COMPONENT_DUE_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_COMPONENT110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
  clock_tmp.cleanup();assert not directory.exists()
  print('OWNED_COMPONENT110_HOST_LIBRARY_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-component110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_COMPONENT110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
