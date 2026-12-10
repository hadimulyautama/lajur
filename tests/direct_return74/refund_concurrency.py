"""Two deliberate competing refund requests on the existing synthetic credit."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-catalogue1.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'DIRECT74-REFUND-CONCURRENCY.json';assert not o.exists()
child=r'''from pathlib import Path
import sys,json,uuid
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');auth=json.loads((root/'auth.private.json').read_text());previous=json.loads((root/'direct-refund-scenario-v2.json').read_text());assert previous['status']=='PASS_DIRECT_RETURN_REFUND_REPLAY_AND_HISTORY_DEPENDENCY_SQL_ONLY';seed=json.loads((root/'direct-rounding-scenario.json').read_text());t=seed['steps']['identity']['company'];day=seed['steps']['identity']['today'];source=previous['steps']['remaining'];assert source['available_minor']=='23';cash=previous['steps']['cash_choices']['items'][0]['value']
o=root/'refund-concurrency.json';assert not o.exists();r=dict(status='INTENT_TWO_CONTROLLED_COMPETING_REFUNDS',commands=[],results=[],negative=[],beta_touched=False,full_ci=False)
def save():o.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn(role='lajur_pilot_a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def sql(s,args=(),role='lajur_pilot_a'):
 with conn(role)as c:return c.execute(s,args).fetchone()[0]
q=dict(company_id=t,id=source['document_id'],document_kind='refund',account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
image="SELECT jsonb_build_object('stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'journals',(SELECT count(*)FROM lajur.jurnal))"
r['before']=sql(image);save()
for n in range(2):
 command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='refund',action='create',source={k:source[k]for k in['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='refund',refunded_on=day,cash_account=cash,amount_minor='20',reference='Refund bersamaan sintetis '+str(n+1)))
 preview=sql('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),));command['fingerprint']=preview['fingerprint'];r['commands'].append(command);save()
r['status']='INTENTS_SAVED_BEFORE_TWO_SOLE_PUBLIC_CALLS';save()
def write(command):
 try:return dict(status='ACK',result=sql('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),)),request=command['request_id'])
 except psycopg.Error as e:return dict(status='REJECTED',sqlstate=e.sqlstate,message=e.diag.message_primary,request=command['request_id'])
with ThreadPoolExecutor(max_workers=2)as pool:r['results']=list(pool.map(write,r['commands']))
save();success=[x for x in r['results']if x['status']=='ACK'];failed=[x for x in r['results']if x['status']=='REJECTED'];assert len(success)==len(failed)==1 and failed[0]['sqlstate']=='P0003',r['results']
winner=next(c for c in r['commands']if c['request_id']==success[0]['request']);r['after']=sql(image);assert r['after']['stock']==r['before']['stock']and r['after']['journals']==r['before']['journals']+1
remaining=sql('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(q)));assert remaining['available_minor']=='3';r['remaining']=remaining['available_minor']
for name,body,who in [('changed_payload',dict(winner,input=dict(winner['input'],amount_minor='19')),'lajur_pilot_a'),('other_company',winner,'lajur_pilot_b')]:
 try:sql('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(body),),who);raise AssertionError('Negative accepted '+name)
 except psycopg.Error as e:assert e.sqlstate in(['P0003']if name=='changed_payload'else['42501','P0002']);r['negative'].append(dict(case=name,sqlstate=e.sqlstate))
assert sql(image)==r['after'];r['status']='PASS_CONCURRENT_REFUND_CAP_AND_COLLISION_TENANT_SQL_ONLY';save();print(json.dumps(r,default=str))
'''
p=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=50)
(Q/'DIRECT74-REFUND-CONCURRENCY.stdout.log').write_text(p.stdout);(Q/'DIRECT74-REFUND-CONCURRENCY.stderr.log').write_text(p.stderr)
if p.returncode:o.write_text(json.dumps(dict(status='FAIL_STOP_RECONCILE_CONCURRENT_RESULTS',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2200:]);raise SystemExit(p.returncode)
v=json.loads(p.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status=v['status'],results=[x['status']for x in v['results']],remaining=v['remaining'],negative=v['negative'])))
