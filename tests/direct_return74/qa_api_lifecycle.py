"""New API74 intent lifecycle, real public dispatcher and genuine role/TLS.
One recorded intent per write. Any uncertain result stops without retry.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());assert m['status']=='ACTIVE_API74_REVIEWED_READY_FOR_NEW_QA';o=Q/'API74-LIFECYCLE.json';assert not o.exists()
seal=json.loads((Q/'API74-FIXTURE-SEAL.json').read_text());assert seal['status']=='PASS_INDEPENDENT_REVIEWED_CONSTANT_LOT_MAP_FIXTURE_ONLY'and seal['constant_body_sha256']=='d8d149821f104353203f95a976b798e93c8bda6687bb3f20b5e33725b7c074c9'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,hashlib,uuid,copy
from decimal import Decimal
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'api-lifecycle.json';assert not out.exists();auth=json.loads((root/'auth.private.json').read_text());r=dict(status='INTENT_NEW_API_LIFECYCLE',steps={},intents=[],current=None,full_ci=False,beta_touched=False,http_browser_tested=False,limits=['Native73+private API1 composition; not final full74 installer','Source invoice AR and unbilled both1200; no distinct-account proof','No race, cutoff, System-asset or PPNDP graph proof here'])
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def actor(who='a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def facts():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');tables={}
  for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
  journals={str(k):v for k,v in c.execute('SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id')}
  ledger={k:int(v)for k,v in c.execute('SELECT akun,sum(debit-kredit)FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun HAVING sum(debit-kredit)<>0',(p['company'],))}
  source=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(p['company'],p['product'])).fetchone()
  return dict(tables=tables,journals=journals,ledger=ledger,stock=source,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0])
def api(label,op,body,writing=False):
 assert label not in r['steps'];r['current']=label
 if writing:r['intents'].append(dict(label=label,command=body,status='INTENT_BEFORE_SOLE_CALL'))
 save()
 with actor()as c:
  c.execute('BEGIN ISOLATION LEVEL READ COMMITTED READ WRITE'if writing else'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
  assert c.execute('SHOW transaction_read_only').fetchone()==('off'if writing else'on',)
  assert c.execute('SELECT session_user=current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone()==(True,p['company'],True)
  value=c.execute('SELECT lajur.permintaan_penjualan56(%s,%s)',(op,Jsonb(dict(command=body)))).fetchone()[0]
  if writing:r['intents'][-1].update(status='RETURN_SEEN_COMMIT_NOT_ACK',result=value);save()
  c.execute('COMMIT')
 r['steps'][label]=value['data'];r['current']=None
 if writing:r['intents'][-1]['status']='COMMIT_ACK_OBSERVED'
 save();return value['data']
def reject(label,op,body):
 before=facts()
 try:api(label,op,body);raise AssertionError('Unexpected accepted intent')
 except psycopg.Error as e:assert e.sqlstate in('P0002','P0003','42501','22023');r['steps'][label]=dict(sqlstate=e.sqlstate,message=e.diag.message_primary);r['current']=None;save()
 assert facts()==before
save()
try:
 before=facts();r['before']=before;save()
 with actor()as c:
  source=c.execute("SELECT lajur.permintaan_penjualan56('baca_retur_api74',%s)",(Jsonb(dict(kind='source',query=dict(company_id=p['company'],id=p['shipment'],excluding_document=None,selected=None,q='',status=None,page=1,per_page=20))),)).fetchone()[0]['data']
 command=dict(company_id=p['company'],request_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',source=source['summary']['source'],reason='Barang kembali\nPemeriksaan penerima',input=dict(returned_on=source['summary']['date'],items=[dict(source_id=source['item']['source_id'],quantity='2',destination_warehouse_id=source['warehouse']['value'])],fiscal_evidence=None))
 r['command']=command;save()
 pre=api('create_preview','pratinjau_retur_api74',command);assert pre['before']['quantity']=='0'and pre['after']['quantity']=='2'and pre['after']['gross_minor']=='40000'and pre['after']['inventory_minor']=='26000'and pre['remaining_after']=='2'
 assert facts()==before;command['fingerprint']=pre['fingerprint'];ack=api('create','simpan_retur_api74',command,True);assert ack['request_id']==command['request_id']and ack['document_id']==command['document_id']and ack['revision']==1
 after_create=facts();assert len(after_create['journals'])==len(before['journals'])+1 and all(after_create['journals'][k]==v for k,v in before['journals'].items())
 assert Decimal(after_create['stock'][0])==Decimal(before['stock'][0])+2 and int(after_create['stock'][1])==int(before['stock'][1])+26000
 assert api('status_create','status_retur_api74',command)==ack;assert facts()==after_create
 equivalent=copy.deepcopy(command);equivalent['input']['items'][0]['quantity']='2.000000';equivalent['reason']=equivalent['reason'].replace('\n','\r\n');equivalent['input']['fiscal_evidence']=dict(reference='',document_on='',confirmed=False)
 assert api('status_native_normalization','status_retur_api74',equivalent)==ack;assert facts()==after_create
 bad=copy.deepcopy(command);bad['input']['items'][0]['quantity']='3';reject('status_wrong_quantity','status_retur_api74',bad)
 bad=copy.deepcopy(command);bad['fingerprint']='f'*64;reject('status_wrong_fingerprint','status_retur_api74',bad)
 bad=copy.deepcopy(command);bad['input']['fiscal_evidence']=dict(reference='Different external reference',document_on='',confirmed=False);reject('status_nonempty_fiscal_is_not_null','status_retur_api74',bad)
 assert api('create_exact_replay','simpan_retur_api74',command,True)==ack;assert facts()==after_create
 edit=copy.deepcopy(command);edit.update(request_id=str(uuid.uuid4()),revision=1,action='update',reason='Perbaikan jumlah kembali');edit.pop('fingerprint');edit['input']['items'][0]['quantity']='1';r['edit_command']=edit;save()
 pre=api('edit_preview','pratinjau_retur_api74',edit);assert pre['before']['quantity']=='2'and pre['after']['quantity']=='1'and pre['delta']['quantity']=='-1'and pre['remaining_after']=='3';edit['fingerprint']=pre['fingerprint'];updated=api('edit','simpan_retur_api74',edit,True);assert updated['revision']==2
 delete=copy.deepcopy(edit);delete.update(request_id=str(uuid.uuid4()),revision=2,action='delete',reason='Transaksi retur tidak terjadi');delete.pop('fingerprint');r['delete_command']=delete;save()
 pre=api('delete_preview','pratinjau_retur_api74',delete);assert pre['before']['quantity']=='1'and pre['after']['quantity']=='0'and pre['after']['gross_minor']=='0'and pre['remaining_after']=='4';delete['fingerprint']=pre['fingerprint'];deleted=api('delete','simpan_retur_api74',delete,True);assert deleted['revision']==3
 final=facts();assert final['stock']==before['stock']and final['ledger']==before['ledger']and len(final['journals'])==len(before['journals'])+4 and all(final['journals'][k]==v for k,v in before['journals'].items())
 assert api('create_status_after_delete','status_retur_api74',command)==ack
 assert api('edit_status_after_delete','status_retur_api74',edit)==updated
 assert api('delete_status','status_retur_api74',delete)==deleted
 assert api('old_create_replay_after_delete','simpan_retur_api74',command,True)==ack
 assert facts()==final
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');assert c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))x').fetchone()==(0,)
 r.update(status='PASS_ACTUAL_TYPED_API_LIFECYCLE_EXACT_STATUS_AND_REPLAY',after=final,current=None);save();print(json.dumps({k:v for k,v in r.items()if k in ['status','full_ci','beta_touched','http_browser_tested','limits']}))
except BaseException as e:r.update(status='STOP_RECONCILE_API_LIFECYCLE_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
'''
s=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text());payload=dict(company=s['steps']['identity']['company'],shipment=s['ids']['shipment'],product=s['ids']['product'])
o.write_text(json.dumps(dict(status='INTENT_NEW_API_LIFECYCLE',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=120);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-lifecycle.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k in ['status','current','error_type','error','full_ci','beta_touched','http_browser_tested','limits']}));raise SystemExit(x.returncode)
