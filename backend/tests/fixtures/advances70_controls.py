"""Controls on the already committed native fixture. No replay of old writes."""
import json,os,sys,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
assert not any(k.startswith('RAILWAY_')for k in os.environ)
m=json.load(sys.stdin);assert m['database']=='lajur_dp70_577685e'
root=Path('/tmp/lajur-native68/dp86');base=json.loads((root/'smoke.json').read_text());settled=json.loads((root/'settlement.json').read_text());assert settled['status']=='PASS_ORACLE_COMMITTED'
receipt=root/'controls.json';assert not receipt.exists(),'Inspect controls receipt before retry'
auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text());x=m['ids'];company='831c5c06-9595-4019-b496-bf1d363050a6';state=dict(status='STARTED',completed=[],current=None,results={})
def save():receipt.write_text(json.dumps(state,indent=2,default=str)+'\n')
def connection(who='a'):
 role='lajur_pilot_'+who;c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=m['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
 r=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text,lajur.registri_uang_muka70()FROM lajur.konteks()k').fetchone();assert r[:3]==(m['database'],role,role)and r[4]==m['source_sha256']and c.pgconn.ssl_in_use;c.rollback();return c
def step(name,fn):
 state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
def query(company=company,**kw):return dict(company_id=company,id=None,order_id=None,document_kind=None,account_kind=None,q='',page=1,per_page=20)|kw
def read70(kind,**kw):
 with connection()as c:return c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',(kind,Jsonb(query(**kw)))).fetchone()[0]
def journal_count():
 with connection()as c:return c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
def reject(fn,states=('P0003',)):
 try:fn()
 except psycopg.Error as e:
  assert e.sqlstate in states,(e.sqlstate,str(e));return e.diag.message_primary
 raise AssertionError('Expected rejection did not happen')
def rpc(name,p,who='a'):
 with connection(who)as c:
  value=c.execute('SELECT lajur.'+name+'(%s)',(Jsonb(p),)).fetchone()[0];c.commit();return value
def cutoff():
 expected={'2026-11-29':0,'2026-11-30':0,'2026-12-01':6000000000,'2026-12-02':5000000000,'2026-12-03':5000000000,'2026-12-04':9000000000,'2026-12-05':8000000000,'2026-12-06':5000000000}
 q=dict(company_id=company,id=None,document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None);actual={}
 with connection()as c:
  for day,want in expected.items():
   page=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('payable_position',Jsonb(q|dict(as_of=day)))).fetchone()[0]
   amount=sum(int(v['remaining_minor'])for v in page['items']if v['document_id']in[x['invoice1'],x['invoice2']]);assert amount==want,(day,amount,want);actual[day]=amount
 return actual
def replay():
 before=journal_count();p=base['results']['dp']['command'];ack=rpc('simpan_uang_muka_pembelian70',p);assert ack['replayed']and ack['revision']==1
 changed=json.loads(json.dumps(p));changed['input']['amount_minor']='1999999999';reason=reject(lambda:rpc('simpan_uang_muka_pembelian70',changed))
 assert journal_count()==before;return dict(replayed=True,payload_reuse_rejected=reason,journals_unchanged=True)
def isolation():
 with connection('b')as c:
  tenant=c.execute('SELECT perusahaan_id::text FROM lajur.konteks()').fetchone()[0]
  reason=reject(lambda:c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',('detail',Jsonb(query(company=tenant,id=x['dp'])))).fetchone(),('P0002',));c.rollback()
 with connection()as c:
  checks=c.execute("SELECT has_function_privilege(current_user,'lajur._snapshot_uang_barang70(uuid,uuid,text,jsonb,uuid)','EXECUTE'),has_function_privilege(current_user,'lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)','EXECUTE'),has_table_privilege(current_user,'lajur.versi_uang_muka70','INSERT')").fetchone();assert checks==(False,False,False)
 return dict(cross_tenant_rejected=reason,private_business_and_table_unavailable=True)
def guard_delete():
 p=base['results']['dp']['command']|dict(event_id=x['guard_event'],request_id=x['guard_request'],revision=1,action='delete',reason='Pengujian pengaman DP',input=None,fingerprint=None)
 before=journal_count();reason=reject(lambda:rpc('pratinjau_uang_muka_pembelian70',p));assert 'masih terpakai'in reason and journal_count()==before;return reason
def pay_to_lunas():
 args=(x['payment2'],x['invoice1'],'2026-12-07','1110',2000000000,'Pelunasan uji 20 juta')
 with connection()as c:s,fp=c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_pembayaran_pembelian(%s,%s,%s,%s,%s,%s)s)x",args).fetchone()
 with connection()as c:ack=c.execute('SELECT lajur.simpan_pembayaran_pembelian(%s,%s,%s,%s,%s,%s,%s,%s)',(args[0],args[1],x['payment2_request'],fp,*args[2:])).fetchone()[0];c.commit()
 invoice=[v for v in read70('invoices',order_id=x['order'])['items']if v['document_id']==x['invoice1']][0];assert invoice['remaining_minor']=='0'and invoice['paid_minor']=='5000000000';return dict(ack=str(ack),invoice=invoice)
def correction():
 old=settled['results']['allocation1']['command'];p=old|dict(event_id=x['edit_event'],request_id=x['edit_request'],revision=1,action='update',reason='Koreksi alokasi setelah lunas',fingerprint=None,input=old['input']|dict(amount_minor='1500000000'))
 before=journal_count();reason=reject(lambda:rpc('pratinjau_uang_muka_pembelian70',p));assert journal_count()==before
 p['input']['amount_minor']='500000000';preview=rpc('pratinjau_uang_muka_pembelian70',p);assert len(preview['journal'])==4
 p['fingerprint']=preview['fingerprint'];fault=reject(lambda:rpc('simpan_uang_muka_pembelian70',p));assert fault=='Sengaja gagal pengganti fixture86',fault
 assert journal_count()==before
 d=read70('detail',id=x['allocation1']);assert d['summary']['revision']==1 and d['summary']['amount_minor']=='1000000000'
 order=read70('order',order_id=x['order']);assert order['advance_remaining_minor']=='0'and order['payable_remaining_minor']=='3000000000',order
 return dict(too_large_rejected=reason,replacement_fault=fault,no_partial_inverse=True,journals_unchanged=True,command_for_known_retry=p)
try:
 save();step('cutoff',cutoff);step('replay',replay);step('isolation',isolation);step('dp_guard',guard_delete);step('pay_to_lunas',pay_to_lunas);step('fault_correction',correction)
 state.update(status='PASS_CONTROLS_FAULT_ROLLBACK');save();print(json.dumps(dict(status=state['status'],completed=state['completed'],journals_unchanged_on_failure=True)))
except Exception as e:
 state.update(status='FAIL_STOP_RECONCILE',error=type(e).__name__+': '+str(e),traceback=traceback.format_exc());save();print(json.dumps(dict(status=state['status'],completed=state['completed'],current=state['current'],error=state['error'])));raise
