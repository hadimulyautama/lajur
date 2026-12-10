"""Independent negative QA through public facades on exact sealed v3.
No schema/GRANT/source changes, no Beta, no role switching. B is leased by
root for this run. A small public payment C changes the shared balance and
is reversed publicly, so stale fingerprint is distinct from stale revision.
"""
import copy,json,os,subprocess,uuid
from datetime import date,timedelta
from client import Client,ROOT,DOCKER,literal
c=Client();assert c.manifest['database']=='uji_lajur_payment73_121667e2fb53_v3'
SEALED='121667e2fb5330c2b64907cb679ff781ca6628c0d4431fb751873edfe7482c8f'
assert c.sql('SELECT to_jsonb(lajur.registri_koreksi_pembayaran73());')==SEALED
F=ROOT/'docs/qa/payment_correction73';out=F/'BANK-NEGATIVE-SEALED73.json';assert not out.exists(),'Reconcile previous receipt before rerunning any mutation'
first=json.loads((F/'SEALED-v3-FIRST-LIFECYCLE.json').read_text());complete=json.loads((F/'SEALED-v3-COMPLETE-LIFECYCLE.json').read_text());assert complete['status']=='PASS_TWO_CORRECTIONS_DELETE_REPLAY_NUMBER_LINEAGE_AND_LEGACY_HOLD'
B=first['seed_ids']['b'];d=c.read('detail',id=B);assert d['summary']['revision']==1 and d['input']['amount_minor']=='100000'and d['input']['cash_account']=='1120'
source=d['input']['allocations'][0]['source'];invoice=source['document_id'];supplier=d['input']['supplier_id'];m=c.manifest
r=dict(status='INTENT_NEGATIVE_SEALED73',database=m['database'],source_module73=SEALED,payment_b=B,beta_touched=False,full_ci=False,steps=[],current=None,limits=['Public facade SQL, not HTTP/browser','No public period-closing entry was found; closed-period case is pending root-provided authorized fixture','Readonly transaction is not a viewer-role RBAC proof'])

def save():out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
def image(who='a'):
 return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'payments',(SELECT count(*)FROM lajur.pembayaran_pembelian),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'cash_ap',(SELECT jsonb_object_agg(z.akun,z.saldo::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)saldo FROM lajur.baris_jurnal WHERE akun IN('1110','1120','1130','2100')GROUP BY akun)z));",who)
def command(amount='90000'):
 p=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=B,revision=1,kind='single_payment',action='update',reason='QA negatif sealed73',fingerprint=None,input=copy.deepcopy(d['input']))
 p['input'].update(amount_minor=amount,reference='QA sealed73 koreksi');p['input']['allocations'][0]['amount_minor']=amount;return p

def sqlcall(fn,body):
 assert fn in('pratinjau_uang_pemasok71','simpan_uang_pemasok71')
 return 'SELECT lajur.'+fn+'('+literal(json.dumps(body))+'::jsonb);'
def run(name,sql,*,reject=None,who='a',read_only=False,expected_acks=None):
 before=image(who);entry=dict(name=name,sql=sql,who=who,read_only_transaction=read_only,status='INTENT_NOT_RETRIED',before=before);r['steps'].append(entry);r['current']=name;save()
 role='lajur_pilot_'+who;conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
 q=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-v','VERBOSITY=verbose','-d',conn],input=('BEGIN READ ONLY;\n'if read_only else'BEGIN;\n')+sql+'\nSET CONSTRAINTS ALL IMMEDIATE;COMMIT;\n',text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
 rows=[]
 for line in q.stdout.splitlines():
  if line.strip():rows.append(json.loads(line))
 entry.update(exit=q.returncode,stdout=q.stdout,stderr=q.stderr,acks=rows);save()
 entry['after']=image(who);save()
 if reject:
  expected=(reject,)if isinstance(reject,str)else reject
  assert q.returncode!=0 and all(text in q.stderr for text in expected),q.stderr
  assert entry['after']==before
  entry['status']='EXPECTED_REJECTION_STATE_IDENTICAL'
 else:
  assert q.returncode==0,q.stderr
  if expected_acks is not None:assert len(rows)==expected_acks,rows
  entry['status']='COMMIT_ACK_OBSERVED'
 r['current']=None;save();return entry

try:
 r['before']=image();r['before_detail']=d;r['company_b']=c.sql("SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'session',session_user,'effective',current_user)FROM lajur.konteks()k;",'b');r['before_company_b']=image('b');save()
 base=command();preview=c.correction('preview',base);base['fingerprint']=preview['fingerprint'];r['original_command']=base;r['original_preview']=preview;save()
 p=command();p['input']['date']=(date.fromisoformat(p['input']['date'])-timedelta(days=1)).isoformat();run('forbidden_original_date',sqlcall('pratinjau_uang_pemasok71',p),reject=('P0003','tanggal pembayaran asal harus tetap'))
 other=next(x for x in c.read('invoices',supplier_id=supplier,per_page=100)['items']if x['source']['document_id']!=invoice)
 p=command();p['input']['allocations'][0]['source']=other['source'];run('forbidden_invoice_change',sqlcall('pratinjau_uang_pemasok71',p),reject=('P0003','tagihan, versi dan tanggal pembayaran asal harus tetap'))
 p=command();p['input']['allocations'][0]['source']['version_id']=str(uuid.uuid4());run('forbidden_source_version',sqlcall('pratinjau_uang_pemasok71',p),reject=('P0003','tagihan, versi dan tanggal pembayaran asal harus tetap'))
 p=command();p['input']['supplier_id']=str(uuid.uuid4());run('forbidden_supplier_change',sqlcall('pratinjau_uang_pemasok71',p),reject=('P0003','Pemasok, tagihan'))
 current_invoice=next(x for x in c.read('invoices',supplier_id=supplier,per_page=100)['items']if x['source']['document_id']==invoice)
 capacity=int(current_invoice['remaining_minor'])+int(d['input']['amount_minor']);p=command(str(capacity+1));run('overcapacity_single_invoice',sqlcall('pratinjau_uang_pemasok71',p),reject=('P0003','melebihi kapasitas tagihan'))
 run('wrong_tenant_command',sqlcall('simpan_uang_pemasok71',base),reject=('P0002',),who='b')
 query=dict(company_id=r['company_b']['company'],id=B,supplier_id=None,document_kind=None,q='',page=1,per_page=20)
 run('wrong_tenant_detail','SELECT lajur.baca_uang_pemasok71('+literal('detail')+','+literal(json.dumps(query))+'::jsonb);',reject=('P0002',),who='b')
 run('readonly_transaction_cannot_apply',sqlcall('simpan_uang_pemasok71',base),reject=('25001','READ COMMITTED'),read_only=True)
 r['role_acl']=c.sql("SELECT jsonb_build_object('identity_preview',has_function_privilege('lajur_pilot_identity','lajur.pratinjau_uang_pemasok71(jsonb)','EXECUTE'),'identity_apply',has_function_privilege('lajur_pilot_identity','lajur.simpan_uang_pemasok71(jsonb)','EXECUTE'),'audit_insert',has_table_privilege('lajur.koreksi_pembayaran73','INSERT'));")
 r['viewer_role_status']='NOT_AVAILABLE_NO_NEW_GRANTS';r['closed_period_status']='PENDING_AUTHORIZED_ROOT_FIXTURE';save();assert not any(r['role_acl'].values())
 # C is a public payment that changes only balance/history while B remains revision1.
 C=str(uuid.uuid4());ckey=str(uuid.uuid4());r['payment_c']=dict(id=C,key=ckey,amount_minor=10000);save()
 args=[literal(C)+'::uuid',literal(invoice)+'::uuid',literal(d['input']['date'])+'::date',literal('1130'),'10000',literal('QA73 stale fingerprint setup C')]
 create_c="WITH snap AS(SELECT lajur.snapshot_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_pembayaran_pembelian("+','.join([args[0],args[1],literal(ckey)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",*args[2:]])+"))FROM snap;"
 e=run('create_balance_change_c',create_c,expected_acks=1);assert e['acks']==[C];assert e['after']['journals']==e['before']['journals']+1
 assert c.read('detail',id=B)['summary']['revision']==1
 run('stale_fingerprint_active_revision_unchanged',sqlcall('simpan_uang_pemasok71',base),reject=('P0003','Pembayaran, sisa, rekening atau periode berubah'))
 inverse=str(uuid.uuid4());ikey=str(uuid.uuid4());r['payment_c'].update(inverse=inverse,inverse_key=ikey);save()
 args=[literal(inverse)+'::uuid',literal(invoice)+'::uuid',literal(C)+'::uuid',literal('Selesai setup stale fingerprint C')]
 delete_c="WITH snap AS(SELECT lajur.snapshot_hapus_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_hapus_pembayaran_pembelian("+','.join([args[0],args[1],args[2],literal(ikey)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",args[3]])+"))FROM snap;"
 e=run('delete_setup_c',delete_c,expected_acks=1);assert e['acks']==[inverse]
 assert image()['cash_ap']==r['before']['cash_ap']and image()['stock']==r['before']['stock']
 # A late SQL error after both canonical legs and forced constraints must roll back.
 late=command('85000');pv=c.correction('preview',late);late['fingerprint']=pv['fingerprint'];r['late_command']=late;save()
 e=run('late_error_after_inverse_and_replacement',sqlcall('simpan_uang_pemasok71',late)+'SET CONSTRAINTS ALL IMMEDIATE;SELECT 1/0;',reject=('22012','division by zero'))
 assert len(e['acks'])==1 and e['acks'][0]['event_id']==late['event_id']
 q=dict(company_id=c.identity['company'],id=late['request_id'],supplier_id=None,document_kind=None,q='',page=1,per_page=20)
 run('late_request_absent_after_rollback','SELECT lajur.baca_uang_pemasok71('+literal('request')+','+literal(json.dumps(q))+'::jsonb);',reject=('P0002',))
 # One committed correction creates an active revision2 for a real stale-revision test.
 setup=command();pv=c.correction('preview',setup);setup['fingerprint']=pv['fingerprint'];r['setup_correction']=setup;save()
 e=run('valid_setup_active_revision2',sqlcall('simpan_uang_pemasok71',setup),expected_acks=1);assert e['acks'][0]['revision']==2
 stale=command('80000');stale['fingerprint']=base['fingerprint'];r['stale_revision_command']=stale;save()
 run('stale_revision_active_document',sqlcall('simpan_uang_pemasok71',stale),reject=('P0003','Pembayaran berubah atau sudah dihapus'))
 final=image();r['final']=final;r['final_detail']=c.read('detail',id=B);r['final_history']=c.read('history',id=B);r['final_invoice']=next(x for x in c.read('invoices',supplier_id=supplier,per_page=100)['items']if x['source']['document_id']==invoice);r['final_company_b']=image('b');save()
 assert final['journals']==r['before']['journals']+4 and final['payments']==r['before']['payments']+4 and final['stock']==r['before']['stock']
 assert int(final['cash_ap']['1120'])-int(r['before']['cash_ap']['1120'])==10000
 assert int(final['cash_ap']['2100'])-int(r['before']['cash_ap']['2100'])==-10000
 assert all(final['cash_ap'][a]==r['before']['cash_ap'][a]for a in ['1110','1130'])
 assert r['final_detail']['summary']['status']=='active'and r['final_detail']['summary']['revision']==2 and r['final_detail']['input']['amount_minor']=='90000'
 assert r['final_invoice']['paid_minor']=='90000'and r['final_invoice']['remaining_minor']=='3160000'and r['final_company_b']==r['before_company_b']
 assert c.sql('SELECT to_jsonb(lajur.registri_koreksi_pembayaran73());')==SEALED
 r.update(status='PASS_SEALED73_NEGATIVE_GUARDS_STALE_FINGERPRINT_REVISION_LATE_ROLLBACK',current=None,cleanup='C reversed through public27; B active revision2 amount90000/account1120; no other intended financial change',late_failure_limit='Failure after inverse+replacement and forced constraints, not injected between the two legs');save();print(json.dumps(dict(status=r['status'],cases=len(r['steps']),journals_added=4,stock_unchanged=True,company_b_unchanged=True,closed_period='PENDING_AUTHORIZED_FIXTURE')))
except BaseException as error:
 r.update(status='STOP_RECONCILE_SEALED73_NEGATIVE',error=str(error));save()
 try:r['observed_after_stop']=dict(financial=image(),detail=c.read('detail',id=B));save()
 except BaseException as read_error:r['reconcile_read_error']=str(read_error);save()
 raise
