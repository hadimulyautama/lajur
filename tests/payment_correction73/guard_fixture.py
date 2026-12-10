"""Reuse the completed owned restore clone for targeted account/period guards.
Only fixture setup toggles its own account/period facts, with no ACL change.
Business calls use genuine TLS A, never owner/SET ROLE. Active browser v4 untouched.
"""
import copy,json,os,subprocess,uuid,sys,hashlib
from client import Client,ROOT,DOCKER,literal
F=ROOT/'docs/qa/payment_correction73';out=F/'ACCOUNT-PERIOD-GUARDS-v4.json';resume=sys.argv[1:]==['--resume'];assert sys.argv[1:]in([],['--resume'])
assert out.exists()if resume else not out.exists()
setup=json.loads((F/'SEALED-INSTALL-v4.json').read_text());assert setup['status']=='PASS_SEALED73_BACKUP_RESTORE_INSTALL'
c=Client();assert c.manifest['database']==setup['database'];live_db=c.manifest['database'];c.manifest['database']=setup['restore_database'];db=c.manifest['database'];assert db.startswith('uji_lajur_payment73_')and db.endswith('_v4_restore')
if not resume:assert c.image()['journals']==setup['restored']['journals']
identity=c.sql("SELECT jsonb_build_object('db',current_database(),'session',session_user,'effective',current_user,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'module',lajur.registri_koreksi_pembayaran73());");assert identity['module']==setup['module'][1]and identity['session']==identity['effective']=='lajur_pilot_a'and identity['tls']
first=json.loads((F/'SEALED-v4-FIRST-LIFECYCLE.json').read_text());source=first['source'];invoice=source['source']['document_id'];company=c.identity['company'];day=source['date'];pay=str(uuid.uuid4());key=str(uuid.uuid4())
r=dict(status='INTENT_ACCOUNT_PERIOD_GUARDS',database=db,active_runtime_database_untouched=live_db,module=setup['module'],before=c.image(),steps=[],beta_touched=False,acl_changes=False,identity=identity,payment_id=pay)
if resume:
 previous=out.read_bytes();r=json.loads(previous);assert r['status']=='STOP_RECONCILE_GUARD_FIXTURE'and r['database']==db and r['after_seed']==c.image()and r['payment_id']
 history=out.with_name('ACCOUNT-PERIOD-GUARDS-v4-HISTORY-'+hashlib.sha256(previous).hexdigest()[:12]+'.json');assert not history.exists();history.write_bytes(previous)
 pay=r['payment_id'];r.update(status='RESUMED_EXISTING_ACK_NO_SEED_REPLAY',prior_receipt=history.name)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def owner(q):
 assert db==setup['restore_database']
 x=subprocess.run(DOCKER+['exec','-i','-u','postgres',c.manifest['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],input=q,text=True,capture_output=True,timeout=15)
 if x.returncode:raise RuntimeError(x.stderr[-1600:])
 return x.stdout.strip()
def principal(q,name,expected_error=None):
 s=dict(name=name,status='INTENT_NOT_RETRIED');r['steps'].append(s);save();role='lajur_pilot_a';conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+db+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
 x=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',c.manifest['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=q,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=20)
 s.update(exit=x.returncode,stdout=x.stdout,stderr=x.stderr);save()
 if expected_error:
  assert x.returncode!=0 and expected_error in x.stderr,x.stderr;s['status']='PASS_REJECTED';save();return
 assert x.returncode==0,x.stderr;s.update(status='ACK_OBSERVED',ack=json.loads(x.stdout));save();return s['ack']
save()
try:
 assert owner("SELECT count(*)FROM pg_stat_activity WHERE datname="+literal(db)+"AND backend_type='client backend'AND pid<>pg_backend_pid()")=='0'
 args=[literal(pay)+'::uuid',literal(invoice)+'::uuid',literal(day)+'::date',literal('1120'),'100000',literal('Guard73 seed')]
 seed="WITH snap AS(SELECT lajur.snapshot_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_pembayaran_pembelian("+','.join([args[0],args[1],literal(key)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",*args[2:]])+"))FROM snap;"
 if not resume:
  principal(seed,'one_public_seed');r['after_seed']=c.image();save()
 base=dict(company_id=company,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=pay,revision=1,kind='single_payment',action='update',reason='Guard akun dan periode',fingerprint=None,input=dict(supplier_id=source['supplier']['value'],date=day,amount_minor='90000',cash_account='1110',reference='',allocations=[dict(source=source['source'],amount_minor='90000')]))
 valid=c.correction('preview',base);assert valid['kind']=='single_payment';r['valid_before_setup']=valid;save()
 query=dict(company_id=company,id=invoice,document_kind=None,account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
 ap=source['payable_account']['value']
 for name,target,error in[('original_cash_archived','1120','rekening kas/bank aktif'),('original_ap_archived',ap,'rekening kas/bank aktif'),('original_period_closed',None,'periode terbuka')]:
  entry=dict(name=name,status='INTENT_FIXTURE_ONLY_SETUP');r['steps'].append(entry);save()
  if target:
   changed=c.sql("SELECT to_jsonb(lajur.ubah_rekening(kode,nama,kategori,saldo_normal,induk_kode,false))FROM lajur.rekening WHERE kode="+literal(target)+"AND aktif");assert changed==target
   assert c.sql("SELECT to_jsonb(aktif)FROM lajur.rekening WHERE kode="+literal(target))is False
  else:
   changed=owner("UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id="+literal(company)+"::uuid AND "+literal(day)+"::date BETWEEN awal AND akhir AND terbuka RETURNING id");assert len(changed.splitlines())==1 and changed
  entry.update(status='FIXTURE_SETUP_ACK',changed_key=changed);save();before=c.image()
  d=c.read('detail',id=pay);assert not d['actions']['update']['allowed']and not d['actions']['delete']['allowed'];entry['actions']=d['actions'];save()
  history=c.sql("SELECT lajur.baca_penyelesaian_pembelian69('payments_compat71',"+literal(json.dumps(query))+"::jsonb)")
  row=next(x for x in history['items']if x['id']==pay);assert row['single']['can_update']is False and row['single']['can_delete']is False;entry['history_actions']=row['single'];save()
  for action in('update','delete'):
   body=copy.deepcopy(base);body.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),action=action,input=None if action=='delete'else body['input'])
   for operation in('preview','apply'):
    body['fingerprint']=None if operation=='preview'else valid['fingerprint']
    func='pratinjau_uang_pemasok71'if operation=='preview'else'simpan_uang_pemasok71'
    principal('SELECT lajur.'+func+'('+literal(json.dumps(body))+'::jsonb)',name+'_'+action+'_'+operation,expected_error=error)
    assert c.image()==before
  # Restore only the exact setup fact in the disposable clone, not business history.
  if target:assert c.sql("SELECT to_jsonb(lajur.ubah_rekening(kode,nama,kategori,saldo_normal,induk_kode,true))FROM lajur.rekening WHERE kode="+literal(target)+"AND NOT aktif")==target
  else:assert owner("UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id="+literal(company)+"::uuid AND id="+literal(changed)+"::uuid AND NOT terbuka RETURNING id")==changed
  assert c.image()==before;entry['setup_restored']=True;save()
 assert c.correction('preview',base)['kind']=='single_payment'
 r.update(status='PASS_ARCHIVED_CASH_AP_CLOSED_PERIOD_PREVIEW_APPLY_PARITY',after=c.image(),live_db_untouched=True);save();print(json.dumps(dict(status=r['status'],cases=3,negative_operations=12,fixture_only=True)))
except BaseException as e:r.update(status='STOP_RECONCILE_GUARD_FIXTURE',error=str(e),after_error=c.image());save();raise
