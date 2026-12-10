"""PREPARED ONLY: bounded genuine-role public old30/new72 transactions. Root review required."""
import json,sys,time,threading
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);assert p['database']=='lajur_lot72_3a1cf21d19ea145f';assert set(p['queries'])=={'a','b'};assert all(q.startswith(('SELECT to_jsonb(lajur.simpan_konversi30(','SELECT to_jsonb(lajur.simpan_konversi_lot72('))for q in p['queries'].values());auth=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text());role='lajur_pilot_a';t0=time.monotonic()
r={'database':p['database'],'results':{},'observations':[],'begin_elapsed':0,'all_connections_closed':False,'hold_seconds':0.4}
def connection(name,readonly=False):
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True,application_name=name,options='-c statement_timeout=5000 -c lock_timeout=4000'+(' -c default_transaction_read_only=on'if readonly else''))
 x=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert x==(p['database'],role,role,p['company'])and c.pgconn.ssl_in_use
 return c
ca=cb=observer=None;ready=threading.Event();threads=[]
try:
 ca=connection('qa72-old-new-a');cb=connection('qa72-old-new-b');observer=connection('qa72-old-new-observer-ro',True);assert time.monotonic()-t0<3,'Slow preflight; no test transactions started'
 pids={'a':ca.info.backend_pid,'b':cb.info.backend_pid};r['pids']=pids
 key=observer.execute("SELECT hashtextextended('lajur/lot72/company/'||%s,72)",(p['company'],)).fetchone()[0];r['auxiliary_lock']={'signed_key':key,'classid':(key>>32)&4294967295,'objid':key&4294967295,'objsubid':1}
 def run(name,c,command,hold=False):
  event={'state':'BEFORE_BEGIN','start':time.monotonic()-t0};r['results'][name]=event
  try:
   c.execute('BEGIN');ack=c.execute(p['queries'][name]).fetchone()[0];c.execute('SET CONSTRAINTS ALL IMMEDIATE');event.update(state='PROVISIONAL_ACK_CONSTRAINTS_PASS',ack=ack)
   if hold:ready.set();c.execute('SELECT pg_sleep(0.4)')
   c.execute('COMMIT');event.update(state='COMMIT_OBSERVED',end=time.monotonic()-t0)
  except BaseException as e:
   event.update(state='ERROR_NO_RETRY',sqlstate=getattr(e,'sqlstate',None),error=str(e)[:2000],end=time.monotonic()-t0)
   try:c.execute('ROLLBACK');event['rollback_confirmed']=c.info.transaction_status==psycopg.pq.TransactionStatus.IDLE
   except Exception as e2:event['rollback_error']=str(e2)[:700]
   if name=='a':ready.set()
 ta=threading.Thread(target=run,args=('a',ca,p['commands'][0],True));ta.start();threads.append(ta);assert ready.wait(5),'A did not reach hold; no B write launched'
 assert r['results']['a'].get('ack'),'A failed; no B write launched'
 tb=threading.Thread(target=run,args=('b',cb,p['commands'][1],False));tb.start();threads.append(tb)
 while any(t.is_alive()for t in threads)and time.monotonic()-t0<9.5:
  rows=observer.execute('SELECT pid,state,wait_event_type,wait_event,pg_blocking_pids(pid)FROM pg_stat_activity WHERE pid=ANY(%s)',([pids['a'],pids['b']],)).fetchall()
  obs={'elapsed':time.monotonic()-t0,'activity':[dict(pid=x[0],state=x[1],wait_event_type=x[2],wait_event=x[3],blockers=x[4])for x in rows]}
  if any(x[4]for x in rows):
   obs['locks']=[dict(pid=x[0],locktype=x[1],mode=x[2],granted=x[3],relation=x[4],transactionid=str(x[5])if x[5]is not None else None,classid=x[6],objid=x[7],objsubid=x[8])for x in observer.execute('SELECT pid,locktype,mode,granted,relation,transactionid,classid,objid,objsubid FROM pg_locks WHERE pid=ANY(%s)',([pids['a'],pids['b']],)).fetchall()]
  r['observations'].append(obs);time.sleep(0.02)
 for t in threads:t.join(max(0,9.7-(time.monotonic()-t0)))
 assert not any(t.is_alive()for t in threads),'Bounded case exceeded; no retry'
 r['duration_seconds']=time.monotonic()-t0;assert r['duration_seconds']<10
except BaseException as e:r['error_type']=type(e).__name__;r['error']=str(e)[:1600]
finally:
 for c in(ca,cb,observer):
  if c is not None:c.close()
 for t in threads:t.join(0.2)
 r['auxiliary_wait_samples']=sum(1 for o in r['observations']if any(x['pid']==r.get('pids',{}).get('b')and not x['granted']and x['locktype']=='advisory'and all(x[k]==r['auxiliary_lock'][k]for k in('classid','objid','objsubid'))for x in o.get('locks',[])))
 r['all_connections_closed']=all(c is None or c.closed for c in(ca,cb,observer));print(json.dumps(r,default=str))
