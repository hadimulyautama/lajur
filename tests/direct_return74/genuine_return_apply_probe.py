"""Resume after definite read-only probes; one genuine-principal writer attempt.
Always rollback, never change permissions or override a native metadata guard.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'RETURN74-GENUINE-APPLY-PROBE.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-source1.json').read_text());assert m['status']=='ACTIVE_PRIVATE_RETURN74_ADAPTER_UNIT_FIXTURE'
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');auth=json.loads((root/'auth.private.json').read_text());old=json.loads((root/'genuine-return-probe-v2.json').read_text());assert old['financial_attempt']is None
source_id=next(x['source']for x in old['preview']if x['status']=='PASS_PREVIEW')
def conn(role):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
def query(t,id=None,kind=None,account=None):return dict(company_id=t,id=id,document_kind=kind,account_kind=account,selected=None,q='',page=1,per_page=20,as_of=None)
r=dict(status='RESUMED_FROM_READONLY_PROOF',reused_preview=old['preview'],attempt=None,negative=[]);receipt=root/'genuine-return-apply-probe.json';assert not receipt.exists()
def save():receipt.write_text(json.dumps(r,indent=2)+'\n')
save()
with conn('lajur_pilot_a')as c:
 c.execute('SET TRANSACTION READ ONLY');t,today=c.execute("SELECT perusahaan_id::text,(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text FROM lajur.konteks()").fetchone()
 src=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(t,source_id,'return')))).fetchone()[0]
 choices=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(query(t,account='vendor_credit_account')))).fetchone()[0]
 command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='return',action='create',source={k:src[k]for k in ['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='return',returned_on=today,vendor_credit_account=choices['items'][0]['value'],reference='Pemeriksaan sintetis retur',items=[dict(order_item_id=src['items'][0]['order_item_id'],quantity='1')]))
 preview=c.execute('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0];command['fingerprint']=preview['fingerprint']
for test in ['private','tenant','source_scope']:
 role='lajur_pilot_a'if test=='private'else'lajur_pilot_b'
 with conn(role)as c:
  try:
   if test=='private':c.execute('SELECT lajur._sumber_retur_stok74(%s,%s)',(t,Jsonb(command['source'])))
   elif test=='tenant':c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(t,source_id,'return'))))
   else:
    other=c.execute('SELECT perusahaan_id::text FROM lajur.konteks()').fetchone()[0]
    c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(other,source_id,'return'))))
   raise AssertionError('Negative probe accepted '+test)
  except psycopg.Error as e:
   assert e.sqlstate==('42501'if test in['private','tenant']else'P0002'),(test,e.sqlstate)
   r['negative'].append(dict(case=test,sqlstate=e.sqlstate));c.rollback()
r['attempt']=dict(status='INTENT_SINGLE_ROLLED_BACK_WRITE',command=command);save();c=conn('lajur_pilot_a')
try:
 result=c.execute('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0]
 c.execute('SET CONSTRAINTS ALL IMMEDIATE');r['attempt'].update(status='PASS_WRITE_AND_DEFERRED_PROOF_THEN_ROLLBACK',result=result)
except psycopg.Error as e:r['attempt'].update(status='HELD_AT_NATIVE_GUARD_ROLLED_BACK',sqlstate=e.sqlstate,message=e.diag.message_primary)
finally:c.rollback();c.close();save()
r['status']='ADAPTER_UNIT_COMPLETE_NOT_RELEASE_QA';save();print(json.dumps(r))
'''
d=['/usr/local/bin/docker','--context','desktop-linux'];p=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=30)
(Q/'RETURN74-GENUINE-APPLY-PROBE.stdout.log').write_text(p.stdout);(Q/'RETURN74-GENUINE-APPLY-PROBE.stderr.log').write_text(p.stderr)
if p.returncode:o.write_text(json.dumps(dict(status='FAIL_STOP_RECONCILE',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2000:]);raise SystemExit(p.returncode)
v=json.loads(p.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status=v['status'],negative=v['negative'],attempt_status=v['attempt']['status'],message=v['attempt'].get('message'))))
