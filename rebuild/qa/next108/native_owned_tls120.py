"""Explicit approved owned profile. Actual HTTP -> Rust -> SCRAM/VerifyFull.
No production parser override, Railway identity, external network or deployment.
Only sanitized aggregate results leave the disposable private fixture.
"""
import hashlib,json,os,secrets,subprocess,sys,tempfile,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/source120-owned-tls'
REPOSITORY='hadimulyautama/lajur'
ENV_KEYS=('GITHUB_ACTIONS','RUNNER_ENVIRONMENT','GITHUB_REPOSITORY','GITHUB_EVENT_NAME','GITHUB_REF','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_SHA','CANDIDATE_SHA')

def run(args,timeout=120,stream=False):
 if stream:
  # Forward only the existing sanitized diagnostic records. Preserve the full
  # in-memory return for the original assertions; never print stderr/secrets.
  import threading
  process=subprocess.Popen(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  stdout=[];stderr=[]
  def consume(pipe,lines,forward):
   for line in pipe:
    lines.append(line)
    if forward and line.startswith(('OWNED_TLS120_CHECK=','OWNED_TLS120_FAILURE=','PERF119_')):print(line,end='',flush=True)
  readers=[threading.Thread(target=consume,args=(process.stdout,stdout,True),daemon=True),threading.Thread(target=consume,args=(process.stderr,stderr,False),daemon=True)]
  for reader in readers:reader.start()
  try:code=process.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   process.kill();process.wait()
   for reader in readers:reader.join(timeout=5)
   print('PERF119_TIMEOUT='+json.dumps(dict(command=Path(args[0]).name,seconds=timeout)),flush=True)
   raise
  for reader in readers:reader.join(timeout=5)
  if code:raise RuntimeError('Owned TLS diagnostic command failed: '+Path(args[0]).name)
  return ''.join(stdout)
 try:r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 except subprocess.TimeoutExpired as error:
  output=error.stdout or b''
  if isinstance(output,bytes):output=output.decode('utf-8',errors='replace')
  for line in output.splitlines():
   if line.startswith(('OWNED_TLS120_CHECK=','OWNED_TLS120_FAILURE=','PERF119_')):print(line,flush=True)
  print('PERF119_TIMEOUT='+json.dumps(dict(command=Path(args[0]).name,seconds=timeout)),flush=True)
  raise
 if r.returncode:
  for line in r.stdout.splitlines():
   if line.startswith(('OWNED_TLS120_CHECK=','OWNED_TLS120_FAILURE=','PERF119_')):print(line,flush=True)
  raise RuntimeError('Owned TLS diagnostic command failed: '+Path(args[0]).name)
 return r.stdout

def identity():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')==REPOSITORY and os.getenv('GITHUB_EVENT_NAME')=='push'and os.getenv('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit()
 e=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert e['repository']['private']and e['repository']['full_name']==REPOSITORY and e['ref']==BRANCH
 assert e['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 return rid,attempt

def cleanup(rid,attempt):
 name='lajur-tls120-'+rid+'-'+attempt
 r=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if r.returncode:return
 i=json.loads(r.stdout)[0];assert i['Config']['Labels']['lajur.qa.run']==rid and i['Config']['Labels']['lajur.qa.scope']=='owned-tls120'
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_TLS120_FIXTURE_VOLUME_AND_EPHEMERAL_SECRETS_REMOVED',flush=True)

def prefix_binding(root):
 proof=json.loads((root/'rebuild/qa/next108/owned_tls120_prefix7.json').read_text())
 assert proof['run']==49746697050 and proof['job']==153247933639 and proof['workflow_conclusion']=='success'
 assert proof['compiled_profile']=='release_same_pinned_rust_and_dependencies'
 assert len(proof['checks'])==7 and all(x['status']=='PASS'for x in proof['checks'])
 refreshed=False
 for path,expected in proof['unchanged_git_blobs'].items():
  p=root/path;assert p.is_file(),'Bound source missing: '+path
  raw=p.read_bytes();actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
  if actual!=expected:
   assert(path,actual)in(('rebuild/app/frontend_assets.py','be9567a0aaab2e3737a069ea6e6a237a563116ab'),('.github/workflows/source120-owned-tls.yml','45d1d71a9931911444a9a92115e4bbe938b2676d')),'Bound prefix source changed: '+path
   refreshed=True
 if refreshed:return None
 return {k:proof[k]for k in('run','job','candidate','workflow_conclusion','checks')}

def host():
 rid,attempt=identity();name='lajur-tls120-'+rid+'-'+attempt;image='lajur-tls120-qa:'+rid+'-'+attempt
 prefix_binding(ROOT)
 try:
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--label','lajur.qa.scope=owned-tls120',
   '--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(36),
   '-e','POSTGRES_INITDB_ARGS=--auth-local=peer --auth-host=scram-sha-256','--entrypoint','/bin/bash',image,
   '/usr/local/bin/lajur-owned-tls120-entrypoint'])
  for _ in range(150):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned PG startup')
  i=json.loads(run(['docker','inspect',name]))[0]
  assert i['HostConfig']['NetworkMode']=='none'and not i['HostConfig']['PortBindings']and i['HostConfig']['NanoCpus']==500000000 and i['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  # Include every CODE root in the closed proof manifest; no .git, environment,
  # credentials, business data or artifact downloads are copied.
  for p in('rebuild','backend','docs','.github','frontend','contracts'):run(['docker','cp',str(ROOT/p),name+':/qa108/src/'+p])
  # Assemble exact118 application source from checked code-only files. No git
  # history, DB, credentials, platform env or auth receipt enters the baseline.
  manifest=json.loads((ROOT/'rebuild/qa/perf119/baseline_manifest.json').read_text())
  assert manifest['base']=='1be3841dfd593ca3749d64b344afa81ea44a1a2e'
  def git_blob(path):
   raw=path.read_bytes()
   return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
  for path,expected in manifest['unchanged_app'].items():assert git_blob(ROOT/path)==expected,path
  run(['docker','exec',name,'mkdir','-p','/qa119'])
  run(['docker','exec',name,'cp','-a','/qa108/src','/qa119/base'])
  for path,expected in manifest['originals'].items():
   original=ROOT/'rebuild/qa/perf119/baseline'/Path(path).name
   assert git_blob(original)==expected,path
   run(['docker','cp',str(original),name+':/qa119/base/'+path])
  env=[]
  for k in ENV_KEYS:env+=['-e',k+'='+os.environ[k]]
  out=run(['docker','exec','--user','postgres',*env,'-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY',name,'/usr/local/bin/python','-B',
   '/qa108/src/rebuild/qa/next108/native_owned_tls120.py','--inside'],900,stream=True)
  lines=[s for s in out.splitlines()if s.startswith('OWNED_TLS120_RESULT=')];assert len(lines)==1
  r=json.loads(lines[0].split('=',1)[1]);assert r['status']=='VERIFIED_OWNED_NATIVE_HTTP_TLS'and r['beta_changed']is False
  print(lines[0],flush=True)
 finally:cleanup(rid,attempt)

def callback(ctx,*,reused_prefix=None):
 import psycopg
 from psycopg import sql
 from uuid import uuid4
 from app.internal_channel import Producer,ServerIdentity,encode
 checks=[];statuses=[];process=None
 def check(name,ok):
  print('OWNED_TLS120_CHECK='+json.dumps(dict(name=name,status='PASS'if ok else'FAIL')),flush=True)
  assert ok,name;checks.append(dict(name=name,status='PASS'))
 setup=ctx['setup'];read=ctx['read'];role=ctx['role'];company=ctx['company'];other=ctx['other'];M=ctx['M']
 with tempfile.TemporaryDirectory(prefix='lajur-tls120-owned-')as tmp:
  p=Path(tmp);p.chmod(0o700)
  def secret(path,data):path.write_text(data);path.chmod(0o600)
  def cert(name,san):
   run(['openssl','req','-new','-newkey','rsa:2048','-nodes','-keyout',str(p/(name+'.key')),'-out',str(p/(name+'.csr')),'-subj','/CN='+san])
   secret(p/(name+'.ext'),'subjectAltName=DNS:'+san+'\nextendedKeyUsage=serverAuth\n')
   run(['openssl','x509','-req','-in',str(p/(name+'.csr')),'-CA',str(p/'ca.crt'),'-CAkey',str(p/'ca.key'),'-CAcreateserial','-out',str(p/(name+'.crt')),'-days','1','-extfile',str(p/(name+'.ext'))])
   (p/(name+'.key')).chmod(0o600);(p/(name+'.crt')).chmod(0o600)
  run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(p/'ca.key'),'-out',str(p/'ca.crt'),'-days','1','-subj','/CN=Lajur-Owned-QA-Only'])
  (p/'ca.key').chmod(0o600);(p/'ca.crt').chmod(0o600);cert('server','localhost');cert('wrong-san','invalid.example')
  secret(p/'client-ca.crt',(p/'ca.crt').read_text())
  passwords={r:secrets.token_urlsafe(36)for r in(role,'lajur_pilot_b')}
  secret(p/'pg_hba.conf','local all all peer\nhostnossl all all 127.0.0.1/32 reject\nhostnossl all all ::1/128 reject\nhostssl postgres lajur_pilot_a,lajur_pilot_b 127.0.0.1/32 scram-sha-256\nhostssl postgres lajur_pilot_a,lajur_pilot_b ::1/128 scram-sha-256\nhost all all 0.0.0.0/0 reject\nhost all all ::0/0 reject\n')
  with setup.admin()as c:
   for r,pw in passwords.items():c.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(r),sql.Literal(pw)))
   c.execute(sql.SQL('ALTER SYSTEM SET ssl_cert_file={}').format(sql.Literal(str(p/'server.crt'))))
   c.execute(sql.SQL('ALTER SYSTEM SET ssl_key_file={}').format(sql.Literal(str(p/'server.key'))))
   c.execute(sql.SQL('ALTER SYSTEM SET hba_file={}').format(sql.Literal(str(p/'pg_hba.conf'))))
   c.execute('ALTER SYSTEM SET ssl=on')
  # The unchanged physical installer requires NO listener. Its genuine source,
  # owner/nonce and immutable installation have already finished before this
  # explicit, approved QA-only transport phase. Restart only this disposable
  # postmaster to enable its own loopback; never alter the physical guard.
  assert os.environ['PGDATA'].startswith('/var/lib/postgresql/')
  run(['pg_ctl','-D',os.environ['PGDATA'],'-w','restart','-l',str(p/'owned-postmaster.log'),'-o','-c listen_addresses=localhost -c unix_socket_permissions=0770'],60)
  for _ in range(50):
   try:
    with psycopg.connect(host='localhost',dbname='postgres',user=role,password=passwords[role],sslmode='verify-full',sslrootcert=str(p/'ca.crt'),connect_timeout=2)as c:
     ssl=c.execute('SELECT ssl,version FROM pg_stat_ssl WHERE pid=pg_backend_pid()').fetchone()
    break
   except psycopg.Error:time.sleep(.1)
  else:raise AssertionError('Owned TLS setup did not become ready')
  assert ssl[0]is True and ssl[1].startswith('TLSv1.') # setup readiness, not a second prefix-proof claim
  if reused_prefix is None:check('real staff password login negotiates verified TLS',True)
  manifest=dict(version=1,repository=REPOSITORY,run_id=os.environ['GITHUB_RUN_ID'],run_attempt=os.environ['GITHUB_RUN_ATTEMPT'],candidate=os.environ['CANDIDATE_SHA'],fixture_id='lajur-tls120-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT'],ca=str(p/'client-ca.crt'),credentials_json=json.dumps(passwords))
  secret(p/'manifest.json',json.dumps(manifest))
  key=secrets.token_bytes(32);boot=secrets.token_hex(16);producer=Producer(key,boot)
  env={k:v for k,v in os.environ.items()if not k.startswith(('PG','POSTGRES_','RAILWAY_','LAJUR_'))}
  env.update(LAJUR_NATIVE_SCOPE='OWNED_ACTIONS_TLS_ONLY',LAJUR_OWNED_TLS_MANIFEST=str(p/'manifest.json'),LAJUR_INTERNAL_KEY=encode(key),LAJUR_INTERNAL_BOOT=boot)
  def rejected(binary,settings):
   r=subprocess.run([binary],env=settings,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
   return r.returncode==1
  qa='/usr/local/bin/lajur-owned-native-qa'
  if reused_prefix is None:
   check('default production binary rejects owned QA profile',rejected('/usr/local/bin/lajur-normal-build-control',env))
   check('explicit QA profile rejects inherited PG and Railway context',all(rejected(qa,dict(env,**{k:'unexpected'}))for k in('PGHOST','RAILWAY_PROJECT_ID')))
   check('explicit QA profile rejects mismatched actual commit',rejected(qa,dict(env,GITHUB_SHA='0'*40)))
   (p/'manifest.json').chmod(0o644)
   check('explicit QA profile rejects non-private manifest',rejected(qa,env));(p/'manifest.json').chmod(0o600)
  identities={}
  for r in passwords:
   a,co=read(r,'SELECT *FROM lajur.konteks()');oid=read(r,'SELECT oid FROM pg_roles WHERE rolname=current_user')[0]
   identities[r]=ServerIdentity(str(a),str(co),r,oid,int(time.time()*1000)+600000)
  def request(target,body=None,who=role,identity=None,unsigned=False):
   method='GET'if body is None else'POST';data=b''if body is None else json.dumps(body,separators=(',',':')).encode();ct=''if body is None else'application/json'
   headers={}if unsigned else{'Authorization':producer.sign(identity or identities[who],method,target,data,ct,str(uuid4()))}
   if ct:headers['Content-Type']=ct
   req=urllib.request.Request('http://127.0.0.1:4099'+target,data=data if body is not None else None,headers=headers,method=method)
   try:
    with urllib.request.urlopen(req,timeout=12)as r:status=r.status;raw=r.read()
   except urllib.error.HTTPError as e:status=e.code;raw=e.read()
   statuses.append(status)
   try:return status,json.loads(raw)
   except ValueError:return status,None
  def start():
   nonlocal process
   process=subprocess.Popen(['/usr/local/bin/lajur-owned-native-qa'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   for _ in range(100):
    if process.poll()is not None:raise AssertionError('Explicit owned profile rejected')
    try:
     if request('/up')[0]==200:return
    except(OSError,urllib.error.URLError):pass
    time.sleep(.1)
   raise TimeoutError('Owned HTTP startup')
  def stop():
   if process is not None and process.poll()is None:process.terminate();process.wait(timeout=5)
  start()
  try:
   base='/api/v1/accounting';query='?kind=cash&from='+str(ctx['start'])+'&to='+str(ctx['end'])+'&per_page=100'
   target=base+'/reports/snapshot'+query
   if reused_prefix is None:
    status,r=request(target);check('native Rust report keeps canonical balance and unknown cash provenance',status==200 and int(r['snapshot']['balance']['assets_minor'])==1810*M and int(r['snapshot']['balance']['liabilities_minor'])==780*M and r['balance_difference_minor']=='0'and r['cash_difference_minor']=='0'and r['cash_classification_complete']is False)
    status,b=request('/api/v1/assets/adjustments/acquisitions/'+str(ctx['acquisition']));check('native asset reader preserves adopted same-parent value',status==200 and int(b['book_minor'])==700*M and b['verified']is True)
   sys.path.insert(0,'/qa108/src/rebuild/qa/perf119')
   import native_pages
   try:native_pages.profile(ctx,env,passwords,p/'client-ca.crt')
   except BaseException as error:
    import traceback
    frames=traceback.extract_tb(error.__traceback__)
    print('PERF119_PROFILE_FAILURE='+json.dumps(dict(type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None),message=(getattr(getattr(error,'diag',None),'message_primary',None)or'')[:400],frames=[dict(file=Path(x.filename).name,function=x.name,line=x.lineno)for x in frames[-8:]])),flush=True)
    raise
   # Obtain a new server context after a long read-only benchmark. This is
   # real current time and real role identity, never an expiry/clock override.
   for r in passwords:
    a,co=read(r,'SELECT *FROM lajur.konteks()');oid=read(r,'SELECT oid FROM pg_roles WHERE rolname=current_user')[0]
    identities[r]=ServerIdentity(str(a),str(co),r,oid,int(time.time()*1000)+600000)
   status,periods=request(base+'/period-control/periods?per_page=100')
   matching=[v for v in(periods or{}).get('rows',[])if v['start']==str(ctx['start'])and v['end']==str(ctx['end'])]
   check('period discovery uses official native list without raw table access',status==200 and len(matching)==1)
   period=matching[0]['period_id']
   status,state=request(base+'/period-control/periods/'+str(period));check('native period state reads own current revision',status==200 and state['open']is True)
   check('unsigned and client-supplied company scope are rejected',request(target,unsigned=True)[0]in(401,403)and request(target+'&company_id='+str(other))[0]==422)
   a=identities[role];forged=ServerIdentity(a.actor,str(other),a.principal,a.principal_oid,a.session_expires_ms)
   check('signed foreign company fails real database identity preflight',request(target,identity=forged)[0]==403)
   status,r=request(target,who='lajur_pilot_b');check('second real password principal sees only its sentinel',status==200 and int(r['snapshot']['balance']['assets_minor'])==9999*M)
   with setup.admin()as c:before=c.execute('SELECT count(*),coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal').fetchone()
   command=dict(company_id=str(company),period_id=str(period),request_id=str(uuid4()),action='close',expected_revision=state['revision'],reason='Owned native TLS close fixture',closed_event_id=None)
   status,closed=request(base+'/period-control/commands',command);status2,replay=request(base+'/period-control/commands',command)
   check('native close and signed retry retain one audited event',status==status2==200 and closed['current']['open']is False and replay['replayed']is True and closed['receipt']['event_id']==replay['receipt']['event_id'])
   reopen=dict(company_id=str(company),period_id=str(period),request_id=str(uuid4()),action='reopen',expected_revision=closed['current']['revision'],reason='Owned native TLS reopen fixture',closed_event_id=closed['current']['closed_event_id'])
   status,opened=request(base+'/period-control/commands',reopen)
   with setup.admin()as c:after=c.execute('SELECT count(*),coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal').fetchone()
   check('native audited reopen changes no financial journal',status==200 and opened['current']['open']is True and before==after)
   stop()
   run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(p/'wrong-ca.key'),'-out',str(p/'wrong-ca.crt'),'-days','1','-subj','/CN=Untrusted-Owned-QA'])
   secret(p/'client-ca.crt',(p/'wrong-ca.crt').read_text());start()
   check('same real Rust VerifyFull client rejects wrong CA',request(target)[0]==503);stop();secret(p/'client-ca.crt',(p/'ca.crt').read_text())
   with setup.admin()as c:
    c.execute(sql.SQL('ALTER SYSTEM SET ssl_cert_file={}').format(sql.Literal(str(p/'wrong-san.crt'))));c.execute(sql.SQL('ALTER SYSTEM SET ssl_key_file={}').format(sql.Literal(str(p/'wrong-san.key'))));c.execute('SELECT pg_reload_conf()')
   time.sleep(.2);start();check('same real Rust VerifyFull client rejects wrong server SAN',request(target)[0]==503);stop()
   with setup.admin()as c:
    c.execute(sql.SQL('ALTER SYSTEM SET ssl_cert_file={}').format(sql.Literal(str(p/'server.crt'))));c.execute(sql.SQL('ALTER SYSTEM SET ssl_key_file={}').format(sql.Literal(str(p/'server.key'))));c.execute('SELECT pg_reload_conf()')
   time.sleep(.2);start();status,r=request(target);check('valid TLS recovery restores unchanged canonical report',status==200 and int(r['snapshot']['balance']['assets_minor'])==1810*M);stop()
   with setup.admin()as c:leaks=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check('request-local connections all released',leaks==0)
   print('OWNED_TLS120_RESULT='+json.dumps(dict(status='VERIFIED_OWNED_NATIVE_HTTP_TLS',candidate=os.environ['CANDIDATE_SHA'],checks=checks,reused_prefix=reused_prefix,http_statuses=statuses,tls=ssl[1],beta_changed=False,full_ci=False,production_parser_changed=False,limits=['Owned localhost TLS profile, not Railway private network','No required status or artifact quota waiver','Existing financial and due-positive proofs reused only for identical scope']),sort_keys=True),flush=True)
  finally:stop()

if __name__=='__main__':
 if sys.argv[1:]==['--cleanup']:cleanup(*identity())
 elif sys.argv[1:]==['--preflight']:
  identity();prefix_binding(ROOT);print('OWNED_TLS120_SOURCE_BINDING279_PASS',flush=True)
 elif sys.argv[1:]==['--inside']:
  sys.path[:0]=['/qa108/src/rebuild/qa/next108']
  import native_combined119
  try:
   reuse=prefix_binding(ROOT)
   native_combined119.inside(lambda ctx:callback(ctx,reused_prefix=reuse))
  except BaseException as e:
   print('OWNED_TLS120_FAILURE='+json.dumps(dict(error_type=type(e).__name__)),flush=True);raise
 else:assert not sys.argv[1:];host()
