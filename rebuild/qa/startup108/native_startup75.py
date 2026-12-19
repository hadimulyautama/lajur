"""New startup75 driver delta on one owned no-network PG18.7 fixture.
Only fixture setup is adapted to local admin peer auth; maintenance/driver are real.
No native ownership15 rerun, no old business/System/Rust suite rerun.
"""
import hashlib,importlib,json,os,secrets,shutil,sys,tempfile,time
from datetime import date
from pathlib import Path
from uuid import uuid4
sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild']
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from app import startup75 as driver,migration_ownership_core as core
checks=[]
def check(name,ok,**data):
 assert ok,name
 checks.append(dict(name=name,status='PASS',**data))
def admin():return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True,connect_timeout=3)
def seed():
 from app.pasang_pilot import install
 from migrasi_penjualan_utuh import APPROVED_ENTRY_ACL
 from purchasing69_source import predecessor
 migrations=Path('/qa108/src/rebuild/migrations')
 roles=['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b','web_login_a','web_login_b']
 auth=dict(zip(roles,[secrets.token_urlsafe(36)for _ in roles]));
 with admin()as c:
  core.physical(c) # genuine local admin socket, unchanged source guard
  install(c,[auth[r]for r in roles],*[(migrations/n).read_bytes()for n in ['0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql']],local_socket=True)
  c.execute('CREATE ROLE lajur_automation_executor NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
  with c.transaction():
   c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('CREATE TABLE lajur.migrasi_modul(versi text PRIMARY KEY,sha256 text NOT NULL)')
  paths,rows=predecessor()
  for p,row in zip(paths,rows,strict=True):
   assert hashlib.sha256(p.read_bytes()).hexdigest()==row[1]
   with c.transaction():
    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(p.read_text());c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',row)
    if row[0].startswith('0056_'):
     for statement in APPROVED_ENTRY_ACL:c.execute(statement)
  for name in ['purchasing69_source','purchasing70_source','purchasing71_source','physical72_source','payment_correction73_source','financial74_source']:
   m=importlib.import_module(name);raw,marker,_,before=m.assembled(purpose='fixture')if name=='financial74_source'else m.assembled()
   assert c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()==[tuple(x)for x in before]
   with c.transaction():
    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(raw);c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',marker)
 from provision_eksekutor_perusahaan import provision
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  with admin()as c:
   c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
   actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
   c.execute('SELECT lajur.siapkan_akun_awal()')
   today=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()[0]
   d=uuid4();amount=1000 if role.endswith('_a')else 2000
   c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(d,company,actor,'startup75 synthetic',Jsonb([dict(akun='1110',debit=amount,kredit=0),dict(akun='3100',debit=0,kredit=amount)])))
   c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(d,today,uuid4()))
  with admin()as c:
   secret=secrets.token_urlsafe(40);binding=provision(c,company,secret,enable=True);auth[binding['role']]=secret
 with admin()as c:
  check('canonical74 seeded with real posted journals and System identities for two tenants',c.execute('SELECT count(DISTINCT perusahaan_id),count(*)FROM lajur.jurnal').fetchone()==(2,2)and c.execute('SELECT count(*)FROM lajur.eksekutor_perusahaan41').fetchone()==(2,))
 return auth
def main():
 assert os.environ.get('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.environ.get('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 candidate=os.environ['CANDIDATE_SHA'];assert len(candidate)==40
 started=time.monotonic();temp=tempfile.TemporaryDirectory(prefix='startup75-native-');root=Path(temp.name);root.chmod(0o700)
 core.GLOBAL_OWNER=root/'owner.json';state_root=root/'receipts';artifact=Path('/app/approved75');report={'status':'RUNNING','checks':checks,'full_ci':False,'beta_changed':False,'scope':'startup75 driver and compatible reader, not yet pg-start activation'}
 try:
  seed();m,raw=driver.load_artifact(artifact)
  with admin()as c:check('source full closed guard valid before driver',driver.state(c,m)=='SOURCE')
  op=str(uuid4());result=driver.execute75(core,artifact,state_root,op,candidate)
  check('actual driver commits immutable75 through local psql',result==dict(status='COMMITTED_VERIFIED',sql_invoked=True))
  with admin()as c:
   check('target full catalogue valid and one marker only',driver.state(c,m)=='TARGET'and c.execute("SELECT count(*)FROM lajur.migrasi_modul WHERE versi='0075_ppn_pasangan'").fetchone()==(1,))
   check('posted journals and balance preserved for both companies',c.execute('SELECT count(DISTINCT perusahaan_id),count(*)FROM lajur.jurnal').fetchone()==(2,2)and c.execute('SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal').fetchone()==(0,))
  result=driver.execute75(core,artifact,state_root,op,candidate)
  check('repeat verifies target without invoking SQL',result==dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False))
  # Reconstruct only owned fixture crash receipts on the already committed real target.
  # This proves reconciliation uses actual PG state, not a fake SQL or transport.
  lost=str(uuid4());out=state_root/lost;out.mkdir(mode=0o700)
  shutil.copyfile(state_root/op/'before.json',out/'before.json')
  core.record(out/'intent.json',dict(operation=lost,candidate=candidate,sql_sha256=driver.SQL_SHA))
  own=dict(kind='approved75_no_freeze',operation=lost,candidate=candidate,sql_sha256=driver.SQL_SHA,prior='NO_READONLY_CHANGE',physical=list(core.PHYSICAL),out=str(out.resolve()))
  core.record(core.GLOBAL_OWNER,own)
  result=driver.execute75(core,artifact,state_root,lost,candidate)
  check('lost ACK state reconciles without SQL replay or journal duplicate',result==dict(status='COMMITTED_RECONCILED_NO_REPLAY',sql_invoked=False)and not core.GLOBAL_OWNER.exists())
  foreign=str(uuid4());out=state_root/foreign;out.mkdir(mode=0o700);claim=dict(operation=foreign,prior=[],physical=list(core.PHYSICAL),out=str(out.resolve()),status='PREPARED');core.record(core.GLOBAL_OWNER,claim)
  inode=core.GLOBAL_OWNER.stat().st_ino;before=core.GLOBAL_OWNER.read_bytes()
  try:driver.execute75(core,artifact,state_root,str(uuid4()),candidate)
  except driver.StartupHeld:pass
  else:raise AssertionError('Foreign maintenance accepted')
  check('actual adapter holds on foreign durable owner',core.GLOBAL_OWNER.stat().st_ino==inode and core.GLOBAL_OWNER.read_bytes()==before)
  core._release_claim(out,claim) # only the explicitly owned fixture setup claim
  with admin()as c:c.execute('ALTER DATABASE postgres SET default_transaction_read_only=on')
  try:driver.execute75(core,artifact,state_root,str(uuid4()),candidate)
  except driver.StartupHeld:pass
  else:raise AssertionError('Readonly override accepted')
  with core.connect(override=True)as c:
   check('actual adapter leaves readonly override intact',core.database_overrides(c)==[('default_transaction_read_only=on',)])
   c.execute('ALTER DATABASE postgres RESET default_transaction_read_only') # fixture teardown only
  from app import financial_startup74,pajak_pasangan_startup
  saved=os.environ.get('LAJUR_PPN_PASANGAN_ENABLED');os.environ['LAJUR_PPN_PASANGAN_ENABLED']='0'
  try:
   with admin()as c:
    c.execute('SET SESSION AUTHORIZATION lajur_pilot_identity')
    check('real minimum reader accepts75 with editor disabled',financial_startup74.ready(c)and pajak_pasangan_startup.schema_enabled())
  finally:
   if saved is None:os.environ.pop('LAJUR_PPN_PASANGAN_ENABLED',None)
   else:os.environ['LAJUR_PPN_PASANGAN_ENABLED']=saved
  with admin()as c:
   check('final state has no lease readonly owner or prepared transaction',not core.GLOBAL_OWNER.exists()and core.database_overrides(c)==[]and c.execute("SELECT count(*)FROM pg_locks WHERE locktype='advisory'AND mode='ExclusiveLock'AND granted").fetchone()==(0,)and c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,))
  report['status']='VERIFIED_NATIVE_STARTUP75_DRIVER_DELTA'
 except BaseException as e:
  report.update(status='FAILED',error_type=type(e).__name__);raise
 finally:
  temp.cleanup();report['local_cleanup']=not root.exists();report['elapsed_ms']=round((time.monotonic()-started)*1000,2)
  print(json.dumps(report,sort_keys=True),flush=True)
if __name__=='__main__':main()
