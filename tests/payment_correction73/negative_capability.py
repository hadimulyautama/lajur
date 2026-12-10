"""Public73 delete -> public27 wrong-invoice child key must rollback entirely."""
import hashlib,json,os,subprocess,uuid
from client import Client,ROOT,DOCKER,literal
c=Client();prior=json.loads((ROOT/'docs/qa/payment_correction73/PROTOTYPE-v2-FIRST-LIFECYCLE.json').read_text());assert prior['status']=='PASS_PUBLIC_FIRST_CORRECTION_FORCED_CONSTRAINT_REPLAY'
out=ROOT/'docs/qa/payment_correction73/NEGATIVE-DELETE-CHILD-KEY.json';assert not out.exists()
doc=prior['command']['document_id'];detail=c.read('detail',id=doc);assert detail['summary']['revision']==2
p=dict(company_id=c.identity['company'],document_id=doc,event_id=str(uuid.uuid4()),request_id=str(uuid.uuid4()),revision=2,kind='single_payment',action='delete',reason='Uji capability delete',fingerprint=None,input=None)
preview=c.correction('preview',p);p['fingerprint']=preview['fingerprint'];root_invoice=detail['input']['allocations'][0]['source']['document_id']
candidates=c.read('invoices',supplier_id=detail['input']['supplier_id'],per_page=100)['items'];other=next(x for x in candidates if x['source']['document_id']!=root_invoice and int(x['remaining_minor'])>0)
unused=str(uuid.UUID(hashlib.md5(('lajur/pembelian65/key/'+p['request_id']+'/'+p['event_id']+'/posting73').encode()).hexdigest()));evil=str(uuid.uuid4());invoice=other['source']['document_id'];day=other['date']
def image():return dict(financial=c.image(),detail=c.read('detail',id=doc),history=c.read('history',id=doc))
r=dict(status='INTENT_EXPECT_NEGATIVE_ROLLBACK',database=c.manifest['database'],command=p,other_invoice=invoice,unused_child=unused,new_payment=evil,before=image(),commits=0,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();args=[literal(evil)+'::uuid',literal(invoice)+'::uuid',literal(day)+'::date',literal('1130'),'1',literal('Unused child must not authorize this')]
sql='BEGIN;SELECT lajur.simpan_uang_pemasok71('+literal(json.dumps(p))+'::jsonb);\n'+"WITH snap AS(SELECT lajur.snapshot_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_pembayaran_pembelian("+','.join([args[0],args[1],literal(unused)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",*args[2:]])+"))FROM snap;SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;"
m=c.manifest;role='lajur_pilot_a';conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
q=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-v','VERBOSITY=verbose','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
r.update(exit=q.returncode,stdout=q.stdout,stderr=q.stderr,after=image());save();assert q.returncode!=0 and '23514'in q.stderr and 'Kunci pengganti koreksi tidak boleh dipakai untuk pembayaran lain'in q.stderr,q.stderr
acks=[json.loads(x)for x in q.stdout.splitlines()if x.startswith('{')];assert len(acks)==1 and acks[0]['event_id']==p['event_id'];assert r['before']==r['after']
try:c.read('request',id=p['request_id']);raise AssertionError('Rolled-back request should not be found')
except RuntimeError as e:assert 'no_data_found'in str(e)or'no rows'in str(e)
r.update(status='PASS_DELETE_UNUSED_CHILD_REJECTED_ENTIRE_TRANSACTION_ROLLBACK');save();print(json.dumps(dict(status=r['status'],commits=0,before_after_identical=True)))
