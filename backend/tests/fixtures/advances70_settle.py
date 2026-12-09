"""Resume the committed DP fixture without replaying its master/PO/DP writes."""
import json,os,sys,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
assert not any(k.startswith('RAILWAY_')for k in os.environ)
m=json.load(sys.stdin);assert m['database']=='lajur_dp70_577685e'
root=Path('/tmp/lajur-native68/dp86');prior=json.loads((root/'smoke.json').read_text());assert prior['status']=='PASS_DP_COMMITTED'
receipt=root/'settlement.json'
previous=json.loads(receipt.read_text())if receipt.exists()else None
if previous is not None:
 assert m.get('resume_after_alias_fix')is True and previous['status']=='FAIL_STOP_RECONCILE'
 assert previous['completed']==['receipt1','invoice1','allocation1','receipt2','invoice2','allocation2']and previous['current']=='payment'
 assert 'AmbiguousColumn' in previous.get('error','')
 (root/'settlement.alias-failure.json').write_text(receipt.read_text())
auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text());x=m['ids'];company='831c5c06-9595-4019-b496-bf1d363050a6'
state=previous or dict(status='STARTED',completed=[],current=None,results={})
state['status']='RESUMING_VERIFIED_UNPAID'if previous else'STARTED'
def save():receipt.write_text(json.dumps(state,indent=2,default=str)+'\n')
def connection():
 role='lajur_pilot_a';c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=m['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
 info=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text,lajur.registri_uang_muka70()FROM lajur.konteks()k').fetchone();assert info==(m['database'],role,role,company,m['source_sha256'])and c.pgconn.ssl_in_use;c.rollback();return c
def step(name,fn):
 if name in state['completed']:return state['results'][name]
 state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
def read70(kind,**kw):
 q=dict(company_id=company,id=None,order_id=None,document_kind=None,account_kind=None,q='',page=1,per_page=20)|kw
 with connection()as c:return c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',(kind,Jsonb(q))).fetchone()[0]
def execute(p,preview,store):
 with connection()as c:s=c.execute('SELECT lajur.'+preview+'(%s)',(Jsonb(p),)).fetchone()[0]
 p['fingerprint']=s['fingerprint']
 with connection()as c:a=c.execute('SELECT lajur.'+store+'(%s)',(Jsonb(p),)).fetchone()[0];c.commit()
 return dict(command=p,preview=s,ack=a)
def receive(suffix,quantity,day):
 key='receipt'+suffix;p=dict(company_id=company,request_id=x[key+'_request'],event_id=x[key+'_event'],receipt_id=x[key],revision=0,order_id=x['order'],order_revision=1,action='receive',reason='',fingerprint=None,
  input=dict(warehouse_id=prior['results']['master']['warehouse'],received_on=day,delivery_number='UJI-DP86-'+suffix,reference='Uji penerimaan '+quantity+' kg',items=[dict(order_item_id=x['line'],quantity=quantity)],recognition=dict(control_on=day,grni_account='P86_GRNI',evidence='Penguasaan bahan uji',costs=[dict(order_item_id=x['line'],unit_cost_minor='100000000')])) )
 return execute(p,'pratinjau_penerimaan_barang68','simpan_penerimaan_barang68')
def invoice(suffix,quantity,day):
 key='invoice'+suffix;r='receipt'+suffix
 p=dict(company_id=company,request_id=x[key+'_request'],event_id=x[key+'_event'],document_id=x[key],revision=0,kind='invoice',action='create',source=dict(kind='receipt',document_id=x[r],version_id=x[r+'_event'],revision=1),reason='',fingerprint=None,input=dict(kind='invoice',invoice_on=day,due_on=None,vendor_number='FAKTUR-DP86-'+suffix,payable_account='P86_AP',reference='Tagihan uji '+quantity+' kg',items=[dict(order_item_id=x['line'],quantity=quantity)]))
 return execute(p,'pratinjau_penyelesaian_pembelian69','simpan_penyelesaian_pembelian69')
def allocate(suffix,day):
 key='allocation'+suffix;i='invoice'+suffix
 p=dict(company_id=company,request_id=x[key+'_request'],event_id=x[key+'_event'],document_id=x[key],revision=0,kind='allocation',action='create',reason='',fingerprint=None,
  source=dict(order=prior['results']['order']['source']['source'],advance=dict(document_id=x['dp'],version_id=x['dp_event'],revision=1),invoice=dict(document_id=x[i],version_id=x[i+'_event'],revision=1)),input=dict(date=day,amount_minor='1000000000',reference='Alokasi 10 juta '+suffix))
 result=execute(p,'pratinjau_uang_muka_pembelian70','simpan_uang_muka_pembelian70');result['detail']=read70('detail',id=x[key]);return result
def payment():
 args=(x['payment'],x['invoice1'],'2026-12-06','1110',3000000000,'Pembayaran uji 30 juta')
 with connection()as c:s,fp=c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_pembayaran_pembelian(%s,%s,%s,%s,%s,%s)s)x",args).fetchone()
 with connection()as c:a=c.execute('SELECT lajur.simpan_pembayaran_pembelian(%s,%s,%s,%s,%s,%s,%s,%s)',(args[0],args[1],x['payment_request'],fp,*args[2:])).fetchone()[0];c.commit()
 return dict(ack=str(a),snapshot=s)
def verify():
 order=read70('order',order_id=x['order']);dp=read70('detail',id=x['dp'])
 assert order['advance_remaining_minor']=='0'and order['payable_remaining_minor']=='5000000000',order
 q=dict(company_id=company,id=None,document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
 with connection()as c:
  summaries=[c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('document',Jsonb(q|dict(id=x['invoice'+suffix])))).fetchone()[0]['summary']for suffix in ['1','2']]
  assert [r['remaining_minor']for r in summaries]==['2000000000','3000000000'],summaries
  balances=dict(c.execute("SELECT b.akun,sum(b.debit::numeric-b.kredit::numeric)::bigint FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.akun=ANY(%s)GROUP BY b.akun",(['P86_DP','P86_AP','P86_GRNI','P86_INV'],)).fetchall())
  assert balances==dict(P86_DP=0,P86_AP=-5000000000,P86_GRNI=0,P86_INV=10000000000),balances
  assert c.execute("SELECT count(*)FROM(SELECT j.id,sum(b.debit::numeric-b.kredit::numeric)net FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)GROUP BY j.id HAVING sum(b.debit::numeric-b.kredit::numeric)<>0)x").fetchone()[0]==0
  legacy=c.execute("SELECT lajur.saldo_pengadaan65('dokumen',%s)",(x['order'],)).fetchone()[0]
  assert str(legacy['utang'])=='5000000000'and str(legacy['dp'])=='0',legacy
 return dict(order=order,dp=dp['summary'],invoices=summaries,balances_minor=balances,balanced=True,legacy_reader_matches=True)
try:
 if previous:
  existing=read70('invoices',order_id=x['order'])
  assert len(existing['items'])==2 and{z['document_id']for z in existing['items']}=={x['invoice1'],x['invoice2']}
  assert{z['event_id']for z in existing['items']}=={x['invoice1_event'],x['invoice2_event']}and all(z['paid_minor']=='0'and z['allocated_minor']=='1000000000'for z in existing['items'])
  state['readback_before_resume']=existing
 save();step('receipt1',lambda:receive('1','60','2026-11-30'));step('invoice1',lambda:invoice('1','60','2026-12-01'));step('allocation1',lambda:allocate('1','2026-12-02'))
 step('receipt2',lambda:receive('2','40','2026-12-03'));step('invoice2',lambda:invoice('2','40','2026-12-04'));step('allocation2',lambda:allocate('2','2026-12-05'));step('payment',payment);result=step('verify',verify)
 state.update(status='PASS_ORACLE_COMMITTED');save();print(json.dumps(dict(status=state['status'],completed=state['completed'],balances=result['balances_minor'],remaining=[r['remaining_minor']for r in result['invoices']]),default=str))
except Exception as e:
 state.update(status='FAIL_STOP_RECONCILE',error=type(e).__name__+': '+str(e),traceback=traceback.format_exc());save();print(json.dumps(dict(status=state['status'],completed=state['completed'],current=state['current'],error=state['error']),default=str));raise
