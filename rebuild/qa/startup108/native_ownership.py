"""Native maintenance ownership delta on an Actions-owned PG18.7 socket.
No hosted mode, no migrator, no monkeypatch of SQL/connect/physical/lease.
Only GLOBAL_OWNER's filesystem namespace is changed to this fixture's directory.
"""
import argparse,hashlib,importlib.util,json,os,shutil,sys,tempfile,time
from pathlib import Path
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
KEYS=(714602983774,714602983772,714602983771)
checks=[]
def check(name,ok,**facts):
 if not ok:raise AssertionError(name)
 checks.append(dict(name=name,status='PASS',**facts))
def raises(fn,kind):
 try:fn()
 except kind:return True
 return False
def metadata(c):
 return c.execute("SELECT unnest(setconfig)FROM pg_db_role_setting WHERE setdatabase=(SELECT oid FROM pg_database WHERE datname='postgres')AND setrole=0 ORDER BY1".replace('ORDER BY1','ORDER BY 1')).fetchall()
def owner(core,out,operation):
 return dict(operation=operation,prior=[],physical=list(core.PHYSICAL),out=str(out.resolve()),status='PREPARED')
def claim(core,out,operation):
 out.mkdir(mode=0o700);own=owner(core,out,operation)
 core.record(core.GLOBAL_OWNER,own);core.record(out/'freeze-prepared.json',own)
 return own
def file_state(path):return(path.stat().st_ino,path.read_bytes())
def main():
 assert os.environ.get('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'
 assert os.environ.get('GITHUB_RUN_ID','').isdigit()
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 assert os.geteuid()!=0,'Run as the fixture PostgreSQL OS owner, never root'
 parser=argparse.ArgumentParser();parser.add_argument('--core',type=Path,required=True);args=parser.parse_args()
 raw=args.core.read_bytes();assert hashlib.sha256(raw).hexdigest()==CORE_SHA
 spec=importlib.util.spec_from_file_location('frozen_native_maintenance',args.core)
 core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
 temp=tempfile.TemporaryDirectory(prefix='lajur-native108-');root=Path(temp.name);root.chmod(0o700)
 core.GLOBAL_OWNER=root/'owner.json'
 c1=c2=None;started=time.monotonic();pid1=pid2=None
 report=dict(status='RUNNING',scope='native ownership/cleanup only, not migration or full startup',core_sha256=CORE_SHA,checks=checks,full_ci=False,beta_changed=False)
 try:
  c1=core.connect();c2=core.connect();core.physical(c1);core.physical(c2)
  pid1=c1.execute('SELECT pg_backend_pid()').fetchone()[0];pid2=c2.execute('SELECT pg_backend_pid()').fetchone()[0]
  check('two genuine connections meet unchanged physical guard',pid1!=pid2,distinct_pids=True)
  assert metadata(c1)==[] and c1.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,)
  c1.execute('CREATE SCHEMA qa_startup108')
  c1.execute('CREATE TABLE qa_startup108.facts(company int PRIMARY KEY,debit numeric,credit numeric)')
  c1.execute('INSERT INTO qa_startup108.facts VALUES(1,100,100),(2,200,200)')
  baseline=c1.execute('SELECT * FROM qa_startup108.facts ORDER BY company').fetchall()
  core.acquire_mutex(c1,time.monotonic()+2)
  c1.execute('BEGIN ISOLATION LEVEL READ COMMITTED')
  for key in KEYS[1:]:c1.execute('SELECT pg_advisory_xact_lock(%s)',(key,))
  held=c1.execute("SELECT count(*)FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND mode='ExclusiveLock'AND granted AND objsubid=1").fetchone()[0]
  check('real lock order774 then772 then771 held by same connection',held==3 and core.mutex_owned(c1))
  waited=time.monotonic();blocked=raises(lambda:core.acquire_mutex(c2,time.monotonic()+.25),core.MaintenanceStopped)
  check('second connection cannot enter held maintenance lease',blocked and not core.mutex_owned(c2),wait_ms=round((time.monotonic()-waited)*1000,2))
  c1.execute('COMMIT')
  outa=root/'A';claim(core,outa,'A');before=file_state(core.GLOBAL_OWNER)
  c1.execute('ALTER DATABASE postgres SET default_transaction_read_only=on')
  c1.close();c1=None
  core.acquire_mutex(c2,time.monotonic()+2)
  check('disconnect releases PG lease but durable claim survives',core.mutex_owned(c2)and file_state(core.GLOBAL_OWNER)==before and c2.execute("SELECT count(*)FROM pg_locks WHERE pid=%s AND locktype='advisory'",(pid1,)).fetchone()==(0,))
  outb=root/'B';outb.mkdir(mode=0o700)
  foreign=core._unfreeze_locked(c2,outb,'B')
  check('foreign cleanup cannot take over persistent claim',foreign['status']=='FOREIGN_MAINTENANCE_NO_MUTATION'and file_state(core.GLOBAL_OWNER)==before and metadata(c2)==[('default_transaction_read_only=on',)])
  assert raises(lambda:core.record(core.GLOBAL_OWNER,owner(core,outb,'B')),FileExistsError)
  check('new claim cannot replace abandoned durable owner',file_state(core.GLOBAL_OWNER)==before)
  result=core._unfreeze_locked(c2,outa,'A')
  check('matching owner cleanup resets only its actual readonly override',result['status']=='UNFROZEN'and metadata(c2)==[]and not core.GLOBAL_OWNER.exists()and(outa/'ownership-released.json').stat().st_ino==before[0])
  repeat=core._unfreeze_locked(c2,outa,'A')
  check('matching cleanup replay performs safe no-op',repeat['status']=='OWN_FREEZE_ALREADY_RELEASED_NO_MUTATION'and metadata(c2)==[])
  # A late rescue cannot change an owner that acquired its own state later.
  ownb=owner(core,outb,'B');core.record(core.GLOBAL_OWNER,ownb);core.record(outb/'freeze-prepared.json',ownb)
  c2.execute('ALTER DATABASE postgres SET default_transaction_read_only=on');beforeb=file_state(core.GLOBAL_OWNER)
  stale=core._unfreeze_locked(c2,outa,'A')
  check('stale cleanupA leaves ownerB inode and readonly unchanged',stale['status']=='FOREIGN_MAINTENANCE_NO_MUTATION'and file_state(core.GLOBAL_OWNER)==beforeb and metadata(c2)==[('default_transaction_read_only=on',)])
  wrong=core._unfreeze_locked(c2,outa,'B')
  check('same token with wrong receipt directory rejected',wrong['status']=='FOREIGN_MAINTENANCE_NO_MUTATION'and file_state(core.GLOBAL_OWNER)==beforeb)
  assert core._unfreeze_locked(c2,outb,'B')['status']=='UNFROZEN'
  missing=root/'C';missing.mkdir();core.record(missing/'freeze-prepared.json',owner(core,missing,'C'))
  check('missing claim with prepared receipt remains HOLD',raises(lambda:core._unfreeze_locked(c2,missing,'C'),core.MaintenanceStopped)and metadata(c2)==[])
  outd=root/'D';claim(core,outd,'D');befored=file_state(core.GLOBAL_OWNER)
  c2.execute('ALTER DATABASE postgres SET default_transaction_read_only=off')
  check('unexpected override preserved and cleanup stopped',raises(lambda:core._unfreeze_locked(c2,outd,'D'),core.MaintenanceStopped)and metadata(c2)==[('default_transaction_read_only=off',)]and file_state(core.GLOBAL_OWNER)==befored)
  # Explicit teardown of fixture setup, not a recovery behavior in production.
  c2.execute('ALTER DATABASE postgres RESET default_transaction_read_only')
  assert core._unfreeze_locked(c2,outd,'D')['status']=='UNFROZEN'
  c2.close();c2=None;c1=core.connect()
  check('cleanup without actual lease rejected before mutation',raises(lambda:core._unfreeze_locked(c1,outa,'A'),core.MaintenanceStopped)and metadata(c1)==[])
  check('both company sentinel facts remain balanced and identical',c1.execute('SELECT *FROM qa_startup108.facts ORDER BY company').fetchall()==baseline)
  check('fresh connection sees no overrides leases or prepared transactions',c1.execute('SHOW transaction_read_only').fetchone()==('off',)and metadata(c1)==[]and c1.execute("SELECT count(*)FROM pg_locks WHERE pid IN(%s,%s)AND locktype='advisory'",(pid1,pid2)).fetchone()==(0,)and c1.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,))
  c1.execute('DROP SCHEMA qa_startup108 CASCADE')
  report['status']='VERIFIED_NATIVE_OWNERSHIP108_DELTA'
 except BaseException as exc:
  report.update(status='FAILED',error_type=type(exc).__name__);raise
 finally:
  for c in(c1,c2):
   if c is not None:c.close()
  temp.cleanup();report['local_cleanup']=not root.exists();report['elapsed_ms']=round((time.monotonic()-started)*1000,2)
  raw=json.dumps(report,ensure_ascii=False,sort_keys=True);assert len(raw.encode())<=65536
  print(raw,flush=True)
if __name__=='__main__':main()
