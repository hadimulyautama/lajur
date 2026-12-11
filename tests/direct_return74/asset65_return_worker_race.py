"""Two actual blocked-session commit orders, public writers and genuine roles only."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());proof=json.loads((Q/'ASSET74-HISTORY-BACKUP-RESTORE.json').read_text());assert proof['status']=='PASS_ALL215_TABLES_SEQUENCES_CATALOGUE_EXACT_AND_ROLES_READY_AFTER_RESTORE';o=Q/'ASSET74-RETURN-WORKER-RACE-v4.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r"""from pathlib import Path
import sys,json,uuid,time,concurrent.futures
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74-final32'];import psycopg
from psycopg.types.json import Jsonb
from app import financial_startup74 as gate
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'asset65-return-worker-race-v4.json';assert not out.exists();h=json.loads((root/'history65-final32-input/ASSET74-HISTORY-SOURCE.json').read_text());a=json.loads((root/'auth.private.json').read_text());t=h['company_id'];normal=next(x for x in h['assets']if x['variant']=='normal');race=next(x for x in h['assets']if x['variant']=='race');system=h['principals']['b']['role'];r=json.load(sys.stdin);assert r['error_type']=='ActiveSqlTransaction'and'normal_after_two_months'in r['results'];r.update(status='RESUME_AFTER_FRESH_TRANSACTION_GUARD_REJECTION',prior_error=r.pop('error'));r.pop('error_type',None)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn(db='postgres',role='lajur_pilot_b',auto=True):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=db,user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=auto,connect_timeout=3)
def query(id=None,account=None):return dict(company_id=t,id=id,document_kind=None if account else'return',account_kind=account,selected=None,q='',page=1,per_page=20,as_of=None)
def prepare(db,unit,day,label):
 with conn(db)as c:
  assert gate.ready(c);source=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(unit['document_id'])))).fetchone()[0]
  assert source['kind']=='asset_invoice';line=next(x for x in source['items']if x['order_item_id']==unit['unit_id']);assert line['asset']['asset_id']==unit['asset_id']
  choices=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(query(account='vendor_credit_account')))).fetchone()[0];assert any(x['value']=='1400'for x in choices['items'])
  command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='return',action='create',source={k:source[k]for k in ['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='return',returned_on=day,vendor_credit_account='1400',gain_account='4900',credit_confirmed='sesuai_nilai_unit',reference='Retur aset pembanding '+label,items=[dict(order_item_id=line['order_item_id'],quantity='1')]))
  preview=c.execute('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0];command['fingerprint']=preview['fingerprint'];r['commands'][label]=command;r['results'][label+'_preview']=preview;save();return command

def observe(db):
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=db)as c:
  c.execute('SET TRANSACTION READ ONLY');result=dict(gl={x[0]:str(x[1])for x in c.execute('SELECT akun,sum(debit::numeric-kredit::numeric)FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun',(t,))},balanced=not bool(c.execute('SELECT FROM lajur.baris_jurnal GROUP BY perusahaan_id,jurnal_id HAVING sum(debit)<>sum(kredit)').fetchone()),returns=c.execute("SELECT count(*)FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,sumber_tagihan65,jenis)=(%s,%s,'return')",(t,normal['document_id'])).fetchone()[0])
  result['assets']={}
  for row in h['assets']:
   result['assets'][row['variant']]=dict(entries=c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat WHERE perusahaan_id=%s AND aset_id=%s',(t,row['asset_id'])).fetchone()[0],stops=c.execute("SELECT count(*)FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(%s,%s,'hentikan')",(t,row['asset_id'])).fetchone()[0])
  return result

def await_blocked(db,waiter,blocker):
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=db,autocommit=True)as c:
  end=time.monotonic()+5
  while time.monotonic()<end:
   row=c.execute('SELECT wait_event_type,wait_event,pg_blocking_pids(pid)FROM pg_stat_activity WHERE pid=%s',(waiter,)).fetchone()
   if row and row[0]=='Lock'and blocker in row[2]:return dict(waiter=waiter,blocker=blocker,wait_event_type=row[0],wait_event=row[1],blocking_pids=row[2])
   time.sleep(.04)
 raise AssertionError('No genuine blocking relationship observed')

def threaded_call(db,role,query,args,pidbox):
 with conn(db,role,False)as c:
  c.execute("SET LOCAL statement_timeout='12s';SET LOCAL lock_timeout='10s'");pidbox.append(c.info.backend_pid)
  try:v=c.execute(query,args).fetchone()[0];c.commit();return dict(status='ACK',result=v)
  except psycopg.Error as e:c.rollback();return dict(status='REJECTED',sqlstate=e.sqlstate,message=e.diag.message_primary)

def wait_pid(box):
 end=time.monotonic()+3
 while not box and time.monotonic()<end:time.sleep(.02)
 assert box;return box[0]

save()
try:
 assert observe('postgres')['returns']==1 and observe('lajur_return74_race_workerfirst')['returns']==0
 p=r['commands']['return_wins']
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');assert c.execute('SELECT count(*)FROM lajur.dokumen_penyelesaian69 WHERE perusahaan_id=%s AND id=%s',(t,p['document_id'])).fetchone()==(0,)
 with conn(auto=False)as first:
  first.execute("SET LOCAL statement_timeout='12s'")
  ack=first.execute('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(p),)).fetchone()[0];r['results']['return_wins_uncommitted']=ack;save();box=[];key=str(uuid.uuid4());r['worker_returnwins_key']=key;save()
  with concurrent.futures.ThreadPoolExecutor(max_workers=1)as pool:
   fut=pool.submit(threaded_call,'postgres',system,'SELECT lajur.jalankan_susut_aset62(%s,1,2,%s)',(race['asset_id'],key),box)
   r['results']['return_wins_blocking']=await_blocked('postgres',wait_pid(box),first.info.backend_pid);save();first.commit();r['results']['worker_after_return']=fut.result(timeout=15);save()
 assert r['results']['worker_after_return']['status']=='ACK'and r['results']['worker_after_return']['result']['jenis']=='dihentikan'
 after=observe('postgres');assert after['balanced']and after['returns']==2 and after['assets']['race']==dict(entries=1,stops=1)and after['assets']['normal']==dict(entries=2,stops=1)
 assert all(int(after['gl'].get(k,'0'))==v for k,v in {'1400':20000000000,'1700':0,'1790':0,'4900':-300000000,'6100':300000000,'2100':-20000000000}.items());r['after_return_wins']=after;save()
 db='lajur_return74_race_workerfirst';p=prepare(db,race,'2026-11-20','worker_wins')
 with conn(db,system,False)as first:
  first.execute("SET LOCAL statement_timeout='12s'")
  key=str(uuid.uuid4());r['worker_first_key']=key;save();ack=first.execute('SELECT lajur.jalankan_susut_aset62(%s,1,2,%s)',(race['asset_id'],key)).fetchone()[0];assert ack['jenis']=='berhasil';r['results']['worker_wins_uncommitted']=ack;save();box=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=1)as pool:
   fut=pool.submit(threaded_call,db,'lajur_pilot_b','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(p),),box)
   r['results']['worker_wins_blocking']=await_blocked(db,wait_pid(box),first.info.backend_pid);save();first.commit();r['results']['return_after_worker']=fut.result(timeout=15);save()
 assert r['results']['return_after_worker']['status']=='REJECTED'and r['results']['return_after_worker']['sqlstate']=='P0003'
 after=observe(db);assert after['balanced']and after['returns']==0 and all(x==dict(entries=2,stops=0)for x in after['assets'].values())
 assert all(int(after['gl'].get(k,'0'))==v for k,v in {'1400':0,'1700':20000000000,'1790':-400000000,'4900':0,'6100':400000000,'2100':-20000000000}.items());r['after_worker_wins']=after;save()
 r.update(status='PASS_DEPRECIATED_ASSET_RETURN_AND_BOTH_REAL_WORKER_RACE_ORDERS',connections_closed=True,limitations=['Native public SQL proof, not browser','Historical metadata modeled only','Stopped depreciated-return correction/delete remain explicitly held']);save();print(json.dumps({k:v for k,v in r.items()if k not in ['commands','results','before_original','before_clone','after_return_wins','after_worker_wins']}))
except BaseException as e:r.update(status='STOP_RECONCILE_ASSET_RETURN_WORKER_RACE',error_type=type(e).__name__,error=str(e));save();raise
"""
o.write_text(json.dumps(dict(status='INTENT_RETURN_WORKER_RACES',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=(Q/'ASSET74-RETURN-WORKER-RACE-v3.json').read_text(),text=True,capture_output=True,timeout=110);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset65-return-worker-race-v4.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['commands','results','before_original','before_clone','after_return_wins','after_worker_wins']}));raise SystemExit(x.returncode)
