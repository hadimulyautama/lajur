"""Prove why two payment27 calls are not an atomic correction contract.
One initial payment is checked, then an inverse/replacement is attempted in
that SAME rollback-only transaction. No fixture transaction is committed.
"""
import json,os,subprocess,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
from lot72_client import Client
from native_client import DOCKER,literal
c=Client();assert c.manifest['module'][1]=='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
out=ROOT/'docs/qa/payment_correction73/NAIVE-COMPOSITION-ROLLBACK.json';out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists()
source=None
for supplier in c.read('suppliers',per_page=100)['items']:
 for candidate in c.read('invoices',supplier_id=supplier['value'],per_page=100)['items']:
  if int(candidate['remaining_minor'])>=1000000:source=candidate;break
 if source:break
assert source
ids={k:str(uuid.uuid4())for k in ['seed','seed_key','inverse','inverse_key','replace','replace_key']};invoice=source['source']['document_id'];day=source['date']
def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'payments',(SELECT count(*)FROM lajur.pembayaran_pembelian),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x));")
def pay(identity,key,note,amount):
 args=','.join([literal(identity)+'::uuid',literal(invoice)+'::uuid',literal(day)+'::date',literal('1130'),str(amount),literal(note)])
 return "WITH snap AS(SELECT lajur.snapshot_pembayaran_pembelian("+args+")s)SELECT jsonb_build_object('step',"+literal(note)+",'ack',lajur.simpan_pembayaran_pembelian("+','.join([literal(identity)+'::uuid',literal(invoice)+'::uuid',literal(key)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",literal(day)+'::date',literal('1130'),str(amount),literal(note)])+"))FROM snap;\n"
def inverse():
 args=','.join([literal(ids['inverse'])+'::uuid',literal(invoice)+'::uuid',literal(ids['seed'])+'::uuid',literal('Proof inverse')])
 return "WITH snap AS(SELECT lajur.snapshot_hapus_pembayaran_pembelian("+args+")s)SELECT jsonb_build_object('step','inverse','ack',lajur.simpan_hapus_pembayaran_pembelian("+','.join([literal(ids['inverse'])+'::uuid',literal(invoice)+'::uuid',literal(ids['seed'])+'::uuid',literal(ids['inverse_key'])+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",literal('Proof inverse')])+"))FROM snap;\n"
sql='BEGIN;\n'+pay(ids['seed'],ids['seed_key'],'Proof seed',300000)+'SET CONSTRAINTS ALL IMMEDIATE;\nSET CONSTRAINTS ALL DEFERRED;\n'+inverse()+pay(ids['replace'],ids['replace_key'],'Proof replacement',250000)+'SET CONSTRAINTS ALL IMMEDIATE;\nROLLBACK;\n'
r=dict(status='INTENT_EXPECT_REJECT_ROLLBACK_ONLY',module=c.manifest['module'],database=c.manifest['database'],source=source,ids=ids,before=image(),commits=0,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();m=c.manifest;role='lajur_pilot_a';conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
q=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-v','VERBOSITY=verbose','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
r.update(exit=q.returncode,observed=[json.loads(line)for line in q.stdout.splitlines()if line.startswith('{')],stderr=q.stderr,after=image());save()
assert q.returncode!=0 and '23514'in q.stderr and 'Payload atau snapshot pembayaran tidak sesuai'in q.stderr,q.stderr
assert len(r['observed'])==3 and r['before']==r['after']
r.update(status='PASS_EXPECTED_DEFERRED_GUARD_REJECTED_NAIVE_PAIR',financial_state_identical=True);save();print(json.dumps(dict(status=r['status'],public_acks_before_rejection=3,commits=0,before_after_identical=True)))
