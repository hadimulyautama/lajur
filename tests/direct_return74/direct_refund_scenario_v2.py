"""Continue exact successful rounding fixture; no repetition of its transactions."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-catalogue1.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'DIRECT74-REFUND-SCENARIO-v2.json';assert not o.exists()
child=r'''from pathlib import Path
import sys,json,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');old=json.loads((root/'direct-rounding-scenario.json').read_text());assert old['status']=='PASS_DIRECT_PURCHASE_RETURN_ROUNDING_AND_EXPLICIT_REPLAY_SQL_ONLY'
a=json.loads((root/'auth.private.json').read_text());o=root/'direct-refund-scenario-v2.json';assert not o.exists()
prior=json.loads((root/'direct-refund-scenario.json').read_text());assert prior['current']=='rounding_reconciliation'and not prior['intents']and prior['status']=='STOP_READBACK_BEFORE_RETRY';ids=old['ids'];t=old['steps']['identity']['company'];day=old['steps']['identity']['today'];r=dict(status='RUNNING_REFUND_EXISTING_SYNTHETIC_RETURN',steps={},current=None,intents=[])
def save():o.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def call(name,sql,args=(),write=False):
 assert name not in r['steps'];r['current']=name
 if write:r['intents'].append(dict(name=name,status='SAVED_BEFORE_SOLE_CALL',args=[x.obj if isinstance(x,Jsonb)else x for x in args],sql=sql))
 save()
 try:
  with conn()as c:v=c.execute(sql,args).fetchone()[0]
 except BaseException as e:r.update(status='STOP_READBACK_BEFORE_RETRY',error=str(e));save();raise
 r['steps'][name]=v;r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',result=v)
 save();return v
save()
# Independent book/journal oracle for all three returns and their explicit replays.
history_query=dict(company_id=t,id=None,document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
journal_ids=[]
for i in range(1,4):
 history=call('return_history'+str(i),'SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('history',Jsonb(dict(history_query,id=ids['return'+str(i)]))))
 assert len(history['items'])==1
 journal_ids.extend(history['items'][0]['journal_ids'])
assert len(journal_ids)==len(set(journal_ids))==3
journals=call('rounding_reconciliation',"SELECT jsonb_build_object('unbalanced',(SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s::uuid[])GROUP BY jurnal_id HAVING sum(debit::numeric)<>sum(kredit::numeric))x),'stock',(SELECT jsonb_build_object('q',sum(perubahan_jumlah)::text,'v',sum(perubahan_nilai)::text)FROM lajur.peristiwa_stok WHERE produk_id=%s))",(journal_ids,ids['product']))
assert journals['unbalanced']==0 and float(journals['stock']['q'])==0 and int(journals['stock']['v'])==0
q=dict(company_id=t,id=None,document_kind=None,account_kind='cash_account',selected=None,q='',page=1,per_page=20,as_of=None)
choices=call('cash_choices','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(q)));cash=choices['items'][0]['value']
source=call('refund_source','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(dict(q,id=ids['return1'],document_kind='refund',account_kind=None))));assert source['kind']=='return'and source['version_id']==ids['event1']and source['available_minor']=='38'
command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='refund',action='create',source={k:source[k]for k in ['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='refund',refunded_on=day,cash_account=cash,amount_minor='15',reference='Refund sintetis terpisah dari retur'))
image="SELECT jsonb_build_object('stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'journals',(SELECT count(*)FROM lajur.jurnal))"
before=call('before',image);p=call('preview','SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),));assert p['total_minor']=='15'and p['items']==[]and len(p['journal'])==2;assert call('preview_no_write',image)==before
command['fingerprint']=p['fingerprint'];ack=call('refund','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True);after=call('after',image);assert after['stock']==before['stock']and after['journals']==before['journals']+1
replay=call('explicit_replay','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True);assert replay['replayed']is True and replay['event_id']==ack['event_id'];assert call('after_replay',image)==after
remaining=call('remaining','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(dict(q,id=ids['return1'],document_kind='refund',account_kind=None))));assert remaining['available_minor']=='23'
detail=call('return_detail','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('document',Jsonb(dict(q,id=ids['return1'],account_kind=None))));assert detail['actions']['update']['allowed']is False and detail['actions']['delete']['allowed']is False
r['status']='PASS_DIRECT_RETURN_REFUND_REPLAY_AND_HISTORY_DEPENDENCY_SQL_ONLY';r['limits']=['No browser/HTTP','No concurrency or full package proof'];save();print(json.dumps(r,default=str))
'''
p=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=50)
(Q/'DIRECT74-REFUND-SCENARIO-v2.stdout.log').write_text(p.stdout);(Q/'DIRECT74-REFUND-SCENARIO-v2.stderr.log').write_text(p.stderr)
if p.returncode:o.write_text(json.dumps(dict(status='FAIL_STOP_READBACK_BEFORE_RETRY',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2400:]);raise SystemExit(p.returncode)
v=json.loads(p.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status=v['status'],steps=len(v['steps']),writes=len(v['intents']))))
