"""Inject an SQL failure after a real canonical correction and before COMMIT.
A genuine application principal calls public71 on the isolated native fixture.
No test privilege/schema change, commit, Beta mutation or uncertain retry.
"""
import json,uuid,os,subprocess,copy
from native_client import Client,ROOT,literal,DOCKER
c=Client();F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'NATIVE-LATE-ERROR-ROLLBACK.json';assert not out.exists()
old=json.loads((F/'NATIVE-GOODS-REFUND-460e6f5e06f5.json').read_text())['results']['create_refund']['body'];doc=old['document_id']
def image():
 return dict(detail=c.read('detail',id=doc),sources=c.read('advances',per_page=100),ledger=c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.aset_register x));"))
before=image();assert before['ledger']['journals']==72 and before['detail']['summary']['revision']==1
p=copy.deepcopy(old);p.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=1,action='update',reason='Uji atomisitas dengan kegagalan SQL sebelum commit',fingerprint=None);p['input']['amount_minor']='7000000'
preview=c.command('preview',p);p['fingerprint']=preview['fingerprint']
state=dict(status='INTENT_LATE_ERROR_ROLLBACK',database=c.manifest['database'],module=c.manifest['module'],before=before,command=p,preview=preview,beta_changes=False,expected_commits=0)
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save();role='lajur_pilot_a';m=c.manifest
conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
sql='BEGIN ISOLATION LEVEL READ COMMITTED;SELECT jsonb_build_object(\'ack_inside_uncommitted_transaction\',lajur.simpan_uang_pemasok71('+literal(json.dumps(p))+'::jsonb));SELECT jsonb_build_object(\'journals_inside_uncommitted_transaction\',(SELECT count(*)FROM lajur.jurnal));SELECT 1/0;COMMIT;'
r=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
state.update(command_exit=r.returncode,error=r.stderr[-1500:],observed=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')]);save()
assert r.returncode!=0 and 'division by zero'in r.stderr and len(state['observed'])==2
assert state['observed'][0]['ack_inside_uncommitted_transaction']['event_id']==p['event_id']
assert state['observed'][1]['journals_inside_uncommitted_transaction']==74
after=image();state['after']=after;save();assert before==after
try:c.read('request',id=p['request_id']);raise AssertionError('Rolled-back request persisted')
except RuntimeError as e:assert 'query returned no rows'in str(e)or'P0002'in str(e)or'no_data_found'in str(e),str(e)
state.update(status='PASS_LATE_SQL_FAILURE_ROLLED_BACK_CORRECTION',commits=0,financial_state_identical=True,limits=['Failure injected after apply and before COMMIT, not a lost-COMMIT network fault','Public RPC PostgreSQL test, not browser or Beta']);save();print(json.dumps({'status':state['status'],'journal_count_before_after':72,'journal_count_during_uncommitted_update':74,'stock_assets_dp_and_detail_identical':True}))
