"""Independent revised76 source reference; no runtime activation or Beta access.
Only source/ACL/metadata transition is new. Native monthly7/Reports9+7/recovery4
stay historical in their exact scopes; they are not rerun or relabeled here.
"""
import json,os,sys,time,subprocess,tempfile,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/month-seal110-native'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 from uuid import uuid4
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup,month_preview_successor110 as source,month_preview_bridge110 as bridge
 from app import startup75 as prior,migration_ownership_core as core,pajak_pasangan_startup as before,next110_startup as old76
 from migrasi_indeks_buku_besar import BASE_CATALOG
 checks=[]
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 def metadata(c):
  q=Path('/qa108/src/backend/migrations/pending_asset_catalogue_reader.sql').read_text().split('AS $$',1)[1].split('$$;',1)[0].replace('p_objects','NULL::text[]')
  return c.execute(q).fetchone()[0]
 def apply(c,p):c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)');c.execute(p.source_sql);c.execute('RESET ROLE')
 with tempfile.TemporaryDirectory(prefix='month-seal110-')as temp:
  root=Path(temp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();prior.execute75(core,Path('/app/approved75'),root/'old',str(uuid4()),os.environ['CANDIDATE_SHA'])
   plan=source.compose()
   with setup.admin()as c:
    original=metadata(c);rows=c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall();facts=prior.facts(core,c,time.monotonic()+90)
    assert before.ready(c)
    c.execute('BEGIN');apply(c,plan);reference=metadata(c);c.execute('ROLLBACK')
    check('revised76 source compiles from exact75 and rolls back to original catalogue and rows',metadata(c)==original and c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==rows)
    c.execute('BEGIN');apply(c,plan);actual=metadata(c);assert actual==reference and not set(original)-set(actual)
    check('independent reference reapplication preserves all old function/relation ACL',all(actual[k]['acl']==v['acl']for k,v in original.items()))
    c.execute('COMMIT');prior.same_facts(facts,prior.facts(core,c,time.monotonic()+90))
    check('atomic fresh75 to revised76 retains financial facts and exact shared114 source contract',c.execute('SELECT lajur.registri_inti_keuangan74(),lajur.registri_ppn_pasangan75(),lajur.kontrak_penyesuaian_aset()').fetchone()==('71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206','8c13fc2bf552e9daf54c79d2bd7653fe604ea1a73db35cfcd1c03f3043686442','asset-adjustment/prospective-components/v1')and not old76.ready(c))
    observed=[]
    for query,params,baseline in before.catalogue_checks():
     row=c.execute(query,params).fetchone();assert row and len(row)==1
     value=row[0];assert value==baseline or(type(value)is str and re.fullmatch('[0-9a-f]{64}',value)),(hashlib.sha256(query.encode()).hexdigest(),value)
     observed.append(dict(query_sha256=hashlib.sha256(query.encode()).hexdigest(),params=params,baseline_expected=baseline,successor_expected=value))
    names=sorted(old76.reference()['controlled_names']+['function:'+n for n in bridge.PRIVATE]);assert len(names)==119 and len(set(names))==119
    objects={n:reference[n]for n in names};catalogue=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(objects),)).fetchone()[0]
    ref=dict(version=1,status='VERIFIED_SOURCE_REFERENCE_NOT_RELEASE_ACTIVATION',module=plan.module,registry_sha256=plan.registry_sha256,rendered_sha256=plan.rendered_sha256,descriptor=plan.descriptor,controlled_names=names,catalogue_sha256=catalogue,old75_query_expectations=observed,proof=dict(candidate=os.environ['CANDIDATE_SHA'],run=int(os.environ['GITHUB_RUN_ID']),scope='INDEPENDENT_SOURCE_REFERENCE_ROLLED_BACK_AND_REAPPLIED'))
    check('all71 predecessor queries resolved explicitly and revised119-object catalogue closes both private monthly helpers',len(observed)==71 and len(objects)==119)
    # Exact new facade can be read with existing staff binding, no new grant.
    for who in('lajur_pilot_a','lajur_pilot_b'):
     with setup.admin()as human:
      human.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(who)));human.commit();human.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
      company,day=human.execute("SELECT perusahaan_id,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date FROM lajur.konteks()").fetchone()
      from calendar import monthrange
      start=day.replace(day=1);end=day.replace(day=monthrange(day.year,day.month)[1]);payload=dict(company_id=str(company),**{'from':str(start),'to':str(end)},page=1,account_page=1,per_page=20)
      result=human.execute("SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload),)).fetchone()[0]
      assert result['company_id']==str(company)and result['cutoff']==str(day)and result['per_page']==20
      human.execute('ROLLBACK')
    check('existing staffA/B public facade reads independently scoped current-WIB canonical monthly snapshots',True)
    c.execute('BEGIN');c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.module,));assert c.execute('SELECT lajur.registri_inti_keuangan74(),lajur.kontrak_penyesuaian_aset()').fetchone()==(None,None);c.execute('ROLLBACK')
    check('wrong revised76 marker still fails closed and rollback restores exact source metadata',metadata(c)==reference)
    core_after=c.execute(BASE_CATALOG).fetchone()[0]
    check('all owned metadata and facade connections released',c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
    print('NEXT110_MONTH_SEAL_RESULT='+json.dumps(dict(status='VERIFIED_REVISED76_SOURCE_REFERENCE_NOT_IMMUTABLE_INSTALLER_OR_RUNTIME',checks=checks,reference=ref,core_after_sha256=core_after,beta_changed=False,full_ci=False,limits=['Immutable installer/pinned startup/Rust/API wiring not applied by this source-reference job','No production76 upgrade: revised source is fresh75 composition only','Reuse old financial/domain evidence only within unchanged scopes']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_MONTH_SEAL_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1900],passed=checks)),flush=True);raise
def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT110_MONTH_SEAL_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped revised76 fixture command failed: '+args[0]+' '+r.stderr[-500:])
 return r.stdout
def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')==BRANCH and not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-month-seal110-'+rid+'-'+attempt;started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERIOD_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770']);started=True
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned revised76 fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_month_seal110.py','--inside'],600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_MONTH_SEAL_RESULT=')];assert len(lines)==1;print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH_SEAL110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-month-seal110-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 assert json.loads(found.stdout)[0]['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH_SEAL110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:assert not sys.argv[1:];host()
