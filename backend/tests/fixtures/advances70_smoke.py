"""Small native fixture only; genuine app principal and public RPCs.

Executed inside the existing isolated PostgreSQL QA container. No hosted
endpoint, private business helper, role switch, or password output is used.
Each committed step gets a durable receipt before the next step starts.
"""
import json,os,sys,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
assert not any(k.startswith('RAILWAY_')for k in os.environ)
m=json.load(sys.stdin);db=m['database'];assert db=='lajur_dp70_577685e'
root=Path('/tmp/lajur-native68/dp86');root.mkdir(exist_ok=True)
receipt=root/'smoke.json'
if receipt.exists():raise RuntimeError('Inspect existing receipt; no automatic write retry')
auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text())
state={'status':'STARTED','database':db,'source_sha256':m['source_sha256'],'completed':[],'current':None,'results':{}}
def save():receipt.write_text(json.dumps(state,indent=2,default=str)+'\n')
def connection(who='a'):
 role='lajur_pilot_'+who
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=db,user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
 c.execute("SET LOCAL statement_timeout='6s'")
 info=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text,k.pengguna_id::text,lajur.registri_uang_muka70()FROM lajur.konteks()k').fetchone()
 assert info[:3]==(db,role,role)and info[5]==m['source_sha256']and c.pgconn.ssl_in_use
 if who=='a':assert info[3:5]==('831c5c06-9595-4019-b496-bf1d363050a6','ea293fd9-87bb-41d5-8eaf-4ff7ac0b6247')
 c.rollback();return c
company='831c5c06-9595-4019-b496-bf1d363050a6';x=m['ids']
def read70(kind,**kw):
 p=dict(company_id=company,id=None,order_id=None,document_kind=None,account_kind=None,q='',page=1,per_page=20)|kw
 with connection()as c:return c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',(kind,Jsonb(p))).fetchone()[0]
def step(name,fn):
 state['current']=name;save();result=fn();state['results'][name]=result;state['completed'].append(name);state['current']=None;save();return result
def master():
 with connection()as c:
  f=dict(company_id=company,id=None,order_id=None,q='',page=1,per_page=20,kind=None,selected=None)
  orders=c.execute('SELECT lajur.baca_penerimaan_barang68(%s,%s)',('orders',Jsonb(f))).fetchone()[0]['items'];assert orders
  supplier=orders[0]['supplier']['value'];wh=c.execute('SELECT lajur.baca_penerimaan_barang68(%s,%s)',('choices',Jsonb(f|dict(kind='warehouse')))).fetchone()[0]['items'][0]['value']
  for code,name,cat,normal in [('P86_GRNI','Barang uji belum ditagih','liabilitas','kredit'),('P86_AP','Utang uji DP pemasok','liabilitas','kredit'),('P86_INV','Persediaan uji DP','aset','debit'),('P86_HPP','HPP uji DP','beban','debit'),('P86_DP','Uang muka uji pemasok','aset','debit')]:
   c.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)',(code,name,cat,normal))
  c.execute('SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(x['product'],'P86-BAHAN','Bahan uji uang muka','barang','Bahan baku','','kg',False,True,None,1000000,None,None,True,Jsonb([])))
  c.execute('SELECT lajur.simpan_profil_persediaan(%s,0,%s,%s,true)',(x['product'],'P86_INV','P86_HPP'))
  c.commit();return {'supplier':supplier,'warehouse':wh}
def order():
 f=state['results']['master'];raw=dict(tujuan='stok',pemasok=f['supplier'],tanggal='2026-11-28',berlaku_sampai='',nomor_pemasok='',termin='',referensi='Uji DP Pembelian86',pesan='',item=[dict(id=x['line'],produk=x['product'],nama='Bahan uji uang muka',jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah='100',satuan='kg',harga='1000000',produk_revisi='1',mode_pajak='tanpa_pajak',pajak_id='',versi_pajak='')])
 with connection()as c:
  fp=c.execute("SELECT encode(sha256(convert_to(lajur.pratinjau_dokumen_pengadaan67(%s,0,'pesanan',%s,NULL)::text,'UTF8')),'hex')",(x['order'],Jsonb(raw))).fetchone()[0];c.rollback()
 with connection()as c:
  raw['_pratinjau']=fp
  result=c.execute("SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat','pesanan',%s,NULL,'')",(x['order'],x['order_event'],x['order_request'],Jsonb(raw))).fetchone()[0];c.commit()
 return {'result':result,'source':read70('order',order_id=x['order'])}
def advance():
 src=state['results']['order']['source']['source']
 p=dict(company_id=company,request_id=x['dp_request'],event_id=x['dp_event'],document_id=x['dp'],revision=0,kind='advance',action='create',source=dict(order=src,advance=None,invoice=None),reason='',fingerprint=None,input=dict(date='2026-11-29',amount_minor='2000000000',cash_account='1110',advance_account='P86_DP',reference='DP uji 20 juta'))
 with connection()as c:preview=c.execute('SELECT lajur.pratinjau_uang_muka_pembelian70(%s)',(Jsonb(p),)).fetchone()[0]
 p['fingerprint']=preview['fingerprint']
 with connection()as c:
  result=c.execute('SELECT lajur.simpan_uang_muka_pembelian70(%s)',(Jsonb(p),)).fetchone()[0];c.commit()
 return {'command':p,'preview':preview,'ack':result,'detail':read70('detail',id=x['dp'])}
try:
 save();step('master',master);step('order',order);step('dp',advance)
 state.update(status='PASS_DP_COMMITTED',current=None);save();print(json.dumps({'status':state['status'],'completed':state['completed'],'dp':state['results']['dp']['detail']['summary']},default=str))
except Exception as e:
 state.update(status='FAIL_STOP_RECONCILE',error=type(e).__name__+': '+str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':state['status'],'completed':state['completed'],'current':state['current'],'error':state['error']},default=str));raise
