"""Explicitly tracked financial SQL scenario on one OWNED synthetic fixture.
Each write uses the public facade and its own fresh transaction; never retries
an uncertain result. ACKs are persisted before another operation is launched.
"""
from pathlib import Path
import json,subprocess,argparse
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-asset1.json').read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';out=Q/'ASSET74-RETURN-SCENARIO1.json';parser=argparse.ArgumentParser();parser.add_argument('--resume',action='store_true');args=parser.parse_args();assert args.resume==out.exists(),'Read receipts and explicitly reconcile before continuing'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());receipt=Path('/var/lib/postgresql/return74-bootstrap/asset-return-scenario1.json');resume=sys.argv[1]=='resume';assert resume==receipt.exists()
r=dict(status='RUNNING_GENUINE_ASSET_RETURN_SCENARIO',steps=[],results={},commands={},full_ci=False,beta_touched=False,api_browser_tested=False)
if resume:
 r=json.loads(receipt.read_text());assert r['status']=='FAIL_STOP_RECONCILE_ASSET_RETURN_SCENARIO';assert not any(x['status']=='UNKNOWN_STOP'for x in r['steps']);r['status']='RUNNING_RESUMED_ASSET_RETURN_SCENARIO';r['resume_count']=r.get('resume_count',0)+1
def save():receipt.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn(role='lajur_pilot_a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
c=conn();who=c.execute("SELECT session_user,current_user,k.perusahaan_id::text,(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k").fetchone();assert who[0]==who[1]=='lajur_pilot_a'and who[4]is True;t=who[2];day=who[3];r.update(company=t,role=who[0],tls=True);save()
def call(name,sql,args=(),write=False,expected_error=None,role=None):
 if name in r['results']and any(x['name']==name and x['status']==('ACK'if write else'READ_OK')for x in r['steps']):return r['results'][name]
 r['steps'].append(dict(name=name,status='INTENT',write=write));save();db=conn(role)if role else c
 try:
  value=db.execute(sql,args).fetchone()[0]
  if expected_error:raise AssertionError('Expected error not raised: '+name)
  r['results'][name]=value;r['steps'][-1].update(status='ACK'if write else'READ_OK');save();return value
 except psycopg.Error as e:
  r['steps'][-1].update(status='REJECTED'if e.sqlstate else'UNKNOWN_STOP',sqlstate=e.sqlstate,message=e.diag.message_primary);save()
  if expected_error and e.sqlstate in expected_error:return None
  raise
 finally:
  if role:db.close()
def query(id=None,kind=None,account=None):return dict(company_id=t,id=id,document_kind=kind,account_kind=account,selected=None,q='',page=1,per_page=20,as_of=None)
def read(name,kind,q):return call(name,'SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',(kind,Jsonb(q)))
def command(source,kind,input,doc=None,revision=0,action='create'):
 return dict(company_id=t,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=doc or str(uuid.uuid4()),revision=revision,kind=kind,action=action,source={k:source[k]for k in['kind','document_id','version_id','revision']},reason=''if action=='create'else'Koreksi sintetis berjejak',fingerprint=None,input=input)
def write(name,p,error=None):
 if name in r['commands']:p=r['commands'][name]
 r['commands'][name]=p;save();v=call(name+'_preview','SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(p),),expected_error=error)
 if error:return None
 p['fingerprint']=v['fingerprint'];save();return call(name,'SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(p),),write=True)
def source(name):return read(name,'source',query('6aff64c8-c7c2-4238-8c3c-ff3659f0134d','return'))
def ledger(name):return call(name,"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id=%s),'stock_count',(SELECT count(*)FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=%s),'stock_ordinal',(SELECT max(ordinal)FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=%s))",(t,t,t))
try:
 before=ledger('before');src=source('source_initial');assert len(src['items'])==2;credit=read('credit_choices','choices',query(account='vendor_credit_account'))['items'][0]['value'];cash=read('cash_choices','choices',query(account='cash_account'))['items'][0]['value'];r['before']=before;save()
 def data(index):return dict(kind='return',returned_on=day,vendor_credit_account=credit,gain_account='',credit_confirmed='sesuai_nilai_unit',reference='Bukti retur aset sintetis '+str(index),items=[dict(order_item_id=src['items'][index]['order_item_id'],quantity='1')])
 p1=command(src,'return',data(0));a1=write('return_a',p1);p1=r['commands']['return_a'];after_a=source('source_after_a');g1=int(src['items'][0]['tax']['gross_minor']);g2=int(src['items'][1]['tax']['gross_minor']);assert int(after_a['available_minor'])==g2
 b=ledger('before_replay');replay=call('return_a_explicit_replay','SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(p1),),write=True);assert replay['replayed']is True and replay['event_id']==a1['event_id'];assert ledger('after_replay')==b
 p2=command(src,'return',data(1));a2=write('return_b',p2);all_used=source('source_after_b');assert all_used['available_minor']=='0'and all(x['remaining']=='0'for x in all_used['items'])and all_used['can_create']is False
 d1=read('return_a_detail','document',query(a1['document_id']));assert int(d1['summary']['remaining_minor'])==g1 and d1['history'][0]['stock_document_ids']==[]
 refund_source=read('refund_source','source',query(a1['document_id'],'refund'));assert int(refund_source['available_minor'])==g1
 amount=max(1,g1//4);rf=command(refund_source,'refund',dict(kind='refund',refunded_on=day,cash_account=cash,amount_minor=str(amount),reference='Kas refund sintetis'));ra=write('refund_a',rf)
 refunded=read('return_a_after_refund','document',query(a1['document_id']));assert int(refunded['summary']['remaining_minor'])==g1-amount
 blocked=command(src,'return',data(0),a1['document_id'],1,'update');write('return_update_with_refund_held',blocked,['P0003'])
 correction=command(src,'return',dict(data(1),reference='Bukti retur aset diperbaiki'),a2['document_id'],1,'update');a2b=write('return_b_correction',correction);assert a2b['revision']==2
 after_edit=source('source_after_edit');assert after_edit['available_minor']=='0'
 deletion=command(src,'return',None,a2['document_id'],2,'delete');a2c=write('return_b_delete',deletion);assert a2c['revision']==3
 available=source('source_after_delete');assert int(available['available_minor'])==g2
 deleted=read('deleted_return_detail','document',query(a2['document_id']));assert deleted['summary']['status']=='deleted'
 final=ledger('final');assert final['stock_count']==before['stock_count']and final['stock_ordinal']==before['stock_ordinal'];assert final['journals']==before['journals']+6
 for role in['lajur_pilot_a','lajur_pilot_b']:
  call('private_helper_denied_'+role,'SELECT lajur._bukti_retur_aset74(%s,%s,1)',(t,a1['document_id']),expected_error=['42501'],role=role)
 call('cross_tenant_source_denied','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(query(src['document_id'],'return'))),expected_error=['42501'],role='lajur_pilot_b')
 r.update(status='PASS_ASSET_RETURN_PARTIAL_FULL_REPLAY_REFUND_CORRECTION_DELETE_SQL',final=final,limitations=['No scheduled/depreciated-asset positive scenario yet','No UI/HTTP or final installer proof','Read projection still private pending access review']);save()
except BaseException as e:
 r.update(status='FAIL_STOP_RECONCILE_ASSET_RETURN_SCENARIO',error_type=type(e).__name__,error=str(e)[:1800]);save();raise
finally:c.close();print(json.dumps(r,default=str),flush=True)
'''
if not args.resume:out.write_text(json.dumps(dict(status='INTENT_TRACKED_ASSET_RETURN_SCENARIO',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,'resume'if args.resume else'new'],text=True,capture_output=True,timeout=120);log=out.with_name(out.stem+('-resume'+str(len(list(Q.glob('ASSET74-RETURN-SCENARIO1-resume*.stdout.log')))+1)if args.resume else''));log.with_suffix('.stdout.log').write_text(x.stdout);log.with_suffix('.stderr.log').write_text(x.stderr)
readback=subprocess.run(d+['exec','-u','postgres',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset-return-scenario1.json'],text=True,capture_output=True,timeout=15)
if readback.returncode==0:r=json.loads(readback.stdout);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],steps=r['steps'],error=r.get('error'),exit=x.returncode)))
else:print(json.dumps(dict(status='UNKNOWN_STOP_READBACK_UNAVAILABLE',exit=x.returncode)))
raise SystemExit(x.returncode)
