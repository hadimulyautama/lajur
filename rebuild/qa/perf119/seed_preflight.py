"""Seed-only preflight on the existing owned PG18.7 factory, not HTTP/TLS proof."""
import json,os,secrets,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/perf119-fixture'
def run(args,timeout=90):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  for line in r.stdout.splitlines():
   if line.startswith(('PERF119_','NEXT110_COMBINED119_FAILURE=')):print(line,flush=True)
  raise RuntimeError('Owned seed preflight failed: '+Path(args[0]).name)
 return r.stdout
def host(cleanup_only=False,period_only=False,metadata_only=False,focused_only=False):
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('PG','RAILWAY_','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['ref']==BRANCH and event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit()
 name='lajur-perf119-seed-'+rid+'-'+attempt
 def cleanup():
  found=subprocess.run(['docker','inspect',name],text=True,capture_output=True)
  if found.returncode:return
  info=json.loads(found.stdout)[0]
  assert info['Config']['Labels']['lajur.qa.run']==rid and info['Config']['Labels']['lajur.qa.scope']=='perf119-seed'
  run(['docker','rm','-f','-v',name])
  assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
  print('PERF119_SEED_FIXTURE_VOLUME_REMOVED',flush=True)
 if cleanup_only:cleanup();return
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--label','lajur.qa.scope=perf119-seed','--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERF119_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  for _ in range(150):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned PG seed startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs','.github','frontend','contracts'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/perf119/seed_preflight.py','--inside-focused'if focused_only else'--inside-metadata'if metadata_only else'--inside-periods'if period_only else'--inside'],240 if focused_only else 180)
  lines=[x for x in out.splitlines()if x.startswith('PERF119_')]
  assert any(x.startswith('PERF119_FOCUSED_RESULT='if focused_only else'PERF119_METADATA_RESULT='if metadata_only else'PERF119_PERIOD_RESULT='if period_only else'PERF119_SEED_RESULT=')for x in lines)
  for line in lines:print(line,flush=True)
 finally:cleanup()
def inside(period_only=False,metadata_only=False,focused_only=False):
 sys.path[:0]=['/qa108/src/rebuild/qa/next108','/qa108/src/rebuild/qa/perf119']
 import native_combined119,native_pages
 def callback(ctx):
  import ast
  from app import catalogue_reads118 as catalogue,catalogue_grouped119 as product
  import grouped_catalogue as experiment
  def function(path,name):
   return next(n for n in ast.parse(Path(path).read_text()).body if isinstance(n,ast.FunctionDef)and n.name==name)
  assert ast.dump(function('/qa108/src/rebuild/app/catalogue_grouped119.py','grouped'),include_attributes=False)==ast.dump(function('/qa108/src/rebuild/qa/perf119/grouped_catalogue.py','grouped'),include_attributes=False)
  assert ast.dump(function('/qa108/src/rebuild/app/catalogue_reads118.py','_query'),include_attributes=False)==ast.dump(function('/qa108/src/rebuild/qa/perf119/baseline/catalogue_reads118.py','_query'),include_attributes=False)
  assert catalogue.QUERY==experiment.grouped(catalogue.UNGROUPED_QUERY)
  print('PERF119_GROUPED_SQL_EXACT_PROTOTYPE_BINDING_PASS',flush=True)
  data=native_pages.seed_documents(ctx)
  print('PERF119_SEED_RESULT='+json.dumps(dict(status='VERIFIED_SYNTHETIC_PUBLIC_WRITER_SEED_ONLY',manual_journals=len(data['proof_ids']),bank_evidence=len(data['banks']),bank_pairs=len(data['bank_review']['allocations']),future_schedules_not_processed=True,beta_changed=False,full_ci=False,http_tls_tested=False)),flush=True)
 if period_only:
  import period_delta
  callback=period_delta.run
 if metadata_only:
  import metadata_delta
  callback=metadata_delta.run
 if focused_only:
  import focused_final
  callback=focused_final.run
 try:native_combined119.inside(callback)
 except BaseException as error:
  import traceback
  frames=traceback.extract_tb(error.__traceback__)
  print('PERF119_SEED_FAILURE='+json.dumps(dict(type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None),message=(getattr(getattr(error,'diag',None),'message_primary',None)or str(error))[:400],frames=[dict(file=Path(x.filename).name,function=x.name,line=x.lineno)for x in frames[-8:]])),flush=True);raise
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--inside-focused']:inside(focused_only=True)
  elif sys.argv[1:]==['--focused']:host(focused_only=True)
  elif sys.argv[1:]==['--inside-metadata']:inside(metadata_only=True)
  elif sys.argv[1:]==['--metadata']:host(metadata_only=True)
  elif sys.argv[1:]==['--inside-periods']:inside(True)
  elif sys.argv[1:]==['--periods']:host(period_only=True)
  elif sys.argv[1:]==['--inside']:inside()
  elif sys.argv[1:]==['--cleanup']:host(True)
  else:assert not sys.argv[1:];host()
 except BaseException as error:
  import traceback
  print('PERF119_SOURCE_RUNNER_FAILURE='+json.dumps(dict(type=type(error).__name__,frames=[dict(file=Path(f.filename).name,function=f.name,line=f.lineno)for f in traceback.extract_tb(error.__traceback__)[-6:]])),flush=True)
  raise
