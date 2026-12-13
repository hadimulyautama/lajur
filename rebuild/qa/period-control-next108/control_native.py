"""Private close/reopen component risk delta, not a sealed application release."""
import ast,hashlib,importlib.util,json,os,sys,tempfile,time
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[3]
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import startup75 as driver,migration_ownership_core as core
 import period_control_source
 checks=[]
 def check(name,ok,**facts):
  if not ok:raise AssertionError(name)
  checks.append(dict(name=name,status='PASS',**facts))
 def connection(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)))
  c.execute("SET statement_timeout='8000ms'; SET lock_timeout='3000ms'")
  return c
 def execute_as(role,query,params=()):
  with connection(role)as c:
   cur=c.execute(query,params)
   return cur.fetchall()if cur.description else[]
 def post_as(role,d,day):
  with connection(role)as c:return post(c,d,day)
 def read(role,kind,filter):
  with connection(role)as c:return c.execute('SELECT lajur.baca_kontrol_periode_buku(%s,%s)',(kind,Jsonb(filter))).fetchone()[0]
 def apply(p,role='lajur_pilot_a'):
  with connection(role)as c:return c.execute('SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(p),)).fetchone()[0]
 def rejected(fn,states,contains=None):
  try:fn()
  except psycopg.Error as e:
   return e.sqlstate in states and(contains is None or contains in str(e).lower())
  return False
 def state(period,role='lajur_pilot_a'):return read(role,'state',dict(period_id=str(period)))
 def cmd(period,company,action,revision,closed=None,key=None):
  p=dict(company_id=str(company),period_id=str(period),request_id=str(key or uuid4()),action=action,expected_revision=revision,reason='Synthetic period control risk QA')
  if closed is not None:p['closed_event_id']=closed
  return p
 def count_events(period):
  with setup.admin()as c:return c.execute('SELECT count(*)FROM lajur.peristiwa_periode_buku WHERE periode_id=%s',(period,)).fetchone()[0]
 def facts():
  with setup.admin()as c:return c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal),(SELECT sum(debit)FROM lajur.baris_jurnal),(SELECT sum(kredit)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
 def draft(role,company,amount=5):
  with connection(role)as c:
   actor=c.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0];d=uuid4()
   c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(d,company,actor,'period control synthetic',Jsonb([dict(akun='1110',debit=amount,kredit=0),dict(akun='3100',debit=0,kredit=amount)])))
   return d
 def post(c,d,day,key=None):return c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(d,day,key or uuid4())).fetchone()[0]
 def wait_lock(pid):
  deadline=time.monotonic()+2
  while time.monotonic()<deadline:
   with setup.admin()as c:
    if c.execute("SELECT EXISTS(SELECT FROM pg_locks WHERE pid=%s AND locktype='advisory'AND NOT granted)",(pid,)).fetchone()[0]:return True
   time.sleep(.02)
  return False
 auth=setup.seed();del auth
 tmp=tempfile.TemporaryDirectory(prefix='period-control-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  with connection('lajur_pilot_a')as c:actor,ca=c.execute('SELECT *FROM lajur.konteks()').fetchone()
  with connection('lajur_pilot_b')as c:_,cb=c.execute('SELECT *FROM lajur.konteks()').fetchone()
  periods=[uuid4()for _ in range(7)];pa,pb,pc,pd,pe,p_legacy,p_other=periods
  with setup.admin()as c:
   for ident,start,end,opened in[(pa,'2025-01-01','2025-01-31',True),(pb,'2025-02-01','2025-02-28',True),(pc,'2025-03-01','2025-03-31',True),(pd,'2025-04-01','2025-04-30',True),(pe,'2025-05-01','2025-05-31',True),(p_legacy,'2024-01-01','2024-12-31',False)]:
    c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,%s)',(ident,ca,start,end,opened))
   c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(p_other,cb,'2025-01-01','2025-01-31'))
   with c.transaction():
    c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(period_control_source.assembled())
    # New public component facades only; private helpers and DML remain denied.
    c.execute('GRANT EXECUTE ON FUNCTION lajur.baca_kontrol_periode_buku(text,jsonb),lajur.simpan_kontrol_periode_buku(jsonb)TO lajur_pilot_a,lajur_pilot_b')
  d=draft('lajur_pilot_a',ca,100)
  with connection('lajur_pilot_a')as c:post(c,d,'2025-01-10')
  before=facts();s0=state(pa);check('legacy open state is read-only revision0',s0['open']and s0['revision']==0 and count_events(pa)==0)
  p1=cmd(pa,ca,'close',0);closed=apply(p1);s1=closed['current'];eid=s1['closed_event_id']
  check('close atomically appends baseline and one transition',not s1['open']and s1['revision']==1 and count_events(pa)==2 and closed['receipt']['jurnal_id']is None)
  check('close preserves canonical ledger',facts()==before)
  replay=apply(p1);check('same close replay returns original receipt once',replay['replayed']and replay['receipt']['id']==closed['receipt']['id']and count_events(pa)==2)
  history=read('lajur_pilot_a','history',dict(period_id=str(pa),per_page=10,page=1));check('history is paged and baseline observer is honest',history['total']==2 and len(history['rows'])==2 and 'belum diketahui'in history['rows'][1]['alasan'])
  bad_d=draft('lajur_pilot_a',ca)
  check('canonical manual posting rejects locked date',rejected(lambda:post_as('lajur_pilot_a',bad_d,'2025-01-11'),('P0001','P0003'),'periode'))
  check('cross company close is denied',rejected(lambda:apply(cmd(pa,ca,'reopen',1,eid),'lajur_pilot_b'),('42501',)))
  check('private snapshot helper stays denied',rejected(lambda:execute_as('lajur_pilot_a','SELECT lajur._snapshot_kontrol_periode(%s,%s,%s,%s)',(ca,'2025-01-01','2025-01-31','2026-12-13')),('42501',)))
  p2=cmd(pa,ca,'reopen',1,eid);opened=apply(p2);check('reopen is linked and journal-free',opened['current']['open']and opened['current']['revision']==2 and opened['receipt']['tutup_asal_id']==eid and facts()==before)
  replay=apply(p1);check('old close replay cannot close again after reopen',replay['replayed']and replay['current']['open']and replay['current']['revision']==2 and replay['receipt']['id']==closed['receipt']['id'])
  check('stale revision cannot overwrite newer state',rejected(lambda:apply(cmd(pa,ca,'close',0)),('P0003',)))
  reclosed=apply(cmd(pa,ca,'close',2));replay=apply(p2);check('old reopen replay cannot reopen a reclosed period',replay['replayed']and not replay['current']['open']and replay['current']['revision']==3)
  later=apply(cmd(pb,ca,'close',0));check('earlier locked period cannot reopen before later lock',rejected(lambda:apply(cmd(pa,ca,'reopen',3,reclosed['current']['closed_event_id'])),('P0003',)))
  apply(cmd(pb,ca,'reopen',1,later['current']['closed_event_id']));apply(cmd(pa,ca,'reopen',3,reclosed['current']['closed_event_id']))
  check('ordered reopen succeeds without changing balances',state(pa)['open']and facts()==before)
  legacy=state(p_legacy);out=apply(cmd(p_legacy,ca,'reopen',0,legacy['closed_event_id']));check('legacy closed state gets observation not fabricated old closer',out['current']['open']and count_events(p_legacy)==2 and read('lajur_pilot_a','history',dict(period_id=str(p_legacy)))['rows'][1]['aksi']=='baseline')
  check('unknown force is rejected without audit mutation',rejected(lambda:apply({**cmd(pc,ca,'close',0),'force':True}),('22023',))and count_events(pc)==0)
  p_rollback=cmd(pd,ca,'close',0)
  with connection('lajur_pilot_a')as c:c.execute('BEGIN');c.execute('SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(p_rollback),));c.execute('ROLLBACK')
  check('rollback leaves no event or half-closed state',state(pd)['open']and count_events(pd)==0 and facts()==before)
  # Competing requests on the same expected revision produce exactly one change.
  def contender(p):
   try:return apply(p)
   except psycopg.Error as e:return e.sqlstate
  with ThreadPoolExecutor(max_workers=2)as pool:
   f1=pool.submit(contender,cmd(pc,ca,'close',0));f2=pool.submit(contender,cmd(pc,ca,'close',0));rr=[f1.result(),f2.result()]
  check('two concurrent closes produce one transition',sum(isinstance(x,dict)for x in rr)==1 and'P0003'in rr and count_events(pc)==2)
  # Posting commits first: close waits, then fingerprints the fresh committed ledger.
  d=draft('lajur_pilot_a',ca,7);p_close=cmd(pa,ca,'close',4)
  writer=connection('lajur_pilot_a');closer=connection('lajur_pilot_a');pid=closer.execute('SELECT pg_backend_pid()').fetchone()[0]
  try:
   writer.execute('BEGIN');post(writer,d,'2025-01-12')
   with ThreadPoolExecutor(max_workers=1)as pool:
    f=pool.submit(lambda:closer.execute('SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(p_close),)).fetchone()[0])
    waited=wait_lock(pid);writer.execute('COMMIT');out=f.result()
   fresh=read('lajur_pilot_a','preview',dict(period_id=str(pa)))
   check('close waits for posting and evaluates committed ledger',waited and out['receipt']['basis_sha256']==fresh['snapshot']['snapshot_fingerprint']and fresh['snapshot']['journal_count']==2)
  finally:writer.close();closer.close()
  # Close commits first: posting waits and is rejected on the original date.
  d=draft('lajur_pilot_a',ca,9);closer=connection('lajur_pilot_a');writer=connection('lajur_pilot_a');pid=writer.execute('SELECT pg_backend_pid()').fetchone()[0]
  try:
   closer.execute('BEGIN');closer.execute('SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(cmd(pd,ca,'close',0)),))
   def late_post():
    try:post(writer,d,'2025-04-10');return False
    except psycopg.Error as e:return e.sqlstate in('P0001','P0003')and'periode'in str(e).lower()
   with ThreadPoolExecutor(max_workers=1)as pool:
    f=pool.submit(late_post);waited=wait_lock(pid);closer.execute('COMMIT');denied=f.result()
   check('posting waits for close and cannot enter locked period',waited and denied)
  finally:writer.close();closer.close()
  check('runtime cannot directly update period or audit',rejected(lambda:execute_as('lajur_pilot_a','UPDATE lajur.periode SET terbuka=true WHERE id=%s',(pa,)),('42501',))and rejected(lambda:execute_as('lajur_pilot_a','DELETE FROM lajur.peristiwa_periode_buku'),('42501',)))
  with setup.admin()as c:
   try:c.execute('DELETE FROM lajur.peristiwa_periode_buku WHERE periode_id=%s',(pa,))
   except psycopg.Error as e:immutable=e.sqlstate=='P0001'
   else:immutable=False
  check('audit immutability also rejects administrative delete',immutable)
  # Role revocation wins the authority lock: waiting request revalidates afterward.
  admin=setup.admin();waiting=connection('lajur_pilot_a');pid=waiting.execute('SELECT pg_backend_pid()').fetchone()[0]
  try:
   admin.execute('BEGIN');admin.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(actor,))
   def waiting_close():
    try:waiting.execute('SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(cmd(pe,ca,'close',0)),));return False
    except psycopg.Error as e:return e.sqlstate=='42501'
   with ThreadPoolExecutor(max_workers=1)as pool:
    f=pool.submit(waiting_close);waited=wait_lock(pid);admin.execute('COMMIT');denied=f.result()
   check('authority revoked while waiting is rejected after lock',waited and denied and count_events(pe)==0)
   check('revoked actor cannot replay old receipt',rejected(lambda:apply(p1),('42501',)))
   check('other company retains read access and open period',state(p_other,'lajur_pilot_b')['open'])
  finally:
   admin.execute('UPDATE lajur.pengguna SET aktif=true WHERE id=%s',(actor,));admin.close();waiting.close()
  final=facts();check('only the one intended concurrent posting changes ledger',final==(before[0]+1,0,before[2]+7,before[3]+7))
  report=dict(status='VERIFIED_NATIVE_PERIOD_CONTROL_COMPONENT',checks=checks,count=len(checks),full_ci=False,beta_changed=False,
   scope='Unregistered private SQL component, genuine staff facades on owned schema75 fixture; not sealed app/Rust/HTTP/worker proof.',
   source_sha256=hashlib.sha256(period_control_source.assembled().encode()).hexdigest(),
   reused_range_run=49060878324,reused_oracle_count=26,
   limits=['No new migration marker or metadata seal.','Stock/payment/asset and System worker entrypoints require final shared fixture/native integration.','No active API/UI, lock/reopen release or ledger closing journal.'])
  print('PERIOD_RANGE_RESULT='+json.dumps(report,sort_keys=True),flush=True)
 except BaseException as exc:
  print('PERIOD_RANGE_FAILURE='+json.dumps({'type':type(exc).__name__,'sqlstate':getattr(exc,'sqlstate',None),'primary':getattr(getattr(exc,'diag',None),'message_primary',None),'position':getattr(getattr(exc,'diag',None),'statement_position',None),'last_check':checks[-1]['name']if checks else None,'assertion':str(exc)[:160]if isinstance(exc,AssertionError)else None}),flush=True);raise
 finally:tmp.cleanup()
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 else:
  assert not sys.argv[1:]
  from native_range import host
  host('control_native.py')
