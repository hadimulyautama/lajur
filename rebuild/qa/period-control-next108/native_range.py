"""One scoped native PG18.7 range delta; no hosted access or worker dispatch."""
import hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
BEFORE='2840dda06de4a94f3d3d2584bfd821dccb609405ce38f02513dd77010407bdc6'
AFTER='6901426a0bfcd6a95c358a1b88c57f25f942dedcb5941c7b7cef9841a96621ec'
ROOT=Path(__file__).resolve().parents[3]
def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('PERIOD_RANGE_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped command failed: '+args[0])
 return r.stdout

def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'
 assert os.getenv('GITHUB_RUN_ID','').isdigit() and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import startup75 as driver,migration_ownership_core as core
 import uuid
 checks=[]
 def check(name,ok,**facts):
  if not ok:raise AssertionError(name)
  checks.append(dict(name=name,status='PASS',**facts))
 # Reuse only the qualified fixture factory; never call its old test main().
 auth=setup.seed();del auth
 tmp=tempfile.TemporaryDirectory(prefix='period-range-native-');private=Path(tmp.name);private.chmod(0o700)
 core.GLOBAL_OWNER=private/'owner.json'
 try:
  driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid.uuid4()),os.environ['CANDIDATE_SHA'])
  source=Path('/qa108/src');q=(source/'backend/src/persistence/dao/closing_preview.sql').read_text()
  old=(source/'rebuild/qa/period-control-next108/baseline108.sql').read_text()
  assert hashlib.sha256(q.encode()).hexdigest()==AFTER and hashlib.sha256(old.encode()).hexdigest()==BEFORE
  cases=json.loads((source/'rebuild/qa/period-control-next108/cases.json').read_text())['cases']
  segment=q[q.index('indexed AS('):q.index(' receipts AS(')].strip().rstrip(',')
  query="""WITH payload AS(SELECT %s::jsonb x),plans AS(
   SELECT x->>'module' module,'11111111-1111-4111-8111-111111111111'::uuid perusahaan_id,
    '22222222-2222-4222-8222-222222222222'::uuid document_id,
    '33333333-3333-4333-8333-333333333333'::uuid version_id,1 version,'QA plan' label,
    (x->>'plan_start')::date mulai,(x->>'occurrence_count')::int months,
    (x->>'interval_months')::int interval_months,NULL::date ends,120::numeric total,0::numeric residual FROM payload
   ),bounds AS(SELECT(x->>'from')::date s,least((x->>'to')::date,(x->>'server_business_day')::date)cutoff FROM payload),"""+segment+' SELECT book_date::text,ordinal FROM due ORDER BY book_date,ordinal'
  with setup.admin()as c:
   c.execute('BEGIN READ ONLY')
   for case in cases:
    payload={**case,'module':'biaya58'if case['interval_months']>1 else'prepaid41'}
    rows=c.execute(query,(Jsonb(payload),)).fetchall()
    check(case['id'],[x[0]for x in rows]==case['expected_dates']and[x[1]for x in rows]==case['expected_ordinals'])
   c.execute('ROLLBACK')
  # Full canonical monthly query, true scoped users, unchanged real schema75.
  # Seed has no automation plans: this proves integration/parity, not due posting.
  for role in ['lajur_pilot_a','lajur_pilot_b']:
   with setup.admin()as c:
    c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
    actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
    day=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
    import calendar
    first=day.replace(day=1);last=day.replace(day=calendar.monthrange(day.year,day.month)[1])
    payload=dict(company_id=str(company),**{'from':str(first),'to':str(last)},page=1,account_page=1,per_page=20)
    def read(text):
     statement='WITH input AS(SELECT %s::jsonb payload),'+text[text.index('WITH p AS (')+5:].replace('$1','(SELECT payload FROM input)')
     return c.execute(statement,(Jsonb(payload),)).fetchone()[0]
    before,after=read(old),read(q)
    check(role+' full monthly parity',before==after and after['company_id']==str(company)and after['invalid_journal_count']==0)
    c.execute('ROLLBACK')
  with setup.admin()as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   funcs=c.execute("""SELECT p.oid::regprocedure::text,p.prosrc,pg_get_functiondef(p.oid)
    FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='lajur'AND p.prokind='f'ORDER BY1""".replace('ORDER BY1','ORDER BY 1')).fetchall()
   triggers=c.execute("""SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid,true)
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='lajur'AND NOT t.tgisinternal ORDER BY1,2""".replace('ORDER BY1,2','ORDER BY 1,2')).fetchall()
   facts=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   check('two seeded canonical journals preserved and balanced',facts==(2,0))
   graph=[]
   for identity,body,definition in funcs:
    if '714602983771'in body or '7146097'in body or any(x in body.lower()for x in ['insert into lajur.jurnal','insert into lajur.baris_jurnal','update lajur.periode']):
     graph.append(dict(identity=identity,definition_sha256=hashlib.sha256(definition.encode()).hexdigest(),global_lock='714602983771'in body,period_lock='7146097'in body))
   c.execute('ROLLBACK')
  report=dict(status='VERIFIED_NATIVE_RANGE_DELTA',checks=checks,baseline_sql_sha256=BEFORE,candidate_sql_sha256=AFTER,
   function_count=len(funcs),trigger_count=len(triggers),final_lock_candidates=graph,
   lock_safety='CATALOGUE_CAPTURED_NOT_COMPLETE_GRAPH_PROOF',
   limits=['Eight cases execute the actual candidate occurrence CTE on literal synthetic plans.',
    'Full A/B monthly snapshots use genuine schema75 and scoped staff, with no automation plans.',
    'No claim of positive-due worker, full-range source receipt history, close/reopen writer or API proof.'],
   full_ci=False,beta_changed=False,fixture_setup_reused=True)
  raw=json.dumps(report,sort_keys=True);assert len(raw.encode())<=262144
  print('PERIOD_RANGE_RESULT='+raw,flush=True)
 except BaseException as exc:
  print('PERIOD_RANGE_FAILURE='+json.dumps({'type':type(exc).__name__,'assertion':str(exc)[:120]if isinstance(exc,AssertionError)else None}),flush=True)
  raise
 finally:tmp.cleanup()

def host(inside_script="native_range.py"):
 assert inside_script in("native_range.py","control_native.py","cash_native.py")
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']==BASE and event['head']['repo']['private']and event['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert event['head']['sha']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-period-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/period-control-next108/'+inside_script,'--inside'],timeout=240)
  lines=[x for x in out.splitlines()if x.startswith('PERIOD_RANGE_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_PERIOD_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-period-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_PERIOD_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--cleanup']:cleanup()
 elif sys.argv[1:]==['--inside']:inside()
 else:
  assert not sys.argv[1:];host()
