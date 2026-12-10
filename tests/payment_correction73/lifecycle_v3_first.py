"""Real payment27 seed and public correction73 proof on disposable fixture only.
Every attempted write and ACK is persisted before assertions. Never retry an
uncertain mutation or reuse this runner after an interrupted/failed receipt.
"""
import copy,json,os,subprocess,uuid,sys
from client import Client,ROOT,DOCKER,literal
args=sys.argv[1:];assert args in([],['4']);version='4'if args else'3'
c=Client();assert c.manifest['database'].endswith('_v'+version);out=ROOT/('docs/qa/payment_correction73/SEALED-v'+version+'-FIRST-LIFECYCLE.json');assert not out.exists()
r=dict(status='INTENT_DISPOSABLE_LIFECYCLE',database=c.manifest['database'],before=c.image(),steps=[],current=None,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def sql_write(name,sql):
 entry=dict(name=name,sql=sql,status='INTENT_NOT_RETRIED');r['steps'].append(entry);r['current']=name;save()
 m=c.manifest;role='lajur_pilot_a';conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
 q=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
 entry.update(exit=q.returncode,stdout=q.stdout,stderr=q.stderr,after=c.image());save()
 assert q.returncode==0,q.stderr
 entry.update(status='COMMIT_ACK_OBSERVED',ack=json.loads(q.stdout));r['current']=None;save();return entry['ack']
try:
 source=None
 for supplier in c.read('suppliers',per_page=100)['items']:
  for candidate in c.read('invoices',supplier_id=supplier['value'],per_page=100)['items']:
   if int(candidate['remaining_minor'])>=1000000:source=candidate;break
  if source:break
 assert source;r['source']=source;r['seed_ids']={k:str(uuid.uuid4())for k in ['a','a_key','b','b_key']};save()
 invoice=source['source']['document_id'];day=source['date']
 for label,amount,cash in [('a',300000,'1130'),('b',100000,'1120')]:
  args=[literal(r['seed_ids'][label])+'::uuid',literal(invoice)+'::uuid',literal(day)+'::date',literal(cash),str(amount),literal('Koreksi73 '+label)]
  sql="WITH snap AS(SELECT lajur.snapshot_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_pembayaran_pembelian("+','.join([args[0],args[1],literal(r['seed_ids'][label+'_key'])+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",*args[2:]])+"))FROM snap;"
  sql_write('seed_'+label,sql)
 r['after_seeds']=c.image();save()
 def command(revision,amount,cash,action='update'):
  return dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=r['seed_ids']['a'],revision=revision,kind='single_payment',action=action,reason='Perbaiki pembayaran sumber',fingerprint=None,input=None if action=='delete'else dict(supplier_id=source['supplier']['value'],date=day,amount_minor=str(amount),cash_account=cash,reference='Pembayaran dikoreksi',allocations=[dict(source=source['source'],amount_minor=str(amount))]))
 p=command(1,250000,'1110');preview=c.correction('preview',p);r['preview']=preview;save()
 assert preview['invoice_effects'][0]['before_minor']==str(int(source['remaining_minor'])-400000)
 assert preview['invoice_effects'][0]['after_minor']==str(int(source['remaining_minor'])-350000)
 assert preview['cash_change_minor']=='50000'
 assert {x['account']['value']:x['change_minor']for x in preview['cash_effects']}=={'1130':'300000','1110':'-250000'}
 p['fingerprint']=preview['fingerprint'];r['command']=p;save()
 ack=sql_write('first_correction','BEGIN;SELECT lajur.simpan_uang_pemasok71('+literal(json.dumps(p))+'::jsonb);SET CONSTRAINTS ALL IMMEDIATE;COMMIT;')
 assert ack['revision']==2 and ack['document_id']==p['document_id']
 after=c.image();assert after['journals']==r['after_seeds']['journals']+2 and after['stock']==r['before']['stock'];r['after_first']=after
 replay=c.correction('apply',p);r['replay']=replay;save();assert replay['replayed']and c.image()==after
 r.update(status='PASS_PUBLIC_FIRST_CORRECTION_FORCED_CONSTRAINT_REPLAY',current=None);save();print(json.dumps(dict(status=r['status'],journals_delta=2,stock_unchanged=True,beta_touched=False)))
except BaseException as e:
 r.update(status='STOP_RECONCILE_PROTOTYPE',error=str(e),after_error=c.image());save();raise
