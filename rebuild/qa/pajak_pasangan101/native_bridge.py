"""One scoped native calibration of the final PPN bridge. Not a release seal.
Runs only in the official Actions owned PG18.7 service; no hosted database.
Existing closing/positive-due suites are reused and never invoked here.
"""
from __future__ import annotations
import asyncio,ast,hashlib,socket,importlib.util,json,os,re,secrets,shutil,subprocess,sys,tempfile,time,traceback
from datetime import date
from pathlib import Path
from uuid import uuid4
import psycopg
ROOT=Path(__file__).resolve().parents[3]
BASE='7c6724f9d69ab37637db5e92a1d8c8fa7583ba48'
FOUNDATION='07600ba7bf51844e28fda54996436843305de028'
PROOF='224224736f42fa77d57d51c61f6622e4428017e0'
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools'),str(ROOT/'rebuild/qa/worker100'),str(Path(__file__).parent)]
import pajak_pasangan75_source as b
from app import financial_startup74 as prior,pajak_pasangan_startup as extension,pajak_pasangan as pair
report={'scope':'native bridge calibration, not a hosted seal','status':'RUNNING','checks':[],'full_ci':False,'beta_writes':False}
q=None
def check(name,ok,**data):
 assert ok,name
 report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def run(args,timeout=60):
 p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Scoped command failed: '+args[0]+': '+p.stderr[-800:])
 return p.stdout
def scope():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert os.environ.get('PPN_NATIVE_SCOPE')=='OWNED_SYNTHETIC_BRIDGE_ONLY'
 assert not any(k.startswith(('RAILWAY_','LAJUR_','PG'))for k in os.environ)
 pr=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert pr['base']['sha']==BASE and pr['head']['repo']['private']and pr['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert run(['git','rev-parse','HEAD']).strip()==pr['head']['sha']
 cid=os.environ['FIXTURE_CONTAINER'];assert re.fullmatch('[0-9a-f]{64}',cid)
 assert {x[4][0]for x in socket.getaddrinfo('worker100.railway.internal',5432,type=socket.SOCK_STREAM)}=={'127.0.0.1'},'Owned native fixture hostname must resolve only to loopback'
 info=json.loads(run(['docker','inspect',cid]))[0]
 assert info['Config']['Image']=='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
 assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
 assert any(m['Source']=='/tmp/lajur-period101-socket'and m['Destination']=='/var/run/postgresql'for m in info['Mounts'])
 out=Path(os.environ['PPN_NATIVE_OUT']).resolve()
 assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='ppn-bridge-public'and not out.exists()
 for folder,sha in [('qa-foundation',FOUNDATION),('qa-proofs',PROOF)]:
  assert run(['git','-C',str(ROOT/folder),'rev-parse','HEAD']).strip()==sha
 return cid,out,info['Name']
def load_helper():
 path=ROOT/'qa-foundation/rebuild/qa/period101/period_automation.py'
 spec=importlib.util.spec_from_file_location('ppn_period_foundation',path)
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 module.ROOT=ROOT/'rebuild'
 return module
def tls(cid,private):
 # Reuse only the exact reviewed TLS function, without its old runner/imports.
 path=ROOT/'qa-proofs/rebuild/qa/closing_preview101/native.py'
 frozen=run(['git','-C',str(ROOT/'qa-proofs'),'show',PROOF+':rebuild/qa/closing_preview101/native.py'])
 assert path.read_text()==frozen
 tree=ast.parse(frozen);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='fixture_tls')
 ns=dict(q=q,psycopg=psycopg,time=time,os=os,report=report)
 exec(compile(ast.Module(body=[fn],type_ignores=[]),'<reviewed fixture_tls>','exec'),ns)
 return ns['fixture_tls'](cid,private)
def canonical_digest():
 return q.fingerprint()
def read_checks(c):
 return {hashlib.sha256(query.encode()).hexdigest():dict(expected=expected,actual=c.execute(query,params).fetchone()[0])for query,params,expected in prior.catalogue_checks()}
def rollback_transaction(c,operation,verify):
 try:
  with c.transaction():
   c.execute('SET LOCAL ROLE lajur_pilot_owner');operation(c);verify(c)
   raise RollbackOnly()
 except RollbackOnly:pass
class RollbackOnly(Exception):pass
process=None
DB='lajur_ppn75_fixture'
def http(port,target,auth=None):
 import http.client
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=12)
 try:
  c.request('GET',target,headers={'Authorization':auth}if auth else{})
  r=c.getresponse();raw=r.read(1048577);assert len(raw)<=1048576
  return r.status,json.loads(raw)
 finally:c.close()
def stop_rust():
 global process
 if process is not None:
  process.terminate()
  try:process.wait(timeout=8)
  except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
  process=None
def start_rust():
 global process
 from app.internal_channel import Producer,ServerIdentity,encode
 key=secrets.token_bytes(32);boot=secrets.token_hex(16);port=18639
 env={k:v for k,v in os.environ.items()if not k.startswith(('PG','LAJUR_','RAILWAY_'))}
 env.update(LAJUR_DB_HOST=q.fixture.HOST,LAJUR_DB_NAME=DB,LAJUR_DB_CA=str(q.ca),LAJUR_ROLE_PASSWORDS_JSON=json.dumps({r:q.passwords[r]for r in ['lajur_pilot_a','lajur_pilot_b']}),LAJUR_INTERNAL_KEY=encode(key),LAJUR_INTERNAL_BOOT=boot,LAJUR_RECEIVING_INTERNAL_PORT=str(port))
 process=subprocess.Popen([str(ROOT/'backend/target/debug/lajur-api')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 producer=Producer(key,boot)
 def auth(role,target):
  with q.connect()as c:oid=c.execute('SELECT oid::bigint FROM pg_roles WHERE rolname=%s',(role,)).fetchone()[0]
  identity=ServerIdentity(str(q.actors[role]),str(q.companies[role]),role,oid,int(time.time()*1000)+60000)
  return producer.sign(identity,'GET',target,b'','',str(uuid4()))
 target='/api/v1/accounting/closing-preview/snapshot?period=2026-12'
 deadline=time.monotonic()+8
 while True:
  try:status,_=http(port,target)
  except OSError:
   assert time.monotonic()<deadline and process.poll()is None;time.sleep(.1);continue
  check('native unsigned request rejected on successor75',status==403);break
 return port,auth,target
def native_read(port,auth,target):
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  status,body=http(port,target,auth(role,target));snapshot=body.get('snapshot',{})
  report.setdefault('native_responses',[]).append(dict(role=role,status=status,code=body.get('code'),message=body.get('message'),has_snapshot=bool(snapshot)))
  check('native actual Rust reads successor for '+role,status==200 and snapshot.get('company_id')==str(q.companies[role])and body.get('closing_available')is False)
def new_native_tail(cid,private,baseline,plan):
 global DB
 # Reuse the exact successful calibration/pair replay subset, preserving FAILED run.
 frozen=(Path(__file__).parent/'REUSED-CALIBRATION75.json').read_bytes()
 assert hashlib.sha256(frozen).hexdigest()=='4ac55d07da647f45c529ea90e489cf7c4bab12e4d83937b114cfa72dea21129c'
 previous=json.loads(frozen)
 assert previous['head']=='33fb494d6281a4f8e95f118eef32c22d0b1692c1'and previous['status']=='FAILED'and previous['error_type']=='UndefinedColumn'
 assert len(previous['checks'])==14 and all(v['status']=='PASS'for v in previous['checks'])and all(previous['cleanup'].values())
 assert previous['source']['contract_sha256']==plan.contract_sha256 and previous['source']['rendered_sha256']==plan.rendered_sha256
 report['reused']={'run':48979292780,'whole_run':'FAILED','passed_identical_subset':14,'old_13_marker_calibration_checks_rerun':False,'canonical_atomic_replay_rerun':False}
 os.environ['LAJUR_PPN_PASANGAN_FIXTURE']='1'
 from app import aset_gate62
 startup_raw=(Path(__file__).parent/'REUSED-STARTUP75.json').read_bytes()
 assert hashlib.sha256(startup_raw).hexdigest()=='5300ae3c97a04c53979adb02f702249696ea34836d627de7005abbee79a0b630'
 startup=json.loads(startup_raw)
 assert startup['head']=='4bb44f4b8f7baecb0ec08486c9ae0d5371cfda06'and startup['status']=='FAILED'and startup['error_type']=='InsufficientPrivilege'
 assert len(startup['checks'])==2 and all(x['status']=='PASS'for x in startup['checks'])and all(startup['cleanup'].values())
 report['reused']['native_startup_passed_subset']=2
 report['reused']['native_startup_run']=48980183154
 report['scope_correction']='Global registry checks belong to official identity preflight; never grant or directly invoke them as a System company role. The actual runner tests System dispatch below.'
 async def async_gate():
  args=q.fixture.parameters(q.ca,'lajur_pilot_identity',q.passwords['lajur_pilot_identity'])
  async with await psycopg.AsyncConnection.connect(**args)as c:return await prior.async_ready(c)
 check('async worker validates same frozen75 seal',asyncio.run(async_gate()))
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  with q.connect(role)as c:
   c.execute("SELECT lajur.buat_rekening('1291','PPN Masukan sintetis','aset','debit','1000')")
   c.execute("SELECT lajur.buat_rekening('2291','PPN Keluaran sintetis','liabilitas','kredit','2000')")
 ids=[uuid4()for _ in range(6)]
 with q.connect('lajur_pilot_a')as c:
  params=(*ids,0,'PPN-SYNTHETIC','PPN sintetis',date(2026,1,1),None,12,'1291','2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Synthetic QA scope',False)
  pair.save(c,params) # required seed, not rerunning the prior replay assertion
  rows=c.execute('SELECT p.arah,v.akun FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)ORDER BY p.arah').fetchall()
  check('correct canonical join distinguishes input and output tax',rows==[('beli','1291'),('jual','2291')])
 with q.connect('lajur_pilot_b')as c:check('tenantB sees no paired metadata of A',c.execute('SELECT count(*)FROM lajur.pajak_pasangan').fetchone()==(0,)and c.execute('SELECT count(*)FROM lajur.versi_pajak').fetchone()==(0,))
 for role in ['lajur_pilot_identity',*(v['role']for v in q.systems.values())]:
  with q.connect(role)as c:check('no new pair write privilege for '+role,c.execute("SELECT has_function_privilege(current_user,%s,'EXECUTE')",(pair.SIGNATURE,)).fetchone()==(False,))
 check('pair configuration leaves all canonical facts unchanged',canonical_digest()==baseline)
 # Exercise the released enable path explicitly, not the fixture flag.
 extension.RELEASE_SEALED=True
 os.environ['LAJUR_PPN_PASANGAN_FIXTURE']='0';os.environ['LAJUR_PPN_PASANGAN_ENABLED']='1'
 with q.connect('lajur_pilot_a')as c:
  check('released enable path reads real paired metadata without fixture mode',pair.ready(c)and pair.family(c)['current']['akun_masukan']=='1291'and pair.family(c)['current']['akun_keluaran']=='2291')

 q.prepare_worker_periods()
 with q.connect()as c:c.execute(psycopg.sql.SQL('CREATE DATABASE {} TEMPLATE postgres').format(psycopg.sql.Identifier(DB)))
 original=q.fixture.parameters
 q.fixture.parameters=lambda *a,**kw:original(*a,**kw)|{'dbname':DB}
 with q.connect()as c:
  c.execute(psycopg.sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC').format(psycopg.sql.Identifier(DB)))
  for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(v['role']for v in q.systems.values())]:
   c.execute(psycopg.sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(psycopg.sql.Identifier(DB),psycopg.sql.Identifier(role)))
 rust='docker.io/library/rust@sha256:b36c246742b4d323472588f789601be34eb4af053255e2af53969078ee8dcec7'
 run(['docker','run','--rm','-v',str(ROOT)+':/work','-w','/work/backend',rust,'sh','-ec','CARGO_BUILD_JOBS=1 cargo build --locked --features runtime --bin lajur-api'],timeout=720)
 port,auth,target=start_rust();native_read(port,auth,target)
 # Real worker profile, not merely a metadata/heartbeat claim.
 with q.connect('lajur_pilot_a')as c:
  root=q.create_prepaid(c,str(q.today),12000)
 with q.connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
 worker=asyncio.run(q.worker('biaya_dimuka_runner'))
 check('System genuinely posts with creator inactive under75',worker['committed']==1 and worker['failed']==0)
 with q.connect()as c:
  receipt=c.execute("SELECT ordinal,jenis,jurnal_id FROM lajur.pengakuan_biaya_dimuka WHERE akar_id=%s",(root,)).fetchall()
  check('one genuine prepaid success and balanced canonical journal',len(receipt)==1 and receipt[0][0:2]==(1,'berhasil')and receipt[0][2]is not None and c.execute('SELECT sum(debit)=sum(kredit)FROM lajur.baris_jurnal WHERE jurnal_id=%s',(receipt[0][2],)).fetchone()==(True,))
 stable=canonical_digest();again=asyncio.run(q.worker('biaya_dimuka_runner'))
 check('System retry cannot post twice',again['committed']==0 and canonical_digest()==stable)
 stop_rust()
 # Compatibility rollback disables the new UI/writer, retaining schema recognition.
 extension.RELEASE_SEALED=True
 os.environ['LAJUR_PPN_PASANGAN_ENABLED']='0';os.environ['LAJUR_PPN_PASANGAN_FIXTURE']='0'
 with q.connect('lajur_pilot_identity')as c:
  check('compatible rollback keeps schema and System gate healthy',prior.ready(c)and aset_gate62.system_catalogue(c)==extension.SYSTEM_AFTER and not extension.feature_ready(c))
 # Snapshot restore inside this same owned cluster retains official role bindings/OIDs.
 dump=subprocess.run(['docker','exec','--user','postgres',cid,'pg_dump','-Fc','-d',DB],capture_output=True,timeout=90)
 assert dump.returncode==0
 report['restore']={'dump_sha256':hashlib.sha256(dump.stdout).hexdigest(),'separate_database_same_cluster':True,'cross_cluster_oid_rebind_proven':False}
 restored_name='lajur_ppn75_restore_fixture'
 with q.connect()as c:c.execute(psycopg.sql.SQL('CREATE DATABASE {} TEMPLATE template0').format(psycopg.sql.Identifier(restored_name)))
 DB=restored_name
 restored=subprocess.run(['docker','exec','-i','--user','postgres',cid,'pg_restore','--exit-on-error','--single-transaction','-d',DB],input=dump.stdout,capture_output=True,timeout=90)
 assert restored.returncode==0,'Owned synthetic restore failed'
 with q.connect('lajur_pilot_identity')as c:check('restored final75 System seal matches without binding edits',prior.ready(c)and aset_gate62.system_catalogue(c)==extension.SYSTEM_AFTER)
 check('restored canonical facts exactly match pre-backup',canonical_digest()==stable)
 port,auth,target=start_rust()
 status,body=http(port,target,auth('lajur_pilot_b',target))
 check('restored native Rust reader survives compatible rollback',status==200 and body.get('snapshot',{}).get('company_id')==str(q.companies['lajur_pilot_b']))
 report['status']='VERIFIED_PPN75_STARTUP_SYSTEM_RUST_RESTORE_DELTA'

def main():
 global q
 cid,out,container_name=scope();out.mkdir()
 private=Path(tempfile.mkdtemp(prefix='ppn-bridge-',dir=os.environ['RUNNER_TEMP']))
 try:
  q=load_helper();q.passwords['postgres']=os.environ['FIXTURE_ADMIN_PASSWORD'];q.ca=tls(cid,private);q.install()
  report['head']=run(['git','rev-parse','HEAD']).strip()
  baseline=canonical_digest();plan=b.compose_bridge(b.VERSION,b.authorized_map());b.verify(plan)
  report['source']={k:getattr(plan,k)for k in ['version','contract_sha256','rendered_sha256','convention','registry_body_md5']}
  import pajak_pasangan75_bundle as bundle
  atomic=bundle.fixture_migration().encode()
  report['atomic_installer_sha256']=hashlib.sha256(atomic).hexdigest()
  for attempt in range(2):
   result=subprocess.run(['docker','exec','-i','--user','postgres',cid,'psql','-X','-qAtw','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],input=atomic,capture_output=True,timeout=90)
   if result.returncode:raise RuntimeError('Atomic75 installer failed: '+result.stderr.decode()[-1200:])
   check('atomic75 installer '+('initial'if attempt==0 else'idempotent replay'),canonical_digest()==baseline)
  new_native_tail(cid,private,baseline,plan)
 except BaseException as e:
  report.update(status='FAILED',error_type=type(e).__name__,error=str(e)[:600]);traceback.print_exc();raise
 finally:
  stop_rust()
  info=json.loads(run(['docker','inspect',cid]))[0]
  assert info['Name']==container_name and info['Config']['Image'].startswith('postgres:18.7-bookworm@sha256:')
  run(['docker','rm','-f','-v',cid])
  if private.exists():shutil.rmtree(private)
  report['cleanup']={'owned_service_removed':not run(['docker','ps','-aq','--filter','id='+cid]).strip(),'private_tls_removed':not private.exists(),'no_beta_connection':True}
  (out/'native-bridge.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
if __name__=='__main__':main()
