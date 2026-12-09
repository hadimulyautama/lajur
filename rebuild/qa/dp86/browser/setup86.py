"""One receipt/invoice only, using official RPC as tenant A, never seed replay."""
from pathlib import Path
import json,subprocess,uuid
W=Path(__file__).resolve().parents[4];OUT=W/'docs/qa/dp-pembelian86/browser-final'
out=OUT/'SETUP-INVOICE.json'
previous=json.loads(out.read_text())if out.exists()else None
if previous:
 assert previous['status']=='FAIL_STOP_RECONCILE'and previous['completed']==[]and previous['error_type']=='KeyError'and previous['error']=="'total'"and'pending_command'not in previous
 (OUT/'SETUP-INVOICE-preflight-failure.json').write_text(out.read_text())
D=['/usr/local/bin/docker','--context','desktop-linux'];cid='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
runtime=json.loads((W/'docs/qa/dp-pembelian86/RUNTIME70-START5.json').read_text());assert runtime['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and runtime['container']==cid
x=json.loads((W/'docs/qa/dp-pembelian86/RECOVERY70-INTENT.json').read_text())['manifest']['ids']
manifest=previous['manifest']if previous else dict(database='lajur_dp70_runtime_final',ids=x|{k:str(uuid.uuid4())for k in ['receipt','receipt_request','receipt_event','invoice','invoice_request','invoice_event']},source_sha256='06c93a6119977f5e0941f8578bbddd45e3ed5fb6a559c69c6ff986b6911012b2')
manifest=manifest|dict(source_sha256='fd5d77f539d91c4332cac55b8afa99039f46ef57333808d2b4040e29587700e0')
out.write_text(json.dumps(dict(status='BEFORE_ONLY_SETUP',manifest=manifest),indent=2))
child=r'''
import json,sys,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
m=json.load(sys.stdin);x=m['ids'];company='831c5c06-9595-4019-b496-bf1d363050a6';auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text());prior=json.loads(Path('/tmp/lajur-native68/dp86-final/recovery-race.json').read_text());assert prior['status']=='PASS_FINAL_SOURCE_RECOVERY_AND_CANONICAL_RACE'
out=Path('/tmp/lajur-native68/dp86-final/browser-invoice.json')
if out.exists():
 old=json.loads(out.read_text());assert old['status']=='FAIL_STOP_RECONCILE'and old['completed']==[]and old['error_type']=='KeyError'and old['error']=="'total'"and'pending_command'not in old and old['manifest']['ids']==m['ids']and old['manifest']['database']==m['database']
 out.with_name('browser-invoice-preflight-failure.json').write_text(out.read_text())
state=dict(status='BEFORE_SETUP',completed=[],manifest=m)
def save():out.write_text(json.dumps(state,indent=2,default=str))
def connection():
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=m['database'],user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
 row=c.execute('SELECT current_database(),current_user,k.perusahaan_id::text,lajur.registri_uang_muka70()FROM lajur.konteks()k').fetchone();assert row==(m['database'],'lajur_pilot_a',company,m['source_sha256'])and c.pgconn.ssl_in_use;c.rollback();return c
def apply(p,preview,writer):
 with connection()as c:s=c.execute('SELECT lajur.'+preview+'(%s)',(Jsonb(p),)).fetchone()[0]
 p['fingerprint']=s['fingerprint'];state['pending_command']=p;save()
 with connection()as c:a=c.execute('SELECT lajur.'+writer+'(%s)',(Jsonb(p),)).fetchone()[0];c.commit()
 return dict(command=p,preview=s,ack=a)
try:
 save()
 with connection()as c:
  q=dict(company_id=company,id=None,order_id=x['order'],document_kind=None,account_kind=None,q='',page=1,per_page=20)
  before=c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',('invoices',Jsonb(q))).fetchone()[0];assert before['pagination']['total']==0 and before['items']==[]
 p=dict(company_id=company,request_id=x['receipt_request'],event_id=x['receipt_event'],receipt_id=x['receipt'],revision=0,order_id=x['order'],order_revision=1,action='receive',reason='',fingerprint=None,input=dict(warehouse_id=prior['results']['master']['warehouse'],received_on='2026-11-30',delivery_number='PENERIMAAN-QA86-60',reference='Penerimaan QA browser 60 kg',items=[dict(order_item_id=x['line'],quantity='60')],recognition=dict(control_on='2026-11-30',grni_account='P86_GRNI',evidence='Penerimaan data uji terisolasi',costs=[dict(order_item_id=x['line'],unit_cost_minor='100000000')])) )
 state['receipt']=apply(p,'pratinjau_penerimaan_barang68','simpan_penerimaan_barang68');state['completed'].append('receipt');state.pop('pending_command');save()
 p=dict(company_id=company,request_id=x['invoice_request'],event_id=x['invoice_event'],document_id=x['invoice'],revision=0,kind='invoice',action='create',source=dict(kind='receipt',document_id=x['receipt'],version_id=x['receipt_event'],revision=1),reason='',fingerprint=None,input=dict(kind='invoice',invoice_on='2026-12-01',due_on=None,vendor_number='FAKTUR-QA86-60',payable_account='P86_AP',reference='Tagihan QA browser 60 juta',items=[dict(order_item_id=x['line'],quantity='60')]))
 state['invoice']=apply(p,'pratinjau_penyelesaian_pembelian69','simpan_penyelesaian_pembelian69');state['completed'].append('invoice');state.pop('pending_command');state['status']='PASS_SINGLE_RECEIPT_INVOICE';save();print(json.dumps(state,default=str))
except BaseException as e:
 state.update(status='FAIL_STOP_RECONCILE',error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc());save();print(json.dumps(state,default=str));raise
'''
result=subprocess.run(D+['exec','-i',cid,'python','-B','-c',child],input=json.dumps(manifest),capture_output=True,text=True,timeout=40)
if result.stdout:
 data=json.loads(result.stdout);out.write_text(json.dumps(data,indent=2));print(json.dumps({k:data.get(k)for k in ['status','completed','error_type','error']}))
else:print('No confirmed result; reconcile container receipt before any retry')
raise SystemExit(result.returncode)
