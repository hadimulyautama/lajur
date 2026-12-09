"""Resume after a known rolled-back fault; preserve original journals."""
import json,os,sys,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
assert not any(k.startswith('RAILWAY_')for k in os.environ)
m=json.load(sys.stdin);assert m['database']=='lajur_dp70_577685e'
root=Path('/tmp/lajur-native68/dp86');base=json.loads((root/'smoke.json').read_text());settled=json.loads((root/'settlement.json').read_text());controls=json.loads((root/'controls.json').read_text());assert controls['status']=='PASS_CONTROLS_FAULT_ROLLBACK'
receipt=root/'correction.json';assert not receipt.exists(),'Inspect durable receipt before retry'
auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text());x=m['ids'];company='831c5c06-9595-4019-b496-bf1d363050a6';state=dict(status='STARTED',completed=[],current=None,results={})
def save():receipt.write_text(json.dumps(state,indent=2,default=str)+'\n')
def connection():
 role='lajur_pilot_a';c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=m['database'],user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
 r=c.execute('SELECT current_database(),session_user,current_user,k.perusahaan_id::text,lajur.registri_uang_muka70()FROM lajur.konteks()k').fetchone();assert r==(m['database'],role,role,company,m['source_sha256'])and c.pgconn.ssl_in_use;c.rollback();return c
def step(name,fn):
 state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
def read70(kind,**kw):
 q=dict(company_id=company,id=None,order_id=None,document_kind=None,account_kind=None,q='',page=1,per_page=20)|kw
 with connection()as c:return c.execute('SELECT lajur.baca_uang_muka_pembelian70(%s,%s)',(kind,Jsonb(q))).fetchone()[0]
def rpc(name,p):
 with connection()as c:r=c.execute('SELECT lajur.'+name+'(%s)',(Jsonb(p),)).fetchone()[0];c.commit();return r
def apply(p):
 preview=rpc('pratinjau_uang_muka_pembelian70',p);p['fingerprint']=preview['fingerprint'];ack=rpc('simpan_uang_muka_pembelian70',p);return dict(command=p,preview=preview,ack=ack)
def balances():
 with connection()as c:return dict(c.execute("SELECT b.akun,sum(b.debit::numeric-b.kredit::numeric)::bigint FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE b.akun=ANY(%s)GROUP BY b.akun",(['P86_DP','P86_AP','P86_GRNI','P86_INV','1110'],)).fetchall())
def before():
 with connection()as c:
  assert c.execute("SELECT to_regprocedure('lajur.fixture_fail_replacement86()')IS NULL").fetchone()[0]
  ids=[str(r[0])for r in c.execute('SELECT id FROM lajur.jurnal ORDER BY id')]
  def fingerprint(ids):return c.execute("SELECT encode(sha256(convert_to(jsonb_build_object('journals',(SELECT jsonb_agg(to_jsonb(j)ORDER BY j.id)FROM lajur.jurnal j WHERE j.id=ANY(%s::uuid[])),'lines',(SELECT jsonb_agg(to_jsonb(b)ORDER BY b.jurnal_id,b.akun,b.debit,b.kredit)FROM lajur.baris_jurnal b WHERE b.jurnal_id=ANY(%s::uuid[])))::text,'UTF8')),'hex')",(ids,ids)).fetchone()[0]
  return dict(ids=ids,hash=fingerprint(ids),balances=balances())
def correct():
 p=controls['results']['fault_correction']['command_for_known_retry'];result=rpc('simpan_uang_muka_pembelian70',p);assert result['revision']==2 and not result['replayed']
 d=read70('detail',id=x['allocation1']);b=balances();assert d['summary']['amount_minor']=='500000000'and b['P86_DP']==500000000 and b['P86_AP']==-3500000000
 assert b['1110']==state['results']['before']['balances']['1110'];return dict(command=p,ack=result,balances=b)
def delete(old,key,revision,dp_amount,ap_amount):
 p=old|dict(event_id=x[key+'_event'],request_id=x[key+'_request'],revision=revision,action='delete',reason='Pengujian hapus berjejak',input=None,fingerprint=None)
 result=apply(p);b=balances();assert b['P86_DP']==dp_amount and b['P86_AP']==ap_amount,(key,b);result['balances']=b;return result
def verify():
 old=state['results']['before'];ids=old['ids']
 with connection()as c:
  fp=c.execute("SELECT encode(sha256(convert_to(jsonb_build_object('journals',(SELECT jsonb_agg(to_jsonb(j)ORDER BY j.id)FROM lajur.jurnal j WHERE j.id=ANY(%s::uuid[])),'lines',(SELECT jsonb_agg(to_jsonb(b)ORDER BY b.jurnal_id,b.akun,b.debit,b.kredit)FROM lajur.baris_jurnal b WHERE b.jurnal_id=ANY(%s::uuid[])))::text,'UTF8')),'hex')",(ids,ids)).fetchone()[0];assert fp==old['hash']
  unbalanced=c.execute('SELECT count(*)FROM(SELECT j.id FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)GROUP BY j.id HAVING sum(b.debit::numeric-b.kredit::numeric)<>0)x').fetchone()[0];assert unbalanced==0
 b=balances();assert b['P86_INV']==10000000000 and b['P86_GRNI']==0 and b['P86_DP']==0 and b['P86_AP']==-5000000000
 assert b['1110']==old['balances']['1110']+2000000000
 history=read70('history',id=x['allocation1']);assert len(history['items'])==3
 assert [h['action']for h in history['items']]==['delete','update','create']
 return dict(original_journal_hash_unchanged=True,balanced=True,balances=b,allocation1_history_versions=3,dp_deleted=read70('detail',id=x['dp'])['summary']['status']=='deleted')
try:
 save();step('before',before);step('correct_after_lunas',correct)
 step('delete_allocation2',lambda:delete(settled['results']['allocation2']['command'],'delete2',1,1500000000,-4500000000))
 step('delete_allocation1',lambda:delete(state['results']['correct_after_lunas']['command'],'delete1',2,2000000000,-5000000000))
 step('delete_dp',lambda:delete(base['results']['dp']['command'],'delete_dp',1,0,-5000000000))
 result=step('verify',verify);state.update(status='PASS_CORRECTION_DELETE_COMMITTED');save();print(json.dumps(dict(status=state['status'],completed=state['completed'],proof=result),default=str))
except Exception as e:
 state.update(status='FAIL_STOP_RECONCILE',error=type(e).__name__+': '+str(e),traceback=traceback.format_exc());save();print(json.dumps(dict(status=state['status'],completed=state['completed'],current=state['current'],error=state['error'])));raise
