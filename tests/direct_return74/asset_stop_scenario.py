"""Public-facade stop/activation fixture scenario; no artificial clock, GRANT,
System impersonation or direct table write. Current dates come from PostgreSQL.
"""
from pathlib import Path
import argparse,json,subprocess,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';parser=argparse.ArgumentParser();parser.add_argument('--manifest-name',default='FIXTURE74-SOURCE73-asset1.json');parser.add_argument('--receipt-prefix',default='ASSET74-STOP-SCENARIO1');args=parser.parse_args();assert re.fullmatch(r'FIXTURE74-SOURCE73(?:-[a-z0-9-]+)?\.json',args.manifest_name)and re.fullmatch(r'ASSET74-[A-Z0-9-]+',args.receipt_prefix);m=json.loads((Q/args.manifest_name).read_text());assert m['status']in('ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY','ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION');o=Q/(args.receipt_prefix+'.json');assert not o.exists();child_name=args.receipt_prefix.lower()+'.json';seed=json.loads((Q/'ASSET74-PLAN-SETUP-READONLY-v2.json').read_text());assert seed['status']=='PASS_GENUINE_NATIVE_REGISTER_AND_COA_READ';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
seed=json.loads(sys.argv[1]);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());receipt=Path('/var/lib/postgresql/return74-bootstrap')/sys.argv[2];assert not receipt.exists();r=dict(status='RUNNING_PUBLIC_ASSET_STOP_SCENARIO',steps=[],results={},intents={},full_ci=False,beta_touched=False,real_browser_tested=False)
def save():receipt.write_text(json.dumps(r,indent=2,default=str)+'\n')
c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def call(name,sql,args=(),write=False,error=None):
 r['steps'].append(dict(name=name,status='INTENT',write=write));save()
 try:
  v=c.execute(sql,args).fetchone()[0]
  if error:raise AssertionError('Expected rejection: '+name)
  r['results'][name]=v;r['steps'][-1]['status']='ACK'if write else'READ_OK';save();return v
 except psycopg.Error as e:
  r['steps'][-1].update(status='REJECTED'if e.sqlstate else'UNKNOWN_STOP',sqlstate=e.sqlstate,message=e.diag.message_primary);save()
  if error and e.sqlstate in error:return None
  raise
def query(t,id=None,kind=None,account=None):return dict(company_id=t,id=id,document_kind=kind,account_kind=account,selected=None,q='',page=1,per_page=20,as_of=None)
def read(name,t,kind,q):return call(name,'SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',(kind,Jsonb(q)))
def ledger(name):return call(name,"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock_ordinal',(SELECT max(ordinal)FROM lajur.dokumen_fisik_stok))")
try:
 who=c.execute("SELECT session_user,k.perusahaan_id::text,(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k").fetchone();assert who[0]=='lajur_pilot_a'and who[3]is True;t=who[1];day=who[2];r.update(company=t,role=who[0],tls=True);before=ledger('before');unit=seed['assets'][0];asset=unit['asset'];profile=unit['profile'];reg=unit['register']
 expense=next(x[0]for x in seed['accounts']if x[0].endswith('-EXPENSE'));accum=next(x[0]for x in seed['accounts']if x[0].endswith('-ACCUM'))
 keys={k:str(uuid.uuid4())for k in['profile','mode','ready','activation_key','activation_event','return_key','return_event','return_doc','late_activation_key','late_activation_event']};r['ids']=keys;r['asset']=asset;save()
 data={k:profile[k]for k in['akun_aset','akun_dp','akun_utang']};data.update(akun_beban=expense,akun_akumulasi=accum,referensi='Pemetaan penyusutan fixture retur');r['intents']['profile']=data;save();call('complete_depreciation_mapping','SELECT lajur.simpan_profil_akun_aset62(%s,%s,%s,%s)',(asset,keys['profile'],profile['revisi'],Jsonb(data)),True)
 data={k:reg[k]for k in['nomor','nama','kategori','catatan']};data['mode']='dengan';call('select_with_depreciation','SELECT lajur.simpan_aset_register62(%s,%s,%s,%s,%s)',(asset,reg['revisi'],keys['mode'],'ubah_info',Jsonb(data)),True)
 call('record_ready','SELECT lajur.simpan_aset_register62(%s,%s,%s,%s,%s)',(asset,reg['revisi']+1,keys['ready'],'catat_siap',Jsonb(dict(tanggal=day))),True)
 plan=dict(pengakuan_id=unit['recognition'],mulai=day,metode='garis_lurus',umur_bulan='96',residu='400000000',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Aktivasi sintetis sebelum retur');r['intents']['plan']=plan;save();activation=call('activate_schedule','SELECT lajur.simpan_rencana_susut62(%s,%s,%s,%s,%s)',(asset,keys['activation_event'],keys['activation_key'],'mulai',Jsonb(plan)),True)
 schedule=call('schedule_before_return','SELECT lajur.status_susut_aset63(%s)',(asset,));assert schedule['status']=='aktif'and schedule['jadwal']['pertama']>=day;assert ledger('after_activation')==before
 source=read('source',t,'source',query(t,'39b5d42d-d82d-4aba-a111-5b9c23869788','return'));credit=read('credit_choices',t,'choices',query(t,account='vendor_credit_account'))['items'][0]['value']
 command=dict(company_id=t,request_id=keys['return_key'],event_id=keys['return_event'],document_id=keys['return_doc'],revision=0,kind='return',action='create',source={k:source[k]for k in['kind','document_id','version_id','revision']},reason='',fingerprint=None,input=dict(kind='return',returned_on=day,vendor_credit_account=credit,gain_account='',credit_confirmed='sesuai_nilai_unit',reference='Retur fixture setelah aktivasi jadwal',items=[dict(order_item_id=unit['unit'],quantity='1')]))
 preview=call('return_preview','SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),));assert preview['gain_minor']=='0';command['fingerprint']=preview['fingerprint'];r['intents']['return']=command;save();applied=call('return_with_atomic_stop','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True)
 stopped=call('schedule_after_return','SELECT lajur.status_susut_aset63(%s)',(asset,));assert stopped['status']=='dihentikan'and stopped['tanggal_berikutnya']is None
 replay=call('return_with_stop_replay','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True);assert replay['replayed']is True
 detail=read('return_detail',t,'document',query(t,applied['document_id']));assert detail['actions']['update']['allowed']is False and detail['actions']['delete']['allowed']is False
 call('new_activation_after_return_denied','SELECT lajur.simpan_rencana_susut62(%s,%s,%s,%s,%s)',(asset,keys['late_activation_event'],keys['late_activation_key'],'mulai',Jsonb(plan)),True,['P0003'])
 call('human_worker_invocation_denied','SELECT lajur.jalankan_susut_aset62(%s,%s,%s,%s)',(asset,1,1,str(uuid.uuid4())),True,['42501'])
 final=ledger('final');assert final['journals']==before['journals']+1 and final['stock_ordinal']==before['stock_ordinal'];r.update(status='PASS_PUBLIC_ASSET_RETURN_ATOMIC_STOP_REPLAY_AND_ACTIVATION_GUARD',final=final,limitations=['Actual System dispatch not tested by this scenario','No prior depreciation journals on this source','No UI/browser proof']);save()
except BaseException as e:r.update(status='FAIL_STOP_RECONCILE_ASSET_STOP_SCENARIO',error_type=type(e).__name__,error=str(e)[:2000]);save();raise
finally:c.close();print(json.dumps(r,default=str),flush=True)
'''
o.write_text(json.dumps(dict(status='INTENT_TRACKED_PUBLIC_ASSET_STOP_SCENARIO',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,json.dumps(seed),child_name],text=True,capture_output=True,timeout=100);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);b=subprocess.run(d+['exec','-u','postgres',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/'+child_name],text=True,capture_output=True,timeout=15)
if b.returncode==0:r=json.loads(b.stdout);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],steps=r['steps'],error=r.get('error'),exit=x.returncode)))
else:print('UNKNOWN_STOP_READBACK_UNAVAILABLE')
raise SystemExit(x.returncode)
