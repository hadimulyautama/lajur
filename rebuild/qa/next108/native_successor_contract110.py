"""NEW successor source/registry proof only; existing workflows/tests unchanged.
Genuine GitHub-hosted Docker/socket-only PG18.7, real System identities and
independent source catalogue. No local forged Actions environment, clock,
private GRANT, network database, host Reports edit or release claim.
"""
import json,os,sys,time,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'

def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import tempfile,hashlib,re
 from uuid import uuid4
 from psycopg.types.json import Jsonb
 import native_startup75 as setup,next110_ap_bundle as bundle
 from app import startup75 as driver,migration_ownership_core as core,pajak_pasangan_startup as prior
 checks=[]
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 def metadata(c):
  q=Path('/qa108/src/backend/migrations/pending_asset_catalogue_reader.sql').read_text().split('AS $$',1)[1].split('$$;',1)[0].replace('p_objects','NULL::text[]')
  return c.execute(q).fetchone()[0]
 def apply(c,plan):
  c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
  c.execute(plan.source_sql);c.execute('RESET ROLE')
 with tempfile.TemporaryDirectory(prefix='successor76-source-')as tmp:
  private=Path(tmp);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
  try:
   setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
   # Verify the exact immutable source120 contract, not an older descriptor.
   # bundle.plan checks source/reference hashes; activation claims remain false.
   plan=bundle.plan();assert not plan.promotable and not plan.native_verified
   with setup.admin()as c:
    before=metadata(c);rows=c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()
    facts=driver.facts(core,c,time.monotonic()+90)
    assert prior.ready(c)
    c.execute('BEGIN');apply(c,plan);expected=metadata(c)
    c.execute('ROLLBACK')
    check('whole successor source compiles atomically and rollback restores exact schema75 metadata',metadata(c)==before and c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==rows)
    c.execute('BEGIN');apply(c,plan);actual=metadata(c)
    check('independent source reapplication matches rolled-back reference without deleting objects',actual==expected and not set(before)-set(actual))
    check('all existing function and relation ACL remain unchanged',all(actual[k]['acl']==v['acl']for k,v in before.items()))
    c.execute('COMMIT')
    # Snapshot helper opens its own RR/RO transaction. DDL atomic rollback was
    # already checked above; never change isolation mid-DDL to take a snapshot.
    driver.same_facts(facts,driver.facts(core,c,time.monotonic()+90))
    check('canonical records sequences and System authority survive combined source installation',True)
    check('closed registry accepts exact76 and preserves public74 and75 results',c.execute('SELECT lajur.registri_inti_keuangan74(),lajur.registri_ppn_pasangan75(),lajur.kontrak_penyesuaian_aset()').fetchone()==('71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206','8c13fc2bf552e9daf54c79d2bd7653fe604ea1a73db35cfcd1c03f3043686442','asset-adjustment/prospective-components/v1'))
    c.execute('BEGIN')
    c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.module,))
    check('wrong successor marker fails closed in registry and asset contract',c.execute('SELECT lajur.registri_inti_keuangan74(),lajur.registri_ppn_pasangan75(),lajur.kontrak_penyesuaian_aset()').fetchone()==(None,None,None))
    c.execute('ROLLBACK')
    check('rollback of wrong marker preserves exact committed successor metadata',metadata(c)==expected)
    observed=[]
    for query,params,old_expected in prior.catalogue_checks():
     row=c.execute(query,params).fetchone()
     assert row and len(row)==1
     value=row[0]
     assert value==old_expected or(type(value)is str and re.fullmatch('[0-9a-f]{64}',value))
     observed.append(dict(query_sha256=hashlib.sha256(query.encode()).hexdigest(),params=params,baseline_expected=old_expected,successor_expected=value))
    check('all static predecessor queries have explicit successor expectations with no NULL or failed boolean',len(observed)==71)
    controlled=bundle.after.reference()['controlled_names']
    controlled=sorted(set(controlled+['function:lajur.registri_inti_keuangan74()','function:lajur.registri_ppn_pasangan75()']))
    final_objects={k:expected[k]for k in controlled}
    catalogue=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(final_objects),)).fetchone()[0]
    assert catalogue==bundle.after.reference()['catalogue_sha256']
    assert json.loads(json.dumps(observed))==bundle.after.reference()['old75_query_expectations']
    print('NEXT110_SUCCESSOR_CONTRACT_RESULT='+json.dumps(dict(status='VERIFIED_SOURCE76_REGISTRY_DELTA_NOT_FINAL_RUNTIME_RELEASE',checks=checks,module=plan.module,registry_sha256=plan.registry_sha256,rendered_sha256=plan.rendered_sha256,descriptor=plan.descriptor,controlled_names=controlled,catalogue_sha256=catalogue,old75_query_expectations=observed,public_registry_definitions={k:expected[k]for k in controlled if'registri_'in k},beta_changed=False,full_ci=False,release_ready=False,limits=['Not final pinned production startup, RustHTTP, recovery image or complete Reports oracle','No replacement for immutable install operator and activation approval']),sort_keys=True,default=str),flush=True)
  except BaseException as e:
   print('NEXT110_SUCCESSOR_CONTRACT_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1600],passed=checks)),flush=True);raise

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_SUCCESSOR_CONTRACT_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']==BASE and event['head']['repo']['private']and event['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert event['head']['sha']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-successor-contract110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+run_id,'--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer',
   '--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  started=True
  for _ in range(100):
   r=subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True)
   if r.returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['Config']['Labels']['lajur.qa.run']==run_id and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
  assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in ['rebuild','backend','docs']:run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+run_id,
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_successor_contract110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_SUCCESSOR_CONTRACT_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_SUCCESSOR_CONTRACT110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-successor-contract110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_SUCCESSOR_CONTRACT110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
