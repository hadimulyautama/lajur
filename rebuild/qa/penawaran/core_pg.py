"""Bounded quote43 SQL checks on an empty, loopback-only GitHub PG18.7 fixture.

Not a full suite, installer release approval, or hosted-data test.
"""
import asyncio,hashlib,importlib,io,json,os,pathlib,re,secrets,shutil,subprocess,sys,tarfile,tempfile,time
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from decimal import Decimal
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from app import pasang_pilot,penawaran

def need(ok,message):
 if not ok:raise AssertionError(message)

def table_fingerprints(connection,ignored=()):
 """Aggregate canonical synthetic rows, without exporting their contents."""
 names=[x[0]for x in connection.execute("SELECT relname FROM pg_class r JOIN pg_namespace n ON n.oid=r.relnamespace WHERE n.nspname='lajur'AND r.relkind='r'ORDER BY relname")]
 return {name:connection.execute(sql.SQL("SELECT count(*),md5(coalesce(string_agg(to_jsonb(x)::text,'|'ORDER BY to_jsonb(x)::text),''))FROM lajur.{} x").format(sql.Identifier(name))).fetchone()for name in names if name not in ignored}

def fingerprint_digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()

def main():
 need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_QUOTE_QA_FIXTURE')=='PN43_CORE_ONLY','GitHub quote fixture only')
 need(not any(k.startswith('RAILWAY_')for k in os.environ),'No Railway context permitted')
 container=os.environ['PG_CONTAINER'];need(re.fullmatch('[0-9a-f]{64}',container)is not None,'Expected exact fixture service container ID')
 def docker(*args,timeout=60,input_data=None):
  kwargs=dict(capture_output=True,text=True,timeout=timeout)
  if input_data is None:kwargs['stdin']=subprocess.DEVNULL
  else:kwargs['input']=input_data
  result=subprocess.run(['docker',*args],**kwargs)
  need(result.returncode==0,'Disposable fixture Docker command failed: '+args[0])
  return result.stdout.strip()
 need(docker('inspect','--format','{{.Config.Image}}',container)=='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86','Wrong fixture container image')
 ca=pathlib.Path(os.environ['LAJUR_QUOTE_QA_CA']).resolve();temp=pathlib.Path(os.environ['RUNNER_TEMP']).resolve();need(ca.is_relative_to(temp),'CA must be disposable runner material')
 base=dict(host='fixture-quote43.railway.internal',hostaddr='127.0.0.1',port=5432,dbname='postgres',sslmode='verify-full',sslrootcert=str(ca),connect_timeout=5,options='-c statement_timeout=45000 -c lock_timeout=10000 -c idle_in_transaction_session_timeout=60000')
 out=pathlib.Path(os.environ['LAJUR_QUOTE_QA_OUT']);out.mkdir(parents=True,exist_ok=True)
 password=os.environ['LAJUR_QUOTE_QA_ADMIN_PASSWORD'];passwords=[secrets.token_urlsafe(24)for _ in range(5)]
 def admin(database='postgres'):return psycopg.connect(**{**base,'dbname':database},user='postgres',password=password,autocommit=True)
 def actor(who='a',database='postgres'):return psycopg.connect(**{**base,'dbname':database},user='lajur_pilot_'+who,password=passwords[1 if who=='a'else 2])
 checks=[]
 with ExitStack()as resources:
  c=resources.enter_context(admin())
  need(c.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007'),'Exact native PG18.7 fixture required')
  first,second,third=[(ROOT/'migrations'/n).read_bytes()for n in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
  pasang_pilot.install(c,passwords,first,second,third)
  c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
  paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=42)
  need(len(paths)==39,'Exact source registry4through42 required')
  with c.transaction():
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
   for p in paths:
    c.execute(p.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(p.stem,hashlib.sha256(p.read_bytes()).hexdigest()))
  companies=dict(c.execute('SELECT role_name,perusahaan_id FROM lajur.prinsipal').fetchall())
  # At schema42 conversion30's standalone catalogue pin is superseded by the
  # installed sales31 -> correction33 -> formula34 -> numbering37 -> company42
  # runtime chain. Keep its raw result visible; do not require its obsolete
  # whole-catalogue digest alongside the current successor's reviewed digest.
  required_gate_names={'manufaktur_gate','konversi_gate','formula_opsional_gate','berulang_perusahaan_gate'}
  gate_names=[*sorted(required_gate_names),'konversi_samping_gate']
  def current_gates_ready(result):
   return (all(result[name]['ready']for name in required_gate_names)
    and all(row.get('role_constraints',True)for row in result.values())
    and result['konversi_samping_gate']['superseded_by_installed_sales31'])
  def gates():
   result={}
   with psycopg.connect(**base,user='lajur_pilot_identity',password=passwords[0])as identity:
    for name in gate_names:
     mod=importlib.import_module('app.'+name)
     result[name]=dict(ready=mod.ready(identity),required_for_baseline42=name in required_gate_names)
     if hasattr(mod,'ROLES'):result[name]['role_constraints']=identity.execute(mod.ROLES).fetchone()==(True,)
     if name=='konversi_samping_gate':
      successor=importlib.import_module('app.penjualan_barang_gate')
      result[name]['superseded_by_installed_sales31']=successor.installed(identity)
      result[name]['purpose']='Informational legacy30 digest; konversi_gate selects installed successor31 runtime chain'
     for field in('CATALOG','METADATA','CATALOG_SQL'):
      query=getattr(mod,field,None)
      if isinstance(query,str):
       result[name]['catalogue']=identity.execute(query).fetchone()[0];break
     if name=='berulang_perusahaan_gate':
      result[name]['checks']=[]
      for query,params,expected in mod.checks():
       observed=identity.execute(query,params).fetchone()
       result[name]['checks'].append(dict(query_sha256=hashlib.sha256(query.encode()).hexdigest(),expected=expected,actual=observed[0]if observed and len(observed)==1 else observed,matches=observed==(expected,)))
   return result
  before_gates=gates();(out/'BASELINE42-GATES.json').write_text(json.dumps(before_gates,indent=2,default=str))
  from app import otomasi_perusahaan_startup41 as startup_contract
  startup_before=c.execute(startup_contract.CATALOG).fetchone()[0]
  need(startup_before==startup_contract.EXPECTED,'Frozen System41 startup contract must match baseline42')
  need(current_gates_ready(before_gates),'Baseline42 current runtime gate or role mismatch before quote43; fix fixture, do not weaken gates')
  quote_sql=ROOT/'migrations/0043_penawaran.sql'
  quote_gate=importlib.import_module('app.penawaran_gate')
  before_rows=table_fingerprints(c)
  with c.transaction(force_rollback=True):
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(quote_sql.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(quote_sql.stem,hashlib.sha256(quote_sql.read_bytes()).hexdigest()))
  rollback_rows=table_fingerprints(c);rollback_gates=gates()
  need(rollback_rows==before_rows and rollback_gates==before_gates,'Rollback43 changed baseline42 rows or runtime metadata')
  need(c.execute("SELECT to_regclass('lajur.penawaran43')IS NULL AND to_regprocedure('lajur.simpan_penawaran43(uuid,integer,uuid,text,text,jsonb,text)')IS NULL").fetchone()==(True,),'Rollback43 left a quote footprint')
  (out/'ROLLBACK43-REPORT.json').write_text(json.dumps(dict(status='PASS_SYNTHETIC_SCHEMA43_TRANSACTION_ROLLBACK',tables=len(before_rows),canonical_rows_sha256=fingerprint_digest(before_rows),current42_gates_identical=True)))
  checks.append('migration43-rollback-keeps42-rows-and-metadata')
  if quote_gate.pinned():
   sys.path.insert(0,str(ROOT/'tools'))
   installer=importlib.import_module('migrasi_penawaran')
   def official_installer43():
    output=docker('exec','-i','--user','postgres',container,'psql','-X','-qAtw','-v','ON_ERROR_STOP=1','-U','postgres','-h','/var/run/postgresql','-d','postgres',input_data=installer.migration())
    need('LAJUR_MIGRATION_0043_PENAWARAN_OK'in output,'Official quote43 installer did not confirm completion')
   def cold_start_probe(schema,shared):
    nonlocal c
    need(schema in(42,43),'Unexpected cold-start schema')
    data_dir='/var/lib/postgresql/18/docker';config_path=data_dir+'/postgresql.conf'
    need(json.loads(docker('inspect','--format','{{json .Config.Cmd}}',container))==['postgres'],'Cold start requires the unchanged official fixture command')
    mounts=json.loads(docker('inspect','--format','{{json .Mounts}}',container))
    need(any(row.get('Destination')=='/var/lib/postgresql'and row.get('Type')=='volume'and row.get('RW')is True for row in mounts),'Owned fixture PostgreSQL volume missing')
    docker('exec','--user','postgres',container,'test','!','-L',config_path)
    ownership=docker('exec','--user','postgres',container,'stat','-c','%u %g %a',config_path).split()
    need(len(ownership)==3 and ownership[:2]==['999','999']and re.fullmatch('[0-7]{3}',ownership[2]),'Fixture configuration ownership differs')
    mode=int(ownership[2],8);need(mode&0o077==0,'Fixture configuration must be private')
    private=pathlib.Path(tempfile.mkdtemp(prefix='quote43-cold-config-',dir=temp));original_file=private/'postgresql.conf'
    docker('cp',container+':'+config_path,str(original_file));os.chmod(original_file,0o600);original=original_file.read_bytes();original_sha=hashlib.sha256(original).hexdigest()
    original_listen=c.execute('SHOW listen_addresses').fetchone()[0];need(original_listen=='*','Unexpected original TLS fixture listen scope')
    before=shared.read_snapshot(c,time.monotonic()+30);before_security=shared.system_security41(c);before_bindings=shared.system_bindings41(c)
    receipt=dict(status='STARTED',schema=schema,config_sha256=original_sha,mounts_sha256=fingerprint_digest(mounts),scope='Actual verify_pilot.verify on cold native read-only Unix socket; not pg-start/main Railway scope entrypoint')
    def write_config(value):
     archive=io.BytesIO()
     with tarfile.open(fileobj=archive,mode='w')as tar:
      entry=tarfile.TarInfo('postgresql.conf');entry.size=len(value);entry.uid=999;entry.gid=999;entry.uname='postgres';entry.gname='postgres';entry.mode=mode;tar.addfile(entry,io.BytesIO(value))
     result=subprocess.run(['docker','cp','-a','-',container+':'+data_dir+'/'],input=archive.getvalue(),capture_output=True,timeout=20)
     need(result.returncode==0,'Owned fixture configuration copy failed')
    def restart_fixture():
     running=docker('inspect','--format','{{.State.Running}}',container)
     if running=='true':docker('stop','--time','30',container,timeout=40)
     else:need(running=='false','Fixture container running state unknown')
     docker('start',container,timeout=30)
     for attempt in range(40):
      result=subprocess.run(['docker','exec','--user','postgres',container,'/usr/lib/postgresql/18/bin/pg_isready','-q','-h','/var/run/postgresql','-U','postgres','-d','postgres'],stdin=subprocess.DEVNULL,capture_output=True,timeout=3)
      if result.returncode==0:return
      need(docker('inspect','--format','{{.State.Running}}',container)=='true','Fixture exited while restarting')
      time.sleep(.25)
     raise AssertionError('Fixture socket did not become ready after owned restart')
    native_script="""import hashlib,json,pathlib,sys,psycopg
sys.path.insert(0,'/app')
from app.verify_pilot import verify
from app import penawaran_startup43 as quote,otomasi_perusahaan_startup41 as prior
schema=int(sys.argv[1]);sources=[(pathlib.Path('/app/migrations')/name).read_bytes()for name in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')]
def require(ok,message):
 if not ok:raise AssertionError(message)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as conn:
 def positive():
  with conn.transaction():
   conn.execute('SET TRANSACTION READ ONLY');conn.execute(\"SET LOCAL statement_timeout='15s'\");conn.execute(\"SET LOCAL lock_timeout='2s'\")
   require(conn.execute('SHOW transaction_read_only').fetchone()==('on',),'Verifier transaction is not read-only')
   require(verify(conn,sources)is True,'Actual startup verifier rejected installation')
   expected=quote.expected_system_catalogue(conn);actual=conn.execute(prior.CATALOG).fetchone()[0]
   require(actual==expected,'Frozen startup catalogue differs')
   require(expected==(prior.EXPECTED if schema==42 else quote.SYSTEM_AFTER),'Wrong startup successor selected')
   own=conn.execute(quote.CATALOG).fetchone()[0]if schema==43 else None
   require(schema==42 or own==quote.EXPECTED,'Quote43 frozen catalogue differs')
   return dict(system_catalogue=actual,expected_system_catalogue=expected,quote_catalogue=own,read_only=True,listen_addresses=conn.execute('SHOW listen_addresses').fetchone()[0])
 result=positive()
 with conn.transaction(force_rollback=True):
  if schema==42:conn.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(quote.VERSION,quote.MIGRATION_SHA))
  else:conn.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(quote.VERSION,))
  try:verify(conn,sources)
  except ValueError:partial_denied=True
  else:partial_denied=False
  require(partial_denied,'Partial43 footprint/registry was accepted')
 require(positive()==result,'Startup verifier changed after partial-footprint rollback')
 private_denied=None
 if schema==42:
  with conn.transaction(force_rollback=True):
   require(conn.execute(\"SELECT to_regprocedure('lajur._isian_penawaran43(jsonb)')IS NULL\").fetchone()==(True,),'Unexpected prior quote private function')
   conn.execute(\"CREATE FUNCTION lajur._isian_penawaran43(jsonb) RETURNS jsonb LANGUAGE sql AS 'SELECT $1'\")
   try:verify(conn,sources)
   except ValueError:private_denied=True
   else:private_denied=False
   require(private_denied,'Private-only quote43 orphan bypassed the ninth footprint guard')
  require(positive()==result,'Startup verifier changed after private-only orphan rollback')
 if schema==43:
  with conn.transaction(force_rollback=True):
   conn.execute('GRANT EXECUTE ON FUNCTION lajur._snapshot_penawaran43(uuid,jsonb,jsonb)TO PUBLIC')
   try:verify(conn,sources)
   except ValueError:tamper_denied=True
   else:tamper_denied=False
   require(tamper_denied,'Startup verifier accepted tampered quote ACL')
  require(positive()==result,'Startup verifier failed after ACL rollback')
 result.update(status='PASS_ACTUAL_NATIVE_STARTUP_FUNCTION',schema=schema,partial43_denied=True,private_only43_denied=private_denied,acl_tamper_denied=(schema==43),sources_sha256={name:hashlib.sha256((pathlib.Path('/app/app')/name).read_bytes()).hexdigest()for name in('verify_pilot.py','penawaran_startup43.py','otomasi_perusahaan_startup41.py')})
 print(json.dumps(result))
"""
    c.close();restore_ok=False;verification_ok=False
    try:
     write_config(original+b"\n# Isolated quote43 cold-start probe\nlisten_addresses = ''\n");restart_fixture()
     receipt['native']=json.loads(docker('exec','--user','postgres',container,'/usr/local/bin/python','-I','-B','-c',native_script,str(schema),timeout=60))
     need(receipt['native']['status']=='PASS_ACTUAL_NATIVE_STARTUP_FUNCTION'and receipt['native']['schema']==schema and receipt['native']['listen_addresses']=='','Cold startup verification did not use the exact native socket-only verifier')
     need(all(receipt['native']['sources_sha256'][name]==hashlib.sha256((ROOT/'app'/name).read_bytes()).hexdigest()for name in receipt['native']['sources_sha256']),'Copied native startup source differs')
     verification_ok=True
    finally:
     try:
      write_config(original);restart_fixture()
      need(docker('exec','--user','postgres',container,'sha256sum',config_path).split()[0]==original_sha,'Original PostgreSQL config bytes not restored')
      need(docker('exec','--user','postgres',container,'stat','-c','%u %g %a',config_path).split()==ownership,'Original PostgreSQL config ownership/mode not restored')
      need(json.loads(docker('inspect','--format','{{json .Mounts}}',container))==mounts,'Fixture volume identity changed during restart')
      c=resources.enter_context(admin());need(c.pgconn.ssl_in_use and c.execute('SHOW listen_addresses').fetchone()==(original_listen,),'Original verified TLS transport not recovered')
      need(shared.read_snapshot(c,time.monotonic()+30)==before and shared.system_security41(c)==before_security and shared.system_bindings41(c)==before_bindings,'Cold start changed rows, sequences, metadata or System bindings/security')
      restore_ok=True;receipt.update(config_restored_exact=True,same_container_and_volume=True,verified_tls_recovered=True,all_rows_sequences_metadata_unchanged=True)
     finally:
      receipt.update(status='PASS'if restore_ok and verification_ok else'FAIL_OR_UNCERTAIN',restoration_proven=restore_ok)
      (out/('COLDSTART'+str(schema)+'-REPORT.json')).write_text(json.dumps(receipt,indent=2))
      if restore_ok:shutil.rmtree(private)  # Otherwise retain private original only until the disposable job is destroyed.
    checks.append('cold-socket-startup'+str(schema)+'-actual-verifier-partial-guards-and-tls-recovery')
   def maintenance_installer43():
    bundle=importlib.import_module('penawaran_bundle');operator=importlib.import_module('penawaran_maintenance');shared=importlib.import_module('maintenance_core')
    need(hashlib.sha256((ROOT/'tools/maintenance_core.py').read_bytes()).hexdigest()==operator.CORE_SHA,'Shared maintenance core source changed')
    helper_token=secrets.token_hex(16)
    stage=pathlib.Path(tempfile.mkdtemp(prefix='quote43-sealed-',dir=temp));native=pathlib.Path(tempfile.mkdtemp(prefix='quote43-python-',dir=temp));helper=None
    code='/var/lib/postgresql/lajur-release-quote43/code'
    try:
     # Build only the already pinned production Python dependency stage. The
     # helper is created STOPPED solely to copy /usr/local, never as a server.
     image='lajur-quote43-python:'+helper_token;helper_name='quote43_python_'+helper_token
     docker('build','--platform','linux/amd64','--target','python_deps','-f',str(ROOT/'Dockerfile.pg-runtime'),'-t',image,str(ROOT.parent),timeout=180)
     helper=docker('create','--name',helper_name,image,'true');need(re.fullmatch('[0-9a-f]{64}',helper)is not None,'Invalid stopped Python helper ID')
     docker('cp',helper+':/usr/local/.',str(native));docker('cp',str(native)+'/.',container+':/usr/local/')
     docker('rm',helper);helper=None
     docker('exec','--user','root',container,'install','-d','-m','755','/app/app','/app/migrations')
     docker('cp',str(ROOT/'app')+'/.',container+':/app/app/')
     for name in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql'):docker('cp',str(ROOT/'migrations'/name),container+':/app/migrations/'+name)
     cold_start_probe(42,shared)
     docker('exec','--user','root',container,'test','!','-e',code)
     docker('exec','--user','root',container,'test','!','-e','/var/lib/postgresql/lajur-maintenance/owner.json')
     docker('exec','--user','root',container,'install','-d','-m','700','-o','999','-g','999','/var/lib/postgresql/lajur-release-quote43',code,'/var/lib/postgresql/lajur-maintenance')
     for interrupted in(True,False):
      # The normal operation/config is not created until the intentional
      # SIGTERM operation has a known failed-and-clean outcome below.
      config,rendered=bundle.prepare('fixture',shared.system_bindings41(c));operation=config['operation']
      need(re.fullmatch('[0-9a-f]{32}',operation)is not None,'Invalid fixture maintenance operation')
      if interrupted:config['fixture_signal_before_migration']=True
      prefix='SIGNAL43-'if interrupted else'MAINTENANCE43-';run_path='/var/lib/postgresql/lajur-release-quote43/runs/'+operation
      sealed=json.dumps(config,sort_keys=True,indent=2).encode();config_sha=hashlib.sha256(sealed).hexdigest()
      files={'config.json':sealed,'migration0043.sql':rendered,'maintenance_core.py':(ROOT/'tools/maintenance_core.py').read_bytes(),'penawaran_maintenance.py':(ROOT/'tools/penawaran_maintenance.py').read_bytes()}
      for name,data in files.items():(stage/name).write_bytes(data);os.chmod(stage/name,0o600);docker('cp',str(stage/name),container+':'+code+'/'+name)
      paths=[code+'/'+name for name in files]
      docker('exec','--user','root',container,'chown','999:999',*paths);docker('exec','--user','root',container,'chmod','600',*paths)
      execution_error=None
      try:docker('exec','--user','postgres',container,'env','GITHUB_ACTIONS=true','LAJUR_QUOTE_QA_FIXTURE=PN43_CORE_ONLY','/usr/local/bin/python','-I','-B','-c',bundle.bootstrap(config_sha),timeout=120)
      except Exception as error:execution_error=error
      # Allowlisted sanitized receipts only; no SQL/config/dump/private output.
      names=('backup-summary.json','operation-finished.json','fixture-signal-intent.json')if interrupted else('metadata-transition43.json','migration-verified.json','backup-summary.json','operation-finished.json')
      captured=[]
      for name in names:
       copied=subprocess.run(['docker','cp',container+':'+run_path+'/'+name,str(out/(prefix+name))],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=20)
       if copied.returncode==0:captured.append(name)
      if set(captured)!=set(names)or(not interrupted and execution_error is not None):
       (out/(prefix+'CALL.json')).write_text(json.dumps(dict(status='FAIL_OR_UNCERTAIN_OPERATOR_CALL',error_type=type(execution_error).__name__ if execution_error else'MissingProof',captured=captured,no_retry=True)))
       raise AssertionError('Operator43 outcome or required receipt not proven; no retry')
      operation_result=json.loads((out/(prefix+'operation-finished.json')).read_text())
      if interrupted:
       intent=json.loads((out/(prefix+'fixture-signal-intent.json')).read_text())
       need(isinstance(execution_error,AssertionError)and operation_result['status']=='FAILED'and operation_result['phase']=='CALLBACK'and operation_result['error_type']=='MaintenanceStopped'and intent==dict(operation=operation,signal='SIGTERM',phase='AFTER_BACKUP_BEFORE_SQL'),'Expected SIGTERM failure was not proven; no retry')
      else:need(execution_error is None and operation_result['status']=='PASS'and operation_result['phase']=='COMPLETED'and operation_result['callback']['status']=='PASS_SCHEMA43','Shared maintenance43 success not proven')
      need(operation_result['backup']['status']=='PASS_INTERNAL_BACKUP_RESTORE'and operation_result['cleanup']['status']=='UNFROZEN','Shared maintenance43 backup or unfreeze did not finish safely')
      need(shared.database_overrides(c)==[],'Database readonly override remained after maintenance')
      docker('exec','--user','postgres',container,'test','!','-e','/var/lib/postgresql/lajur-maintenance/owner.json')
      with admin()as fresh:need(fresh.execute('SHOW transaction_read_only').fetchone()==('off',),'Fresh connection remained read-only after maintenance')
      quarantine=operation_result['backup']['restore_database'];expected='lajur_restore_indeks32_'+operation[:16]
      need(quarantine==expected,'Unexpected fixture quarantine database name')
      state=c.execute("SELECT d.oid,pg_get_userbyid(d.datdba),d.datallowconn,shobj_description(d.oid,'pg_database')FROM pg_database d WHERE d.datname=%s",(quarantine,)).fetchone()
      need(state and state[1:] ==('postgres',False,'lajur-index32-backup:'+operation),'Quarantine ownership/comment/name not proven; do not drop')
      c.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(quarantine)))
      need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)',(quarantine,)).fetchone()==(True,),'Owned fixture quarantine was not removed')
      if interrupted:
       need(table_fingerprints(c)==before_rows and gates()==before_gates,'Interrupted maintenance changed98 legacy tables or42 metadata')
       need(not quote_gate.installed(c),'Interrupted maintenance installed quote43')
       checks.append('sigterm-after-backup-before-sql-unfreezes-with42-unchanged')
      (out/(prefix+'FIXTURE-CLEANUP.json')).write_text(json.dumps(dict(status='PASS',claim_released=True,default_readonly_restored=True,owned_quarantine_removed=True,quarantine_oid=state[0],source42_unchanged=interrupted,dump_scope='retained only inside disposable container until job cleanup')))
     cold_start_probe(43,shared)
    finally:
     if helper is not None:docker('rm',helper)
     shutil.rmtree(stage);shutil.rmtree(native)
   # A failing official guard is a hard failure. Never fall back to raw SQL.
   maintenance_installer43()
   checks.append('shared-freeze-backup-quarantine-official43-unfreeze')
   replay_rows=table_fingerprints(c);replay_gates=gates()
   official_installer43()
   need(table_fingerprints(c)==replay_rows and gates()==replay_gates,'Official installer replay changed rows or runtime metadata')
   checks+=['official-installer43-native-socket','official-installer43-replay-no-data-change']
  else:
   # Diagnostic-only first-pin collection; cannot produce release approval.
   with c.transaction():
    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(quote_sql.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(quote_sql.stem,hashlib.sha256(quote_sql.read_bytes()).hexdigest()))
  after_gates=gates();(out/'AFTER43-GATES.json').write_text(json.dumps(after_gates,indent=2,default=str))
  startup_after=c.execute(startup_contract.CATALOG).fetchone()[0]
  (out/'STARTUP43-CATALOGUE.json').write_text(json.dumps(dict(status='DIAGNOSTIC_NOT_A_BRIDGE_APPROVAL',before42=startup_before,after43=startup_after,expected42=startup_contract.EXPECTED,legacy_bridge_matches43=startup_after==startup_contract.EXPECTED),indent=2))
  quote_digest=c.execute(quote_gate.CATALOG).fetchone()[0]
  (out/'QUOTE43-CATALOGUE.json').write_text(json.dumps(dict(sql_sha256=hashlib.sha256(quote_sql.read_bytes()).hexdigest(),catalogue_sha256=quote_digest,expected=quote_gate.EXPECTED,pinned=quote_gate.pinned(),ready=quote_gate.ready(c)),indent=2))
  if quote_gate.pinned():
   need(current_gates_ready(after_gates)and quote_digest==quote_gate.EXPECTED,'Pinned43 current runtime chain did not become ready')
   subjects=[('lajur_pilot_identity',passwords[0]),('lajur_pilot_a',passwords[1]),('lajur_pilot_b',passwords[2])]
   def ready_subjects():
    for user,secret in subjects:
     with psycopg.connect(**base,user=user,password=secret)as reader:need(quote_gate.ready(reader),'Nonprivileged quote43 reader not ready: '+user)
   ready_subjects()
   async def ready_async_subjects():
    for user,secret in subjects:
     async with await psycopg.AsyncConnection.connect(**base,user=user,password=secret)as reader:need(await quote_gate.async_ready(reader),'Async nonprivileged quote43 reader not ready: '+user)
   asyncio.run(ready_async_subjects())
   with c.transaction(force_rollback=True):
    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('GRANT EXECUTE ON FUNCTION lajur._snapshot_penawaran43(uuid,jsonb,jsonb)TO PUBLIC')
    need(not quote_gate.ready(c),'Quote gate accepted a tampered private-function ACL')
   need(quote_gate.ready(c),'Quote gate failed to recover after ACL rollback');ready_subjects()
   checks+=['identity-a-b-quote43-ready','identity-a-b-quote43-async-ready','acl-tamper-closes-gate-and-rollback-recovers']
  products={};customers={};taxes={}
  for who in('a','b'):
   with actor(who)as a:
    a.execute('SELECT lajur.siapkan_akun_awal()')
    customer=uuid4();product=uuid4();tax=uuid4();version=uuid4()
    a.execute('SELECT lajur.simpan_kontak('+','.join(['%s']*11)+')',(customer,0,['pelanggan'],'Pelanggan contoh '+who,'Perusahaan contoh','contoh@fixture.invalid','','Alamat contoh',Jsonb({}),'',True))
    a.execute('SELECT lajur.simpan_produk('+','.join(['%s']*16)+')',(product,0,'PN-ITEM','Barang contoh','barang','Bahan','','kg',True,True,Decimal('100'),None,None,None,True,Jsonb([])))
    products[who]=product;customers[who]=customer
    a.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)',('2291','PPN Keluaran sintetis','liabilitas','kredit','2000'))
    a.execute('SELECT lajur.tambah_versi_pajak('+','.join(['%s']*17)+')',(tax,0,'PN-SYN11','PPN sintetis11','jual',version,'2026-01-01',None,'terutang',Decimal('11'),'umum',1,1,'2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','SINTETIS, bukan penetapan pajak',False))
    taxes[who]=(tax,version)
  extra_tax={}
  with actor()as a:
   for rate in(0,20):
    tax,version=uuid4(),uuid4();extra_tax[rate]=version
    a.execute('SELECT lajur.tambah_versi_pajak('+','.join(['%s']*17)+')',(tax,0,'PN-SYN'+str(rate),'PPN sintetis'+str(rate),'jual',version,'2026-01-01',None,'nol'if rate==0 else'terutang',Decimal(rate),'umum',1,1,'2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','SINTETIS, bukan penetapan pajak',False))
  def raw(who='a',**changes):
   v=dict(pelanggan=str(customers[who]),tanggal='2026-12-05',jatuh_tempo='',termin='Custom',referensi='',harga_termasuk_pajak=False,pesan='',
    item=[dict(id=str(uuid4()),produk=str(products[who]),produk_revisi='1',deskripsi='Barang contoh',jumlah='1',satuan='kg',harga='100',diskon_jenis='persen',diskon='0',versi_ppn='')]);v.update(changes);return penawaran.normalize_input(v)
  def preview(root,rev,data,who='a'):
   with actor(who)as a:return a.execute('SELECT lajur.pratinjau_penawaran43(%s,%s,%s)',(root,rev,Jsonb(data))).fetchone()[0]
  def save(root,rev,key,data,p,who='a',action=None,state='draf'):
   with actor(who)as a:return a.execute('SELECT lajur.simpan_penawaran43('+','.join(['%s']*7)+')',(root,rev,key,action or('buat'if rev==0 else'ubah'),state,Jsonb(data),p['fingerprint'])).fetchone()[0]
  def fails(call,state):
   try:call()
   except psycopg.Error as e:need(e.sqlstate==state,'Unexpected failure class '+str(e.sqlstate))
   else:raise AssertionError('Expected denial '+state)
  def data_fingerprint(exclude_quotes=True):
   # Only this test's explicit tax archival changes after baseline. Accounts,
   # contacts, products, tax versions and every financial table stay covered.
   ignored={'pajak','audit_pajak'}
   if exclude_quotes:ignored|={'nomor_penawaran43','penawaran43','versi_penawaran43','item_penawaran43'}
   return table_fingerprints(c,ignored)
  baseline=data_fingerprint()
  root=uuid4();data=raw();p=preview(root,0,data);need(p['snapshot']['total_minor']==10000,'Basic commercial total')
  count_before=c.execute('SELECT count(*)FROM lajur.penawaran43').fetchone();preview(root,0,data);need(c.execute('SELECT count(*)FROM lajur.penawaran43').fetchone()==count_before,'Preview allocated a document')
  key=uuid4();event=save(root,0,key,data,p);need(save(root,0,key,data,p)==event,'Replay returned a different receipt')
  need(c.execute('SELECT count(*)FROM lajur.versi_penawaran43 WHERE akar_id=%s',(root,)).fetchone()==(1,),'Replay duplicated version')
  checks+=['preview-no-document','create','same-key-replay']
  other=dict(data,referensi='different');fails(lambda:save(root,0,key,other,p),'P0003');checks.append('same-key-other-payload-denied')
  updated=dict(data,referensi='Diperbaiki');updated['item']=[dict(data['item'][0],deskripsi='Deskripsi baru')]
  p2=preview(root,1,updated);save(root,1,uuid4(),updated,p2);checks.append('edit-description-reference')
  fails(lambda:save(root,1,uuid4(),updated,p2),'P0003');checks.append('stale-version-denied')
  p3=preview(root,2,updated);save(root,2,uuid4(),updated,p3,action='status',state='diterima');checks.append('status-is-not-posting')
  p4=preview(root,3,updated);delete_key=uuid4();deleted=save(root,3,delete_key,updated,p4,action='hapus',state='dihapus')
  need(save(root,3,delete_key,updated,p4,action='hapus',state='dihapus')==deleted,'Delete replay differs');checks+=['delete-retains-audit','delete-replay']
  fails(lambda:preview(root,4,updated),'P0003');checks.append('deleted-root-cannot-edit')
  cross=raw();cross['pelanggan']=str(customers['b']);fails(lambda:preview(uuid4(),0,cross),'22023');checks.append('cross-tenant-customer-denied')
  cross=raw();cross['item'][0]['produk']=str(products['b']);fails(lambda:preview(uuid4(),0,cross),'P0003');checks.append('cross-tenant-product-denied')
  for who in('a','b'):
   bad=raw(who);bad['item'][0]['jumlah']='0.0000001';fails(lambda:preview(uuid4(),0,bad,who),'22023')
  checks.append('six-decimal-boundary')
  nominal=raw();nominal['item'][0].update(harga='1.25',diskon_jenis='nominal',diskon='1.25');rid=uuid4();pr=preview(rid,0,nominal);need(pr['snapshot']['total_minor']==0,'Full nominal discount');save(rid,0,uuid4(),nominal,pr);checks.append('nominal-minor-scale-zero')
  zero=raw();zero['item'][0]['harga']='0';need(preview(uuid4(),0,zero)['snapshot']['total_minor']==0,'Zero commercial price must remain valid');checks.append('zero-commercial-price')
  half=raw();half['item'][0].update(jumlah='0.5',harga='0.01',diskon='50');hp=preview(uuid4(),0,half)['snapshot'];need((hp['item'][0]['bruto_minor'],hp['item'][0]['diskon_minor'],hp['total_minor'])==(1,1,0),'Independent half-cent then discount oracle');checks.append('half-cent-then-discount-oracle')
  too_much=raw();too_much['item'][0].update(harga='1',diskon_jenis='nominal',diskon='1.01');fails(lambda:preview(uuid4(),0,too_much),'22023');checks.append('discount-over-gross-denied')
  excluded=raw();excluded['item'][0].update(harga='100',diskon_jenis='nominal',diskon='10',versi_ppn=str(taxes['a'][1]));ep=preview(uuid4(),0,excluded)['snapshot'];need((ep['neto_minor'],ep['ppn_minor'],ep['total_minor'])==(9000,990,9990),'Independent excluded tax oracle');checks.append('excluded-tax-nominal-discount-oracle')
  tiny=raw(harga_termasuk_pajak=True);tiny['item'][0].update(harga='0.03',versi_ppn=str(extra_tax[20]));tp=preview(uuid4(),0,tiny)['snapshot'];need((tp['neto_minor'],tp['ppn_minor'],tp['total_minor'])==(2,1,3),'Included tax rounded before net oracle');checks.append('included-tax-rounded-before-net-oracle')
  no_tax=raw();np=preview(uuid4(),0,no_tax)['snapshot'];zero_tax=raw();zero_tax['item'][0]['versi_ppn']=str(extra_tax[0]);zp=preview(uuid4(),0,zero_tax)['snapshot'];need(np['item'][0]['pajak']is None and zp['item'][0]['pajak']['perlakuan']=='nol'and zp['item'][0]['pajak']['versi_id']==str(extra_tax[0])and np['total_minor']==zp['total_minor'],'Zero tax must retain a distinct legal snapshot');checks.append('zero-tax-is-not-no-tax')
  taxed=raw();taxed['item'][0].update(harga='111',diskon='10',versi_ppn=str(taxes['a'][1]));taxed['harga_termasuk_pajak']=True
  rid=uuid4();pr=preview(rid,0,taxed);need((pr['snapshot']['neto_minor'],pr['snapshot']['ppn_minor'],pr['snapshot']['total_minor'])==(9000,990,9990),'Independent included tax oracle');save(rid,0,uuid4(),taxed,pr);checks.append('included-tax-discount-oracle')
  # Shared source effects are intentionally changed only in this synthetic catalogue.
  with actor()as a:a.execute('SELECT lajur.status_pajak(%s,%s,%s)',(taxes['a'][0],1,False))
  text_edit=dict(taxed,referensi='Teks saja');text_edit['item']=[dict(taxed['item'][0],deskripsi='Teks setelah arsip pajak')]
  pr2=preview(rid,1,text_edit);need(pr2['snapshot']['item']==pr['snapshot']['item'],'Text-only edit repriced archived tax');save(rid,1,uuid4(),text_edit,pr2);checks.append('archived-tax-text-edit-keeps-snapshot')
  race_root=uuid4();race=raw();rp=preview(race_root,0,race);race_key=uuid4()
  with ThreadPoolExecutor(max_workers=2)as pool:
   values=list(pool.map(lambda _:save(race_root,0,race_key,race,rp),range(2)))
  need(values[0]==values[1],'Concurrent replay differs');need(c.execute('SELECT count(*)FROM lajur.versi_penawaran43 WHERE akar_id=%s',(race_root,)).fetchone()==(1,),'Concurrent replay duplicated');checks.append('concurrent-replay-one-version')
  edit_root=uuid4();edit_raw=raw();edit_preview=preview(edit_root,0,edit_raw);save(edit_root,0,uuid4(),edit_raw,edit_preview)
  contenders=[dict(edit_raw,referensi='Concurrent left'),dict(edit_raw,referensi='Concurrent right')]
  proposals=[preview(edit_root,1,value)for value in contenders];edit_keys=[uuid4(),uuid4()];barrier=Barrier(2)
  def competing_edit(index):
   try:
    with actor()as writer:
     barrier.wait(timeout=10)
     result=writer.execute('SELECT lajur.simpan_penawaran43('+','.join(['%s']*7)+')',(edit_root,1,edit_keys[index],'ubah','draf',Jsonb(contenders[index]),proposals[index]['fingerprint'])).fetchone()[0]
    return dict(index=index,status='saved',event=result)
   except psycopg.Error as error:
    need(error.sqlstate=='P0003','Concurrent edit failed with an unexpected SQLSTATE');return dict(index=index,status='stale')
  with ThreadPoolExecutor(max_workers=2)as pool:edit_results=list(pool.map(competing_edit,range(2)))
  need(sorted(value['status']for value in edit_results)==['saved','stale'],'Distinct-key same-base edits did not produce one winner')
  chain=c.execute("SELECT id,revisi,asal_id,snapshot->'isian'->>'referensi',permintaan_id,snapshot FROM lajur.versi_penawaran43 WHERE akar_id=%s ORDER BY revisi",(edit_root,)).fetchall();winner=next(value for value in edit_results if value['status']=='saved')
  need(len(chain)==2 and[version[1]for version in chain]==[1,2]and chain[0][5]==edit_preview['snapshot']and chain[1][2]==chain[0][0]and chain[1][3]==contenders[winner['index']]['referensi']and chain[1][4]==edit_keys[winner['index']],'Concurrent edit lost or overwrote its immutable chain')
  checks.append('concurrent-distinct-keys-same-base-one-winner-no-overwrite')
  quote_tables={'nomor_penawaran43','penawaran43','versi_penawaran43','item_penawaran43'}
  role_before=table_fingerprints(c);pending_root=uuid4();pending_raw=raw();pending_preview=preview(pending_root,0,pending_raw)
  membership=c.execute("SELECT p.pengguna_id,p.perusahaan_id,m.peran,m.aktif FROM lajur.prinsipal p JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)WHERE p.role_name='lajur_pilot_a'").fetchone()
  need(membership and membership[3]is True,'Expected active synthetic membership')
  try:
   c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE(pengguna_id,perusahaan_id)=(%s,%s)',membership[:2])
   fails(lambda:preview(pending_root,0,pending_raw),'42501')
   fails(lambda:save(pending_root,0,uuid4(),pending_raw,pending_preview),'42501')
   fails(lambda:save(race_root,0,race_key,race,rp),'42501')
   now=table_fingerprints(c);need({k:v for k,v in now.items()if k in quote_tables}=={k:v for k,v in role_before.items()if k in quote_tables},'Revoked membership changed quote rows or PN counters')
  finally:c.execute('UPDATE lajur.keanggotaan SET aktif=%s WHERE(pengguna_id,perusahaan_id)=(%s,%s)',(membership[3],*membership[:2]))
  need(table_fingerprints(c)==role_before,'Membership restoration changed logical application state')
  def identity_call(statement,params):
   with psycopg.connect(**base,user='lajur_pilot_identity',password=passwords[0])as reader:return reader.execute(statement,params).fetchone()
  fails(lambda:identity_call('SELECT lajur.pratinjau_penawaran43(%s,%s,%s)',(pending_root,0,Jsonb(pending_raw))),'42501')
  fails(lambda:identity_call('SELECT lajur.simpan_penawaran43('+','.join(['%s']*7)+')',(pending_root,0,uuid4(),'buat','draf',Jsonb(pending_raw),pending_preview['fingerprint'])),'42501')
  need(table_fingerprints(c)==role_before,'Identity-role denied calls changed application state')
  checks+=['revoked-membership-denies-preview-save-and-replay','membership-restored-exact-state-no-quote-or-counter-change','identity-role-cannot-preview-or-write-quotes']
  b_root=uuid4();b_raw=raw('b');b_preview=preview(b_root,0,b_raw,'b');save(b_root,0,uuid4(),b_raw,b_preview,'b');checks.append('second-tenant-own-quote')
  for who in('a','b'):
   with actor(who)as a:
    rows=a.execute('SELECT DISTINCT perusahaan_id FROM lajur.penawaran43').fetchall();need(all(x[0]==companies['lajur_pilot_'+who]for x in rows),'Tenant data leaked')
    fails(lambda:a.execute('UPDATE lajur.versi_penawaran43 SET status=status'),'42501')
  checks.append('tenant-read-and-no-raw-write')
  # Exercise the real Python read adapter against PostgreSQL before opening a
  # browser. Mocked route/unit tests cannot catch SQL concatenation mistakes.
  from app import penawaran_read as read_model
  read_report=dict(status='STARTED_READ_BOUNDARIES',checks=[]);read_before=table_fingerprints(c);boundary='identity';subject=''
  roots={'a':race_root,'b':b_root};receipts={}
  try:
   for who in('a','b'):
    with actor(who)as reader:
     reader.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
     receipts[who]=reader.execute('SELECT permintaan_id,pengguna_id FROM lajur.versi_penawaran43 WHERE akar_id=%s AND revisi=1',(roots[who],)).fetchone()
     need(receipts[who]is not None,'Own quote receipt missing')
   for who in('a','b'):
    subject=who;other='b'if who=='a'else'a'
    with actor(who)as reader:
     reader.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
     boundary='listing';listing=read_model.listing(reader,1);need(any(row['id']==roots[who]for row in listing),'Own quote missing from listing');read_report['checks'].append(who+':listing')
     boundary='source';current=read_model.source(reader,roots[who]);need(current and current['id']==roots[who]and current['revisi']==1 and current['status']=='draf','Source quote differs');read_report['checks'].append(who+':source')
     boundary='filter-current-number';by_number=read_model.listing(reader,1,current['nomor']);need([row['id']for row in by_number]==[roots[who]]and by_number[0]['status']=='draf','Current PN filter did not return exactly the own active quote');read_report['checks'].append(who+':filter-current-number')
     boundary='filter-no-match';need(read_model.listing(reader,1,'NO-MATCH-'+str(uuid4()))==[],'A no-match query returned a quote');read_report['checks'].append(who+':filter-no-match')
     boundary='filter-deleted-excluded';need(read_model.listing(reader,1,'Diperbaiki')==[],'Default reference search included a deleted quote');read_report['checks'].append(who+':filter-deleted-excluded')
     boundary='filter-explicit-deleted';deleted_matches=read_model.listing(reader,1,'Diperbaiki','dihapus')
     need(([row['id']for row in deleted_matches]==[root]and deleted_matches[0]['revisi']==4 and deleted_matches[0]['status']=='dihapus')if who=='a'else deleted_matches==[],'Deleted reference filter returned an old version, duplicate or another company quote');read_report['checks'].append(who+':filter-explicit-deleted')
     boundary='version';version=read_model.version(reader,roots[who],1);need(version==current,'Version1 read differs from source');read_report['checks'].append(who+':version')
     boundary='history';history=read_model.history(reader,roots[who]);need([row['revisi']for row in history]==[1],'History does not contain the actual version');read_report['checks'].append(who+':history')
     boundary='receipt';receipt=read_model.receipt(reader,*receipts[who]);need(receipt and receipt['id']==roots[who]and receipt['revisi']==1,'Receipt read differs');read_report['checks'].append(who+':receipt')
     boundary='options';options=read_model.options(reader,dict(raw=current['snapshot']['isian']));need(str(customers[who])in{row['value']for row in options['pelanggan']['items']}and str(products[who])in{row['value']for row in options['produk']['items']},'Selected customer/product missing from options');read_report['checks'].append(who+':options')
     boundary='choices'
     for kind,ident in(('pelanggan',customers[who]),('produk',products[who]),('ppn',taxes[who][1])):
      choice=read_model.choices(reader,kind,selected=[ident]);need(str(ident)in{row['value']for row in choice['items']},'Own selected choice missing: '+kind)
      if kind=='ppn':need(all('01-01-2026'in row['label']and'2026-01-01'not in row['label']for row in choice['items']),'PPN picker date is not human DMY')
     read_report['checks'].append(who+':choices')
     boundary='cross-tenant'
     need(read_model.source(reader,roots[other])is None and read_model.version(reader,roots[other],1)is None and read_model.history(reader,roots[other])==[]and read_model.receipt(reader,receipts[other][0],receipts[who][1])is None,'Read adapter exposed another company quote')
     for kind,ident in(('pelanggan',customers[other]),('produk',products[other]),('ppn',taxes[other][1])):
      need(str(ident)not in{row['value']for row in read_model.choices(reader,kind,selected=[ident])['items']},'Selected choice exposed another company')
     read_report['checks'].append(who+':cross-tenant')
     if who=='a':
      boundary='historical-source';old=read_model.version(reader,root,1);latest=read_model.source(reader,root)
      need(old['revisi']==1 and latest['revisi']==4 and latest['status']=='dihapus'and[h['revisi']for h in read_model.history(reader,root)]==[4,3,2,1],'Historical quote revisions were not read independently');read_report['checks'].append(who+':historical-source')
   need(table_fingerprints(c)==read_before,'Read boundary queries changed application rows')
   read_report.update(status='PASS_REAL_PG_READ_BOUNDARIES',all_application_rows_unchanged=True)
  except Exception as error:
   read_report.update(status='FAIL_REAL_PG_READ_BOUNDARIES',subject=subject,boundary=boundary,error_type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None));raise AssertionError('Real quote read boundary failed; inspect sanitized READ43-REPORT.json')from None
  finally:(out/'READ43-REPORT.json').write_text(json.dumps(read_report,indent=2))
  checks.append('real-pg-read-boundaries-a-b-and-historical-isolation')
  need(data_fingerprint()==baseline,'A quote changed legacy financial state')
  checks.append('legacy-financial-state-identical')
  if quote_gate.pinned():
   from qa.penawaran.browser_pg import run as run_browser
   excluded={'nomor_penawaran43','penawaran43','versi_penawaran43','item_penawaran43','sesi','percobaan_login'}
   before_browser=table_fingerprints(c,excluded)
   browser_report=run_browser(base,passwords,companies,products,customers,out)
   need(browser_report['status']=='PASS_BROWSER_ACTUAL_ASGI_AUTH_AND_POSTGRES_FIXTURE','Quote browser QA did not pass')
   need(table_fingerprints(c,excluded)==before_browser,'Browser quote flow changed nonquote business or financial state')
   (out/'BROWSER43-FINANCIAL-RECONCILIATION.json').write_text(json.dumps(dict(status='PASS',tables=len(before_browser),rows_sha256=fingerprint_digest(before_browser),excluded=sorted(excluded),reason='Quotes and real authentication sessions/login counters are the only permitted changes')))
   checks.append('browser-entrypoint-financial-state-identical')
  else:(out/'BROWSER43-REPORT.json').write_text(json.dumps(dict(status='SKIP_UNPINNED_NOT_PASS',reason='Exact quote43 metadata pin is not set')))
  canonical_rows=table_fingerprints(c)
  def tenant_views(database):
   result={}
   for who in('a','b'):
    with actor(who,database)as a:
     roots=a.execute('SELECT perusahaan_id,id,nomor FROM lajur.penawaran43 ORDER BY id').fetchall()
     versions=a.execute('SELECT perusahaan_id,akar_id,revisi,status,total_minor FROM lajur.versi_penawaran43 ORDER BY akar_id,revisi').fetchall()
     need(roots and versions and all(row[0]==companies['lajur_pilot_'+who]for row in roots+versions),'Restoration tenant view leaked or lost own quote')
     result[who]=dict(roots=roots,versions=versions)
   return result
  source_tenants=tenant_views('postgres')
  restore_name='quote43_restore_'+uuid4().hex;dump_path='/tmp/'+restore_name+'.dump';created=False
  need(re.fullmatch('quote43_restore_[0-9a-f]{32}',restore_name)is not None,'Invalid temporary database name')
  need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)',(restore_name,)).fetchone()==(True,),'Temporary database already exists')
  restore_report=dict(status='STARTED_SYNTHETIC_RESTORE',tables=len(canonical_rows),rows=sum(count for count,_ in canonical_rows.values()),rows_sha256=fingerprint_digest(canonical_rows),dump_uploaded=False,cleanup=False)
  restore_started=time.monotonic()
  try:
   started=time.monotonic()
   docker('exec','--user','postgres',container,'pg_dump','-w','-U','postgres','-h','/var/run/postgresql','-Fc','-f',dump_path,'-d','postgres')
   restore_report['dump_seconds']=round(time.monotonic()-started,3)
   restore_report['dump_bytes']=int(docker('exec','--user','postgres',container,'stat','-c','%s','--',dump_path))
   docker('exec','--user','postgres',container,'createdb','-w','-U','postgres','-h','/var/run/postgresql','-T','template0','--',restore_name);created=True
   started=time.monotonic()
   docker('exec','--user','postgres',container,'pg_restore','-w','-U','postgres','-h','/var/run/postgresql','--exit-on-error','--single-transaction','-d',restore_name,dump_path)
   restore_report['restore_seconds']=round(time.monotonic()-started,3)
   c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(restore_name)))
   c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b').format(sql.Identifier(restore_name)))
   with admin(restore_name)as restored:
    need(table_fingerprints(restored)==canonical_rows,'Restored canonical rows differ')
    need(restored.execute(quote_gate.CATALOG).fetchone()==(quote_digest,),'Restored quote metadata differs')
    source_checks=[(hashlib.sha256(q.encode()).hexdigest(),c.execute(q,p).fetchone())for q,p,_ in quote_gate.checks()]
    restored_checks=[(hashlib.sha256(q.encode()).hexdigest(),restored.execute(q,p).fetchone())for q,p,_ in quote_gate.checks()]
    need(restored_checks==source_checks,'Restored runtime catalogue or role metadata differs')
   need(tenant_views(restore_name)==source_tenants,'Restored per-tenant quote views differ')
   restore_report.update(status='PASS_SYNTHETIC_DUMP_RESTORE',catalogue_sha256=quote_digest,tenant_views_identical=True,runtime_checks_identical=True)
  finally:
   try:
    cleanup_errors=[]
    try:
     if created:docker('exec','--user','postgres',container,'dropdb','-w','-U','postgres','-h','/var/run/postgresql','--',restore_name)
    except Exception:cleanup_errors.append('temporary database')
    try:docker('exec','--user','postgres',container,'rm','-f','--',dump_path)
    except Exception:cleanup_errors.append('container dump')
    need(not cleanup_errors,'Synthetic restore cleanup failed: '+','.join(cleanup_errors))
    need(c.execute('SELECT NOT EXISTS(SELECT FROM pg_database WHERE datname=%s)',(restore_name,)).fetchone()==(True,),'Restored fixture database not removed')
    restore_report['cleanup']=True
   finally:
    restore_report['elapsed_seconds']=round(time.monotonic()-restore_started,3)
    (out/'RESTORE43-REPORT.json').write_text(json.dumps(restore_report,indent=2))
  checks+=['native-dump-restore-all-canonical-rows','restored-runtime-metadata-and-roles','restored-two-tenant-read-isolation','temporary-restore-and-dump-cleaned']
  report=dict(status='PASS_DRAFT_QUOTE_SQL_CORE_NOT_RELEASE_APPROVAL',source_sha=os.environ['LAJUR_QUOTE_QA_SHA'],sql_sha=hashlib.sha256(quote_sql.read_bytes()).hexdigest(),postgres='18.7',checks=checks,
   baseline42_gates=before_gates,after43_gates=after_gates,compatibility_release_ready=current_gates_ready(after_gates),
   official_installer_verified=quote_gate.pinned(),browser_fixture_verified=quote_gate.pinned(),
   limits=['not fullCI/hosted/maintenance-rollout approval','browser uses actual ASGI/auth/SQL with fixture transport adapter; no external HTTPS/performance claim','rollback rehearsal starts from pristine42; no downgrade of posted quote43 data','dump/restore stays inside disposable native fixture container','fees and attachments not yet implemented']+([]if quote_gate.pinned()else['unpinned diagnostic-only: official installer and browser SKIPPED, not PASS']))
  (out/'CORE-REPORT.json').write_text(json.dumps(report,indent=2,default=str));print(json.dumps({'status':report['status'],'cases':len(checks),'compatibility_release_ready':report['compatibility_release_ready']}))

if __name__=='__main__':main()
