"""Official Actions-only actual pg-start75 delta, with simulated platform IDs.
Runs solely inside the owned fixture container/volume. No hosted connection/key.
The real TLS, local peer, source/volume/role gates and verifier remain unchanged.
"""
import ast,hashlib,json,os,re,subprocess,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'rebuild'))
from app.startup75 import TARGET
checks=[]
def check(name,ok,**facts):
 assert ok,name
 checks.append(dict(name=name,status='PASS',**facts))
def run(args,timeout=30):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise RuntimeError('Scoped fixture command failed: '+args[0]+': '+r.stderr[-1200:])
 return r.stdout
name='';private=None
DOMAIN='startup108.synthetic.railway.internal'
def d(args,timeout=30):return run(['docker','exec',name,*args],timeout)
def pg(args,timeout=30):return d(['gosu','postgres',*args],timeout)
def read(sql):return pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres','-c',sql]).strip()
def stop_db():pg(['/usr/lib/postgresql/18/bin/pg_ctl','-D','/var/lib/postgresql/18/docker','-m','fast','-w','stop'])
def bare_start():pg(['/usr/lib/postgresql/18/bin/pg_ctl','-D','/var/lib/postgresql/18/docker','-l','/tmp/wrapper-bootstrap.log','-o','-c listen_addresses= -c unix_socket_permissions=0770','-w','start'])
def scope():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 assert os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']=='482896a9ec8345ca91ff3f3d967c764c474cb334'and event['head']['repo']['private']
 assert event['head']['sha']==run(['git','rev-parse','HEAD']).strip()==os.environ['CANDIDATE_SHA']
 info=json.loads(run(['docker','inspect',name]))[0]
 assert info['Config']['Labels']['lajur.qa.run']==os.environ['GITHUB_RUN_ID']
 assert info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
 assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
 assert any(x['Destination']=='/var/lib/postgresql'for x in info['Mounts'])
def certs():
 p=private
 run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-keyout',str(p/'ca.key'),'-out',str(p/'ca.pem'),'-subj','/CN=startup108 synthetic CA','-addext','basicConstraints=critical,CA:TRUE','-addext','keyUsage=critical,keyCertSign,cRLSign'])
 run(['openssl','req','-new','-newkey','rsa:2048','-nodes','-keyout',str(p/'server.key'),'-out',str(p/'server.csr'),'-subj','/CN='+DOMAIN])
 (p/'extensions').write_text('subjectAltName=DNS:'+DOMAIN+'\nextendedKeyUsage=serverAuth\n')
 run(['openssl','x509','-req','-in',str(p/'server.csr'),'-CA',str(p/'ca.pem'),'-CAkey',str(p/'ca.key'),'-CAcreateserial','-days','1','-extfile',str(p/'extensions'),'-out',str(p/'server.pem')])
 run(['docker','cp',str(p/'ca.pem'),name+':/tmp/wrapper-ca.pem'])
def platform_env(action,expected=None):
 # These are test inputs only, not Railway-issued attestation. Network is none.
 return {**TARGET,'RAILWAY_DEPLOYMENT_ID':str(uuid4()),'RAILWAY_GIT_COMMIT_SHA':os.environ['CANDIDATE_SHA'],'RAILWAY_PRIVATE_DOMAIN':DOMAIN,'LAJUR_PG_MODE':'private-tls','LAJUR_PILOT_ACTION':action,'LAJUR_MIGRATION75_EXPECTED_SHA':expected or os.environ['CANDIDATE_SHA'],'LAJUR_MIGRATION75_OPERATION':str(uuid4()),'LAJUR_PG_CA_PEM':(private/'ca.pem').read_text(),'LAJUR_PG_CERT_PEM':(private/'server.pem').read_text(),'LAJUR_PG_KEY_PEM':(private/'server.key').read_text()}
def launch(env,label):
 argv=['docker','exec']
 for key,value in env.items():argv+=['-e',key+'='+value]
 argv+=[name,'/usr/local/bin/lajur-pg-start']
 log=private/(label+'.private.log');f=log.open('w')
 return subprocess.Popen(argv,stdout=f,stderr=subprocess.STDOUT),f,log
def wait_ready(proc,log):
 deadline=time.monotonic()+60
 while time.monotonic()<deadline:
  if proc.poll()is not None:raise RuntimeError('Actual wrapper exited before ready: '+log.read_text()[-1400:])
  text=log.read_text()
  if 'STAGE installation_complete'in text:
   try:
    if read("SELECT current_setting('ssl'),current_setting('listen_addresses')")=='on|::':return
   except RuntimeError:pass
  time.sleep(.15)
 raise TimeoutError('Actual wrapper ready deadline')
def tls_checks():
 # Credentials are generated inside the fixture and never returned to host/log.
 code="""import json,psycopg
from app import financial_startup74
p=json.load(open('/tmp/wrapper-auth.private.json'))
base=dict(host='startup108.synthetic.railway.internal',hostaddr='::1',dbname='postgres',sslmode='verify-full',sslrootcert='/tmp/wrapper-ca.pem',connect_timeout=3)
for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(**base,user=role,password=p[role],autocommit=True)as c:
  assert c.pgconn.ssl_in_use and financial_startup74.ready(c)
  if role!='lajur_pilot_identity':assert c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()==(1,)
for role in p:
 if role.startswith('lajur_sistem_'):
  with psycopg.connect(**base,user=role,password=p[role])as c:assert c.pgconn.ssl_in_use
try:psycopg.connect(**base,user='postgres',password='unused-fixture-admin')
except psycopg.Error:pass
else:raise AssertionError('Admin network access unexpectedly allowed')
print('TLS_RUNTIME_ROLES_AND_ADMIN_REJECTION_VERIFIED')
"""
 out=pg(['/usr/bin/env','PYTHONPATH=/app','/usr/local/bin/python','-B','-c',code])
 return out.strip()=='TLS_RUNTIME_ROLES_AND_ADMIN_REJECTION_VERIFIED'
def main():
 global name,private
 name='lajur-owned108-'+os.environ['GITHUB_RUN_ID'];scope()
 started=time.monotonic();folder=tempfile.TemporaryDirectory(prefix='startup108-wrapper-',dir=os.environ['RUNNER_TEMP']);private=Path(folder.name);private.chmod(0o700)
 report={'status':'RUNNING','checks':checks,'full_ci':False,'beta_changed':False,'platform_environment_simulated':True,'scope':'actual pg-start socket migration then private-TLS boot; not Railway deployment'}
 processes=[]
 try:
  # Fixture source is the exact already-qualified seed helper; call setup only.
  code="import importlib.util,json,os;from pathlib import Path;s=importlib.util.spec_from_file_location('seed','/qa108/native_startup75.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);v=m.seed();p=Path('/tmp/wrapper-auth.private.json');p.write_text(json.dumps(v));p.chmod(0o600);print('SEEDED_CANONICAL74')"
  assert pg(['/usr/local/bin/python','-B','-c',code],timeout=120).strip()=='SEEDED_CANONICAL74'
  check('canonical74 fixture ready with two balanced journals',read('SELECT count(DISTINCT perusahaan_id),count(*)FROM lajur.jurnal')=='2|2')
  certs();stop_db()
  if sys.argv[1:]==['--baseline-only']:
   proc,f,log=launch(platform_env('verify-existing'),'baseline74-reader');processes.append((proc,f));wait_ready(proc,log)
   check('actual compatible-reader startup accepts74 without invoking migration','STAGE existing_installation_verified'in log.read_text()and 'COMMITTED_VERIFIED'not in log.read_text()and read("SELECT count(*)FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'")=='0')
   check('baseline74 TLS runtime roles and tenant isolation remain valid',tls_checks())
   check('baseline74 reader leaves two journals and no maintenance claim',read('SELECT count(*)FROM lajur.jurnal')=='2'and pg(['/usr/local/bin/python','-c',"from pathlib import Path;assert not Path('/var/lib/postgresql/lajur-maintenance/owner.json').exists();print('ok')"]).strip()=='ok')
   stop_db();proc.wait(timeout=15);f.close();report['status']='VERIFIED_BASELINE74_READER_STARTUP_DELTA';return
  assert not sys.argv[1:],'Unknown QA mode'
  proc,f,log=launch(platform_env('apply-reviewed75','0'*40),'wrong-sha');processes.append((proc,f))
  proc.wait(timeout=30);f.close()
  check('actual wrapper rejects unapproved candidate before migration',proc.returncode!=0 and 'Unapproved image SHA'in log.read_text())
  bare_start();check('rejected activation preserved schema74 and journal facts',read("SELECT count(*)FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'")=='0'and read('SELECT count(*)FROM lajur.jurnal')=='2');stop_db()
  proc,f,log=launch(platform_env('apply-reviewed75'),'approved75');processes.append((proc,f));wait_ready(proc,log)
  check('actual startup commits75 and verifies reader before private-TLS listener','STAGE approved75_and_reader_verified'in log.read_text()and 'COMMITTED_VERIFIED'in log.read_text()and read("SELECT count(*)FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'")=='1')
  check('runtime TLS verify-full and tenant isolation work; admin TCP remains rejected',tls_checks())
  check('actual startup preserves two canonical journals and balance',read('SELECT count(DISTINCT perusahaan_id),count(*)FROM lajur.jurnal')=='2|2'and read('SELECT (sum(debit-kredit)=0)::int FROM lajur.baris_jurnal')=='1')
  stop_db();proc.wait(timeout=15);f.close()
  proc,f,log=launch(platform_env('verify-existing'),'compatible-restart');processes.append((proc,f));wait_ready(proc,log)
  check('compatible verify-existing restart reads75 without a second migration','STAGE existing_installation_verified'in log.read_text()and 'COMMITTED_VERIFIED'not in log.read_text()and read("SELECT count(*)FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'")=='1'and read('SELECT count(*)FROM lajur.jurnal')=='2')
  check('fresh runtime has no leftover readonly override prepared transaction or maintenance claim',read("SELECT count(*)FROM pg_db_role_setting WHERE setdatabase=(SELECT oid FROM pg_database WHERE datname='postgres')AND setrole=0")=='0'and read('SELECT count(*)FROM pg_prepared_xacts')=='0'and pg(['/usr/local/bin/python','-c',"from pathlib import Path;assert not Path('/var/lib/postgresql/lajur-maintenance/owner.json').exists();print('ok')"]).strip()=='ok')
  stop_db();proc.wait(timeout=15);f.close();report['status']='VERIFIED_ACTUAL_STARTUP75_WRAPPER_DELTA'
 except BaseException as e:
  report.update(status='FAILED',error_type=type(e).__name__);raise
 finally:
  # Container/volume cleanup is a separate unconditional workflow step.
  for proc,f in processes:
   if proc.poll()is None:proc.terminate()
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=3)
   if not f.closed:f.close()
  folder.cleanup();report['local_cleanup']=not private.exists();report['elapsed_ms']=round((time.monotonic()-started)*1000,2)
  print(json.dumps(report,sort_keys=True),flush=True)
if __name__=='__main__':main()
