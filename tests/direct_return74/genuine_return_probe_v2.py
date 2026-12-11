"""Genuine-principal adapter probes; every financial attempt is rolled back.
No permission changes or readiness overrides. Not UI/HTTP or formal installer QA.
"""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-source1.json').read_text());assert m['status']=='ACTIVE_PRIVATE_RETURN74_ADAPTER_UNIT_FIXTURE';o=Q/'RETURN74-GENUINE-PROBE-v2.json';assert not o.exists()
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def conn(role):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
r=dict(status='RUNNING_GENUINE_ADAPTER_UNIT_ONLY',roles=[],preview=[],financial_attempt=None)
root=Path('/var/lib/postgresql/return74-bootstrap');receipt=root/'genuine-return-probe-v2.json';assert not receipt.exists()
def save():receipt.write_text(json.dumps(r,indent=2)+'\n')
def query(t,kind,id=None,document_kind=None,account_kind=None):return dict(company_id=t,id=id,document_kind=document_kind,account_kind=account_kind,selected=None,q='',page=1,per_page=20,as_of=None)
save();chosen=None
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with conn(role)as c:
  c.execute('SET TRANSACTION READ ONLY')
  who=c.execute("SELECT session_user,current_user,k.perusahaan_id::text,k.pengguna_id::text,(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k").fetchone()
  assert who[0]==who[1]==role and who[5]is True
  t=who[2];sources=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('sources',Jsonb(query(t,'sources',document_kind='return')))).fetchone()[0]
  assert sources['pagination']['total']>0
  choices=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(query(t,'choices',account_kind='vendor_credit_account')))).fetchone()[0]
  assert choices['items']
  r['roles'].append(dict(role=role,company=t,sources=sources['pagination']['total'],tls=True,genuine_identity=True))
  for item in sources['items']:
   if item['kind']!='direct_invoice':continue
   if role=='lajur_pilot_a'and item['document_id']==sources['items'][0]['document_id']:
    r['preview'].append(dict(role=role,source=item['document_id'],status='REUSED_PREVIOUS_DEFINITE_VARIANCE_HOLD',previous='RETURN74-GENUINE-PROBE.stderr.log'));save();continue
   source=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(t,'source',id=item['document_id'],document_kind='return')))).fetchone()[0]
   line=next((x for x in source['items']if float(x['remaining'])>=1),None)
   if not line:continue
   command=dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='return',action='create',source={k:source[k]for k in ['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='return',returned_on=who[4],vendor_credit_account=choices['items'][0]['value'],reference='Pemeriksaan sintetis retur',items=[dict(order_item_id=line['order_item_id'],quantity='1')]))
   try:
    with c.transaction():
     value=c.execute('SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0]
     r['preview'].append(dict(role=role,source=item['document_id'],status='PASS_PREVIEW',total=value['total_minor']))
     if chosen is None:chosen=(role,command,value)
   except psycopg.Error as e:
    r['preview'].append(dict(role=role,source=item['document_id'],status='HELD',sqlstate=e.sqlstate,message=e.diag.message_primary))
   save()
  save()
# Existing private boundary must reject direct invocation, even on correct tenant.
with conn('lajur_pilot_a')as c:
 try:c.execute("SELECT lajur._sumber_retur_stok74(%s,%s)",(r['roles'][0]['company'],Jsonb({})));raise AssertionError('Private helper exposed')
 except psycopg.errors.InsufficientPrivilege:r['private_helper_denied']=True;c.rollback()
if chosen:
 role,command,preview=chosen;command['fingerprint']=preview['fingerprint'];r['financial_attempt']=dict(status='INTENT_SINGLE_ROLLED_BACK_ATTEMPT',role=role,command=command);save()
 c=conn(role)
 try:
  result=c.execute('SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),)).fetchone()[0]
  c.execute('SET CONSTRAINTS ALL IMMEDIATE')
  r['financial_attempt'].update(status='PASS_DEFERRED_PROOF_THEN_ROLLBACK',result=result)
 except psycopg.Error as e:r['financial_attempt'].update(status='HELD_AT_NATIVE_GUARD_ROLLED_BACK',sqlstate=e.sqlstate,message=e.diag.message_primary)
 finally:c.rollback();c.close();save()
r['status']='ADAPTER_PROBE_COMPLETE_NOT_RELEASE_QA';save();print(json.dumps(r))
'''
r=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=40)
(Q/'RETURN74-GENUINE-PROBE-v2.stdout.log').write_text(r.stdout);(Q/'RETURN74-GENUINE-PROBE-v2.stderr.log').write_text(r.stderr)
if r.returncode:o.write_text(json.dumps(dict(status='FAIL_STOP_RECONCILE_PROBE',exit=r.returncode,stderr_sha256=hashlib.sha256(r.stderr.encode()).hexdigest()),indent=2)+'\n');print(r.stderr[-2600:]);raise SystemExit(r.returncode)
v=json.loads(r.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status=v['status'],roles=len(v['roles']),preview=len(v['preview']),private_helper_denied=v.get('private_helper_denied'),financial_attempt_status=(v['financial_attempt']or{}).get('status'),financial_guard=(v['financial_attempt']or{}).get('message'))))
