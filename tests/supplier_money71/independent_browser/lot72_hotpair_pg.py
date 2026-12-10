"""Bounded two-genuine-session PG hot-pair proof; public72 only, no browser."""
import copy,json,subprocess,uuid,hashlib
from decimal import Decimal
from lot72_client import Client
from native_client import ROOT,DOCKER,literal
from physical72_source import assembled
F=ROOT/'docs/qa/paket-pemasok-lot71';OUT=F/'LOT72-INDEPENDENT-HOTPAIR-PG.json';assert not OUT.exists(),'Reconcile prior intents/ACKs; never rerun unknown writes'
c=Client();assert c.manifest['database']=='lajur_lot72_3a1cf21d19ea145f'and c.identity['module']=='6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698';assert assembled()[1][1]==c.identity['module']
seed=json.loads((F/'LOT72-ORACLE-CURRENT.json').read_text());g=seed['warehouse'];raw=seed['raw'];product=seed['ids']['product'];side='2037370a-ebca-45e7-aded-fb96eb24f0f3'
s=dict(status='PREPARING_GENUINE_PG_HOTPAIR',database=c.manifest['database'],module=c.manifest['module'],intents=[],results={},current=None,browser_started=False,other_database_access=False)
def save():OUT.write_text(json.dumps(s,indent=2)+'\n')
def step(name,fn,command=None):
 s['current']=name
 if command is not None:s['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',command=copy.deepcopy(command)))
 save();v=fn();s['results'][name]=v
 if command is not None:s['intents'][-1].update(state='ACK_OBSERVED',result=v)
 s['current']=None;save();return v

def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')::text)FROM lajur.jurnal z),'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.baris_jurnal z),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)z),'stock',(SELECT coalesce(jsonb_object_agg(k,v),'{}')FROM(SELECT gudang_id::text||':'||produk_id::text k,jsonb_build_object('quantity',sum(perubahan_jumlah)::text,'value',sum(perubahan_nilai)::text)v FROM lajur.peristiwa_stok GROUP BY gudang_id,produk_id)z),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(z)ORDER BY to_jsonb(z)::text),'[]')::text)FROM lajur.aset_register z));")
def normalized(stock):return {k:{n:str(Decimal(v[n]).normalize())for n in('quantity','value')}for k,v in stock.items()if Decimal(v['quantity'])or Decimal(v['value'])}
def status_of(command):
 try:return dict(found=True,ack=c.read_lot('request',id=command['request_id']))
 except RuntimeError as e:
  if 'query returned no rows'in str(e)or'no_data_found'in str(e):return dict(found=False,error=str(e)[-1200:])
  raise
save()
try:
 before=step('before',image);assert before['journals']==74
 lots=step('lots_before',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw));b=next(x for x in lots['items']if x['origin']['document_id']==seed['ids']['purchase_b']);assert Decimal(b['available_quantity_base'])==3
 formula=step('formula',lambda:c.read_lot('formula',id=product));assert formula['revision']==2
 commands=[]
 for name in('a','b'):
  body=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=g,date=c.identity['today'],manufactured_product_id=product,formula_revision=2,reference='QA independent hotpair '+name,output=dict(quantity='1',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='2',lots=[dict(lot_id=b['lot_id'],revision=b['revision'],quantity_base='2')])],process_costs=[],byproducts=[dict(product_id=side,unit='kg',quantity='0',book_value_minor='0')],book_allocation_basis='Hasil samping aktual nol eksplisit, uji sintetis',operational_allocation=None))
  preview=step('preview_'+name,lambda body=body:c.lot_command('preview',body));body['fingerprint']=preview['fingerprint'];commands.append(body)
 assert image()==before
 s['commands']=commands;s['current']='two_bounded_public_pg_transactions';s['intents']+=[dict(name='race_'+name,state='SAVED_BEFORE_ONE_PUBLIC_CALL',command=copy.deepcopy(body))for name,body in zip(('a','b'),commands)];save()
 child=r'''import json,sys,time,threading
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);auth=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text());role='lajur_pilot_a';t0=time.monotonic()
r={'database':p['database'],'results':{},'observations':[],'begin_elapsed':0,'all_connections_closed':False,'hold_seconds':0.4}
def connection(name,readonly=False):
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True,application_name=name,options='-c statement_timeout=5000 -c lock_timeout=4000'+(' -c default_transaction_read_only=on'if readonly else''))
 x=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert x==(p['database'],role,role,p['company'])and c.pgconn.ssl_in_use
 return c
ca=cb=observer=None;ready=threading.Event();threads=[]
try:
 ca=connection('qa72-hotpair-a');cb=connection('qa72-hotpair-b');observer=connection('qa72-hotpair-observer-ro',True);assert time.monotonic()-t0<3,'Slow preflight; no test transactions started'
 pids={'a':ca.info.backend_pid,'b':cb.info.backend_pid};r['pids']=pids
 def run(name,c,command,hold=False):
  event={'state':'BEFORE_BEGIN','start':time.monotonic()-t0};r['results'][name]=event
  try:
   c.execute('BEGIN');ack=c.execute('SELECT lajur.simpan_konversi_lot72(%s)',(Jsonb(command),)).fetchone()[0];c.execute('SET CONSTRAINTS ALL IMMEDIATE');event.update(state='PROVISIONAL_ACK_CONSTRAINTS_PASS',ack=ack)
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
 r['all_connections_closed']=all(c is None or c.closed for c in(ca,cb,observer));print(json.dumps(r,default=str))
'''
 payload=dict(database=c.manifest['database'],company=c.identity['company'],commands=commands)
 proc=subprocess.run(DOCKER+['exec','-i',c.manifest['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload).encode(),capture_output=True,timeout=12)
 s['results']['race_process_exit']=proc.returncode
 if proc.returncode or not proc.stdout:raise RuntimeError('Unknown PG runner outcome; inspect saved IDs, no retry: '+proc.stderr.decode()[-1500:])
 race=json.loads(proc.stdout);s['results']['race']=race;save()
 checks=[step('request_status_'+name,lambda body=body:status_of(body))for name,body in zip(('a','b'),commands)]
 assert not race.get('error')and race['all_connections_closed']
 assert race['results']['a']['state']=='COMMIT_OBSERVED'and race['results']['b']['sqlstate']in('P0003','22023')and race['results']['b'].get('rollback_confirmed')
 assert checks[0]['found']and checks[0]['ack']['event_id']==commands[0]['event_id']and not checks[1]['found']
 waits=[o for o in race['observations']if any(a['pid']==race['pids']['b']and race['pids']['a']in a['blockers']and a['wait_event_type']=='Lock'for a in o['activity'])];assert waits,'No blocking graph captured; do not claim observed contention'
 after=step('after_one_commit',image);remaining=step('lots_after_one_commit',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw));assert next(x for x in remaining['items']if x['lot_id']==b['lot_id'])['available_quantity_base']=='1'
 assert after['journals']==74 and after['gl']==before['gl']
 detail=step('winning_detail',lambda:c.read_lot('detail',id=commands[0]['document_id']));assert detail['actions']['delete']['allowed']
 delete=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=commands[0]['document_id'],revision=1,action='delete',reason='QA membalik hanya pemenang hot-pair sendiri',input=None,fingerprint=None)
 pd=step('preview_delete_winner',lambda:c.lot_command('preview',delete));delete['fingerprint']=pd['fingerprint'];step('delete_winner',lambda:c.lot_command('apply',delete),delete);step('delete_request_status',lambda:status_of(delete))
 final=step('final',image);final_lots=step('lots_final',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw));assert next(x for x in final_lots['items']if x['lot_id']==b['lot_id'])['available_quantity_base']=='3'
 assert final['journals']==before['journals']==74 and final['journal_digest']==before['journal_digest']and final['line_digest']==before['line_digest']and final['gl']==before['gl']and final['assets']==before['assets']and normalized(final['stock'])==normalized(before['stock'])
 assert assembled()[1][1]==c.identity['module']
 s.update(status='PASS_GENUINE_PG_HOTPAIR_ONE_COMMIT_ONE_STALE_WITH_LOCK_GRAPH',current=None,blocking_samples=len(waits),limits=['PostgreSQL public RPC proof, not HTTP/browser','Forced0.4second hold only on own transaction to observe real PG lock','Audit stock events remain; aggregate quantities/values and original74journals restored']);save();print(json.dumps(dict(status=s['status'],document=commands[0]['document_id'],journal_count=74,blocking_samples=len(waits),duration=race['duration_seconds'])))
except BaseException as e:
 s.update(status='STOP_HOTPAIR_RECONCILE_NO_RETRY',error_type=type(e).__name__,error=str(e)[:2500]);save()
 try:
  s['results']['readonly_after_error']=image()
  for index,body in enumerate(s.get('commands',[])):
   try:s['results']['request_after_error_'+str(index)]=status_of(body)
   except Exception as read_error:s['results']['status_read_error_'+str(index)]=str(read_error)[:1200]
  save()
 except Exception as read_error:s['readback_error']=str(read_error)[:1800];save()
 print(json.dumps(dict(status=s['status'],current=s['current'],error=s['error'])));raise
