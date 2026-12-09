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
m=json.load(sys.stdin);db=m['database'];assert db=='postgres'
root=Path('/tmp/lajur-native68/dp86-final');root.mkdir(exist_ok=True)
receipt=root/'recovery-race.json'
if receipt.exists():raise RuntimeError('Inspect existing receipt; no automatic write retry')
auth=json.loads(Path('/var/lib/postgresql/dp86-bootstrap/auth.private.json').read_text())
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

from concurrent.futures import ThreadPoolExecutor
import time,uuid

def command():
 return dict(company_id=company,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='advance',action='create',source=dict(order=state['results']['order']['source']['source'],advance=None,invoice=None),reason='',fingerprint=None,input=dict(date='2026-12-01',amount_minor='125',cash_account='1110',advance_account='P86_DP',reference='Uji pemulihan DP'))
def previewed():
 p=command()
 with connection()as c:p['fingerprint']=c.execute('SELECT lajur.pratinjau_uang_muka_pembelian70(%s)',(Jsonb(p),)).fetchone()[0]['fingerprint']
 return p

def invoke(c,op,p):return c.execute('SELECT lajur.'+{'save':'simpan_uang_muka_pembelian70','cancel':'batalkan_permintaan_uang_muka70'}[op]+'(%s)',(Jsonb(p),)).fetchone()[0]
def known_error(fn):
 try:fn()
 except psycopg.Error as e:return e.sqlstate
 raise AssertionError('Expected rejection')
def totals():
 with connection()as c:
  r=c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',('order',Jsonb(dict(company_id=company,id=None,order_id=x['order'],document_kind=None,account_kind=None,q='',page=1,per_page=20)))).fetchone()[0]
  return (r['advance_remaining_minor'],r['payable_remaining_minor'])
def cancel_first():
 p=previewed();before=totals()
 with connection()as c:r=invoke(c,'cancel',p);c.commit()
 assert r==dict(state='cancelled',request_id=p['request_id'])
 with connection()as c:assert invoke(c,'cancel',p)==r;c.commit()
 assert read70('request',id=p['request_id'])==r
 with connection()as c:code=known_error(lambda:invoke(c,'save',p));c.rollback()
 assert totals()==before
 with connection('b')as c:foreign=known_error(lambda:invoke(c,'cancel',p));c.rollback()
 changed=p|dict(reason='isian lain')
 with connection()as c:reuse=known_error(lambda:invoke(c,'cancel',changed));c.rollback()
 return dict(command=p,cancel=r,late_save_sqlstate=code,foreign_sqlstate=foreign,payload_reuse_sqlstate=reuse,no_financial_change=True)
def applied_cancel():
 p=state['results']['dp']['command'];ack=state['results']['dp']['ack'];before=totals()
 with connection()as c:r=invoke(c,'cancel',p);c.commit()
 assert all(r[k]==ack[k]for k in ['document_id','event_id','revision','number'])and r['replayed']
 assert totals()==before
 return dict(ack=r,no_reversal=True)
def raced(first):
 p=previewed();before=totals();results={};pool=ThreadPoolExecutor(max_workers=1)
 with connection()as one:
  initial=invoke(one,first,p)
  other='cancel'if first=='save'else'save'
  def waiting():
   with connection()as two:
    try:r=invoke(two,other,p);two.commit();return dict(result=r)
    except psycopg.Error as e:two.rollback();return dict(sqlstate=e.sqlstate)
  future=pool.submit(waiting)
  time.sleep(.15);assert not future.done(),'Second operation must wait on canonical lock'
  one.commit();later=future.result(timeout=8)
 pool.shutdown(wait=True)
 after=totals()
 if first=='cancel':assert 'sqlstate'in later and before==after
 else:
  assert later['result']['document_id']==initial['document_id']and later['result']['event_id']==initial['event_id']and later['result']['replayed']
  assert int(after[0])-int(before[0])==125 and after[1]==before[1]
 return dict(command=p,first=first,initial=initial,second=later,balance_before=before,balance_after=after,blocked_until_first_commit=True)
try:
 save();step('master',master);step('order',order);step('dp',advance)
 step('cancel_before_save',cancel_first);step('applied_returns_ack',applied_cancel)
 step('race_cancel_before_save',lambda:raced('cancel'));step('race_save_before_cancel',lambda:raced('save'))
 state.update(status='PASS_FINAL_SOURCE_RECOVERY_AND_CANONICAL_RACE',current=None);save();print(json.dumps(dict(status=state['status'],completed=state['completed'],source=m['source_sha256'])))
except Exception as e:
 state.update(status='FAIL_STOP_RECONCILE',error=type(e).__name__+': '+str(e),traceback=traceback.format_exc());save();print(json.dumps(dict(status=state['status'],current=state['current'],completed=state['completed'],error=state['error'])));raise
