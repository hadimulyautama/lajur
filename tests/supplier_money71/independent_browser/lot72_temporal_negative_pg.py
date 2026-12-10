"""Bounded public72 negative deltas, genuineA, every call always ROLLBACK."""
import copy,json,subprocess,uuid
from datetime import date,timedelta
from pathlib import Path
from lot72_client import Client
from native_client import ROOT,DOCKER,literal
from physical72_source import assembled
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'LOT72-INDEPENDENT-TEMPORAL-NEGATIVE-PG.json';assert not out.exists(),'No retry: reconcile saved receipt'
c=Client();pin='9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741';assert c.identity['module']==pin==assembled()[1][1]
prior=json.loads((F/'LOT72-INDEPENDENT-OLD-NEW-LOCK-RESUME-PG.json').read_text());assert prior['status'].startswith('PASS_RESUMED')
g=prior['groups']['old_first_new'];lot=next(x for x in c.read_lot('lots',warehouse_id=g['warehouse'],product_id=g['raw'])['items']if x['origin']['document_id']==g['purchase']);assert lot['available_quantity_base']=='3'
def image():return c.metadata_batch([('facts',"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY x.id),'[]')::text)FROM lajur.jurnal x),'line_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'asset_digest',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.aset_register x))")])['facts']
s=dict(status='STARTED_PUBLIC72_NEGATIVE_ALWAYS_ROLLBACK',module=pin,database=c.manifest['database'],intents=[],results={},closed_actual='NOT_VERIFIED_NO_PUBLIC_PERIOD_CLOSE_WRITER',private_calls=False,commits=0)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
s['before']=image();assert s['before']['journals']==78;save()
base=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=g['warehouse'],date=c.identity['today'],manufactured_product_id=g['product'],formula_revision=1,reference='QA temporal negative rollback only',output=dict(quantity='0.67',unit='kg'),materials=[dict(product_id=g['raw'],unit='kg',quantity='1',lots=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base='1')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
s['base_preview_readonly']=c.lot_command('preview',base);base['fingerprint']=s['base_preview_readonly']['fingerprint'];s['source_lot']=lot;cases={}
for name in('future_wib','date_before_lot','forged_allocation_quantity','lot_warehouse_mismatch'):
 b=copy.deepcopy(base)
 for k in('request_id','event_id','document_id'):b[k]=str(uuid.uuid4())
 if name=='future_wib':b['input']['date']=(date.fromisoformat(c.identity['today'])+timedelta(days=1)).isoformat()
 if name=='date_before_lot':b['input']['date']=(date.fromisoformat(lot['origin']['document_date'])-timedelta(days=1)).isoformat()
 if name=='forged_allocation_quantity':b['input']['materials'][0]['lots'][0]['quantity_base']='0.5'
 if name=='lot_warehouse_mismatch':b['input']['warehouse_id']=prior['groups']['new_first_new']['warehouse']
 cases[name]=b
 for operation in('preview','apply'):s['intents'].append(dict(case=name,operation=operation,state='SAVED_BEFORE_SINGLE_CALL_ALWAYS_ROLLBACK',command=copy.deepcopy(b)))
s['cases']=cases;save()
child=r'''import json,sys,time
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);auth=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text());role='lajur_pilot_a';r={'results':[],'all_connections_closed':False,'commits':0};c=None
try:
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True,application_name='qa72-negative-always-rollback',options='-c statement_timeout=5000 -c lock_timeout=4000')
 assert c.execute('SELECT current_database(),session_user,current_user,lajur.registri_lot_fisik72(),k.perusahaan_id::text FROM lajur.konteks()k').fetchone()==(p['database'],role,role,p['module'],p['company'])and c.pgconn.ssl_in_use
 for name,b in p['cases'].items():
  for op,fn in(('preview','pratinjau_konversi_lot72'),('apply','simpan_konversi_lot72')):
   entry={'case':name,'operation':op,'started':time.time()};r['results'].append(entry)
   try:
    c.execute('BEGIN');ack=c.execute('SELECT lajur.'+fn+'(%s)',(Jsonb(b),)).fetchone()[0];c.execute('SET CONSTRAINTS ALL IMMEDIATE');entry.update(state='UNEXPECTED_ACK_ROLLBACK_REQUIRED',ack=ack)
   except BaseException as e:entry.update(state='REJECTED_OBSERVED',sqlstate=getattr(e,'sqlstate',None),error=str(e)[:2200])
   finally:
    c.execute('ROLLBACK');entry.update(rollback_confirmed=c.info.transaction_status==psycopg.pq.TransactionStatus.IDLE,ended=time.time())
except BaseException as e:r.update(error=str(e)[:1800],error_type=type(e).__name__)
finally:
 if c is not None:c.close()
 r['all_connections_closed']=c is None or bool(c.closed);print(json.dumps(r,default=str))
'''
payload=dict(database=c.manifest['database'],module=pin,company=c.identity['company'],cases=cases)
proc=subprocess.run(DOCKER+['exec','-i',c.manifest['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload).encode(),capture_output=True,timeout=45)
if proc.returncode or not proc.stdout:
 s.update(status='STOP_UNKNOWN_NO_RETRY',error=proc.stderr.decode()[-1800:]);save();raise RuntimeError('Unknown child outcome; no retry')
r=json.loads(proc.stdout);s['results']['child']=r;s['after']=image();s['results']['request_status']={};save()
for name,b in cases.items():
 try:s['results']['request_status'][name]=dict(found=True,ack=c.read_lot('request',id=b['request_id']))
 except RuntimeError as e:
  if 'no_data_found'in str(e)or'query returned no rows'in str(e):s['results']['request_status'][name]=dict(found=False)
  else:raise
 save()
assert not r.get('error')and r['all_connections_closed']and s['after']==s['before']
assert len(r['results'])==8 and all(x['state']=='REJECTED_OBSERVED'and x['rollback_confirmed']and x['sqlstate']in('22023','P0002','P0003','42501')for x in r['results'])
assert all(not x['found']for x in s['results']['request_status'].values())
s.update(status='PASS_PUBLIC72_TEMPORAL_AND_ALLOCATION_NEGATIVES_ROLLED_BACK',slot_released=True,limitations=['Not HTTP/browser','lot_warehouse_mismatch uses another warehouse of SAME company, not a new cross-tenant test','Actual closed-period remains unverified; no period write/public close writer','All preview/apply attempts individually rolled back, no COMMIT']);save();print(json.dumps(dict(status=s['status'],journals=s['after']['journals'],negative_calls=8,all_connections_closed=r['all_connections_closed'])))
