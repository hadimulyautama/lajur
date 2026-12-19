"""One owned synthetic capacity job; never connects to Railway or hosted DB."""
import json,os,re,secrets,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/perf-scale124'
def run(args,timeout=90):
 try:r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 except subprocess.TimeoutExpired as e:
  out=e.stdout or b''
  if isinstance(out,bytes):out=out.decode(errors='replace')
  for line in out.splitlines():
   if line.startswith('PERF119_'):print(line,flush=True)
  raise TimeoutError('Owned capacity stage deadline')from None
 for line in r.stdout.splitlines():
  if line.startswith('PERF119_'):print(line,flush=True)
 if r.returncode:
  # Only error category and source basename/line; never raw stderr, SQL,
  # connection arguments, environment values or credentials.
  classes=re.findall(r'(?m)^([A-Za-z][A-Za-z0-9_]*(?:Error|Exception)):',r.stderr)
  frames=[dict(file=Path(name).name,line=int(number))for name,number in re.findall(r'File "([^"]+)", line ([0-9]+)',r.stderr)[-5:]]
  missing=re.search(r"No module named '([A-Za-z0-9_.]+)'",r.stderr)
  reason='python-input-unreadable'if"can't open file"in r.stderr else'python-import-or-preflight'if classes else'command-exit'
  print('PERF119_HOST_COMMAND_FAILURE='+json.dumps(dict(command=Path(args[0]).name,returncode=r.returncode,reason=reason,exception=classes[-1]if classes else None,missing_module=missing[1]if missing else None,frames=frames)),flush=True)
  raise RuntimeError('Owned capacity command failed: '+Path(args[0]).name)
 return r.stdout
def host(cleanup_only=False):
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'and os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('PG','RAILWAY_','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH and event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit()
 # ast.parse alone accepts repeated keyword arguments; compile catches them
 # without executing the diagnostic or creating a fixture/bytecode file.
 for part in('capacity124.py','capacity_host124.py','observer.py','request214.py'):
  path=ROOT/'rebuild/qa/perf119'/part
  compile(path.read_text(),str(path),'exec')
 runtime='cadd16f42f113be3881f2ac7022847c59b96c3c6'
 allowed=set([".github/workflows/scale124.yml","rebuild/qa/perf119/capacity124.py","rebuild/qa/perf119/capacity_host124.py","rebuild/qa/perf119/Dockerfile.period-delta","rebuild/qa/perf119/observer.py","rebuild/qa/perf119/request214.py","rebuild/qa/perf119/manifest214.json","rebuild/qa/perf119/test_request214.py","rebuild/qa/perf119/FACTORY214-REVIEW.md"])
 # Git object metadata only: reject any product/host/auth/SQL/role change.
 run(['git','merge-base','--is-ancestor',runtime,'HEAD'])
 changed=set(run(['git','diff','--name-only',runtime,'HEAD']).splitlines())
 assert changed and changed<=allowed, 'Current140 QA-only source binding failed'
 name='lajur-scale124-'+rid+'-'+attempt
 def inspect():return json.loads(run(['docker','inspect',name]))[0]
 def cleanup():
  if subprocess.run(['docker','inspect',name],capture_output=True).returncode:return
  info=inspect();assert info['Config']['Labels']['lajur.qa.run']==rid and info['Config']['Labels']['lajur.qa.scope']=='capacity124'
  run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
  print('PERF119_SCALE_FIXTURE_VOLUME_REMOVED',flush=True)
 if cleanup_only:cleanup();return
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--label','lajur.qa.scope=capacity124','--network','none','--cpus','2','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERF124_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  for _ in range(150):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned capacity PG startup')
  info=inspect();assert info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==2000000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  run(['docker','exec',name,'install','-d','-o','postgres','-g','postgres','/qa124'])
  for part in('rebuild','backend','docs','.github','frontend','contracts'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  command=['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/capacity124.py']
  output=run([*command,'--seed'],720)
  assert 'PERF119_SCALE_SEED_READY='in output
  run(['docker','update','--cpus','.5',name])
  info=inspect();assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000 and info['HostConfig']['NetworkMode']=='none'
  print('PERF119_SCALE_READ_LIMIT='+json.dumps(dict(cpu=.5,memory_bytes=500000000,seed_cpu_not_benchmark=True,network='none')),flush=True)
  output=run([*command,'--read'],300)
  assert 'PERF119_FOCUSED_RESULT='in output
 finally:cleanup()
if __name__=='__main__':host(sys.argv[1:]==['--cleanup'])
