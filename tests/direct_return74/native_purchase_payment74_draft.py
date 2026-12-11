"""QA-only draft: public payment27 PAY + reversal on an owned invoice.
Default prints the plan. Root reviews, drains the fixture, then explicitly runs.
Only an archived, hash-verified synthetic invoice is eligible. No new invoice,
private business EXECUTE, owner writes, GRANT, manual prelock or write retries.
"""
from pathlib import Path
import argparse,hashlib,json,re,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
a=argparse.ArgumentParser();a.add_argument('--run-owned-fixture',action='store_true');a.add_argument('--receipt-tag',default='1');args=a.parse_args()
assert re.fullmatch('[a-z0-9-]{1,24}',args.receipt_tag)
if not args.run_owned_fixture:
 print(json.dumps(dict(status='PLAN_ONLY_NOT_EXECUTED',public_interfaces=['snapshot_pembayaran_pembelian','simpan_pembayaran_pembelian','snapshot_hapus_pembayaran_pembelian','simpan_hapus_pembayaran_pembelian'],scope='one owned existing invoice, PAY/reversal exact-key overlap, replay/collision/tenant, stock/tax/AP',private_business_execute=False,new_source_setup=False,full_ci=False,beta_touched=False)));raise SystemExit(0)
m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
final=json.loads((Q/'INTEGRATED74-FINAL-APPLY.json').read_text());assert final['status']=='PASS_OWNED_FINAL_DELTA_APPLY'and final['operation']==m['operation']
# This source was created in the owned synthetic72/73 lineage. Never choose a
# convenient invoice from another tenant/run or blindly scan an existing Beta.
archive_manifest_path=W/'docs/qa/payment_correction73/EVIDENCE-ARCHIVE-MANIFEST.json';am=json.loads(archive_manifest_path.read_text());archive=Path(am['archive_path'])
assert am['status']=='PASS_BYTE_VERIFIED_PRIVATE_QA_CHECKPOINT_ARCHIVE'and hashlib.sha256(archive.read_bytes()).hexdigest()==am['archive_sha256']
member='SEALED-v4-FIRST-LIFECYCLE.json'
with tarfile.open(archive)as tf:
 proof_bytes=tf.extractfile(member).read()
assert hashlib.sha256(proof_bytes).hexdigest()==am['files'][member]['sha256']
proof=json.loads(proof_bytes);assert proof['status']=='PASS_PUBLIC_FIRST_CORRECTION_FORCED_CONSTRAINT_REPLAY'
source=proof['source'];assert source['source']['scope']=='direct_goods'and source['source']['revision']==1
assert source['source']['version_id']==source['source']['document_id']and int(source['gross_minor'])>100
bridge=(W/'backend/migrations/0074_financial_replay_bridge.sql').read_text();rows=json.loads(bridge.split('$payload_replay74$')[1])if '$payload_replay74$'in bridge else None
if rows is None:
 # The reviewed bridge uses a closed JSON payload, not runtime SQL discovery.
 for delimiter in re.findall(r'(\$[A-Za-z_0-9]+\$)',bridge):
  try:parsed=json.loads(bridge.split(delimiter)[1])
  except(ValueError,IndexError):continue
  if isinstance(parsed,list)and parsed and all(isinstance(x,dict)and'signature'in x for x in parsed):rows=parsed;break
assert rows is not None
entry,=[x for x in rows if x['signature']=='lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)']
writer_sha=hashlib.sha256(entry['new'].encode()).hexdigest()
o=Q/('PAYMENT74-NATIVE-PURCHASE-'+args.receipt_tag+'.json');assert not o.exists(),'Read existing parent/child receipts; no uncertain financial retry'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Id']==m['container']and meta['Config']['Labels']=={'lajur.owner':'root','lajur.fixture':'synthetic','lajur.operation':m['operation']}
assert meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
CHILD=r'''
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event,RLock
from decimal import Decimal
import hashlib,json,sys,time,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/('native-payment74-purchase-'+p['tag']+'.json');assert not out.exists()
auth=json.loads((root/'auth.private.json').read_text());pin=p['source'];invoice=pin['source']['document_id'];lock=RLock()
r=dict(status='INTENT_NATIVE_PURCHASE_PAY_REVERSE',operation=p['operation'],steps={},intents=[],current=None,full_ci=False,beta_touched=False,source_provenance=p['provenance'],scope='single_payment27 PAY and original-date reversal only',limits=['Not HTTP/browser','No new invoice/tax/stock writer','Not service/Sales receipt bridge proof'])
def save():
 with lock:out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def staff(who='a'):
 role='lajur_pilot_'+who
 return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True,options='-c statement_timeout=12000 -c lock_timeout=10000')
owner=psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True,options='-c default_transaction_read_only=on -c statement_timeout=12000')
def facts():
 with owner.transaction():
  owner.execute('SET TRANSACTION READ ONLY');tables={}
  for(name,)in owner.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   data=owner.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=dict(count=len(data),sha256=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest())
  sequences=[]
  for(name,)in owner.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename"):
   sequences.append([name,*owner.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone()])
  return dict(tables=tables,sequences=sequences)
def journals():
 return {str(i):h for i,h in owner.execute("SELECT j.id,md5(jsonb_build_object('header',to_jsonb(j),'lines',(SELECT jsonb_agg(to_jsonb(b)ORDER BY b.urutan)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)))::text)FROM lajur.jurnal j ORDER BY j.id")}
def intent(label,query,values):
 with lock:
  assert not any(x['label']==label for x in r['intents']);r['current']=label;rec=dict(label=label,state='INTENT_BEFORE_SOLE_CALL',query=query,args=list(values));r['intents'].append(rec);save();return rec
def read(c,query,values=()):
 with c.transaction():c.execute('SET TRANSACTION READ ONLY');return c.execute(query,values).fetchone()[0]
def unchanged(label,c,query,values,*,expected=None,reject=False,states=('P0003',)):
 before=facts();rec=intent(label,query,values)
 try:v=c.execute(query,values).fetchone()[0]
 except psycopg.Error as e:
  rec.update(state='DEFINITE_SERVER_ERROR',sqlstate=e.sqlstate,message=e.diag.message_primary);save();assert reject and e.sqlstate in states,(label,e.sqlstate)
 else:rec.update(state='COMMIT_ACK_OBSERVED',result=v);save();assert not reject and str(v)==str(expected),(label,v)
 assert facts()==before,label+': facts/sequences changed';r['steps'][label]=dict(all_business_facts_sequences_exact=True);r['current']=None;save()
def dual(c,label,query,values):
 # Native first writer owns its normal locks. Keep its first result uncommitted,
 # observe the genuine second writer waiting, commit first, drain both outcomes.
 rec=intent(label,query,values);ready=Event();state={}
 def second():
  with staff()as other:
   state['pid']=other.execute('SELECT pg_backend_pid()').fetchone()[0];ready.set()
   try:v=other.execute(query,values).fetchone()[0]
   except BaseException as e:
    with lock:rec['second']=dict(state='STOP_RECONCILE_NO_RETRY',error_type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None));save()
    raise
   with lock:rec['second']=dict(state='COMMIT_ACK_OBSERVED',result=v);save()
   return v
 with ThreadPoolExecutor(max_workers=1)as pool:
  with c.transaction():
   first_pid=c.execute('SELECT pg_backend_pid()').fetchone()[0];v=c.execute(query,values).fetchone()[0];rec['first']=dict(state='RESULT_BEFORE_COMMIT',result=v,pid=first_pid);rec['second']=dict(state='INTENT_BEFORE_SECOND_EXACT_CALL');save();future=pool.submit(second)
   assert ready.wait(5),'Second writer did not start; reconcile outcomes';blocked=None;deadline=time.monotonic()+5
   while time.monotonic()<deadline:
    row=owner.execute('SELECT pg_blocking_pids(pid),wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s',(state['pid'],)).fetchone()
    if row and first_pid in row[0]:blocked=dict(first_pid=first_pid,second_pid=state['pid'],blockers=row[0],wait_event_type=row[1],wait_event=row[2]);break
    if future.done():break
    time.sleep(.03)
   rec['observed_overlap']=blocked;save()
  rec['first']['state']='COMMIT_ACK_OBSERVED';save();other=future.result(timeout=15)
 assert str(v)==str(other),'Matching requests returned different receipts'
 assert blocked,'Outcomes are known but real overlap was not proven; do not repeat automatically'
 rec.update(state='TWO_MATCHING_COMMIT_ACKS_ONE_OBSERVED_LOCK_WAIT',result=v);r['steps'][label]=dict(result=v,overlap=blocked);r['current']=None;save();return str(v)
PAY='SELECT lajur.simpan_pembayaran_pembelian(%s::uuid,%s::uuid,%s::uuid,%s::text,%s::date,%s::text,%s::bigint,%s::text)'
REV='SELECT lajur.simpan_hapus_pembayaran_pembelian(%s::uuid,%s::uuid,%s::uuid,%s::uuid,%s::text,%s::text)'
PREVIEW="SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembayaran_pembelian(%s::uuid,%s::uuid,%s::date,%s::text,%s::bigint,%s::text)s)x"
INVERSE="SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_hapus_pembayaran_pembelian(%s::uuid,%s::uuid,%s::uuid,%s::text)s)x"
def current_invoice(c,t):
 q=dict(company_id=t,id=None,supplier_id=pin['supplier']['value'],document_kind=None,q=pin['number'],page=1,per_page=100)
 data=read(c,"SELECT lajur.baca_uang_pemasok71('invoices',%s)",(Jsonb(q),));matches=[v for v in data['items']if v['source']['document_id']==invoice]
 if len(matches)!=1:return None
 return matches[0]
def invariants(c,t):
 return read(c,"SELECT jsonb_build_object('stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'gl',(SELECT coalesce(jsonb_object_agg(akun,n::text),'{}')FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal WHERE perusahaan_id=%s GROUP BY akun)x),'tax',(SELECT md5(jsonb_build_array((SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')FROM lajur.pajak x),(SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')FROM lajur.versi_pajak x))::text)),'source',(SELECT md5(to_jsonb(x)::text)FROM lajur.pembelian_barang_stok x WHERE id=%s),'source_items',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.item_pembelian_barang_stok x WHERE dokumen_id=%s))",(t,invoice,invoice))
def vector(c,id):
 rows=c.execute('SELECT akun,sum(debit::numeric-kredit::numeric)FROM lajur.baris_jurnal WHERE jurnal_id=%s GROUP BY akun ORDER BY akun',(id,)).fetchall();return {k:Decimal(v)for k,v in rows}
save()
try:
 # No worker/runtime/other tester may write this finite proof's disposable DB.
 assert owner.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,),'Drain owned lab before QA; no financial action attempted'
 assert owner.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
 with staff()as a,staff('b')as b:
  identity=read(a,"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'effective',current_user,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'registry',lajur.registri_inti_keuangan74())FROM lajur.konteks()k")
  assert identity['session']==identity['effective']=='lajur_pilot_a'and identity['tls']is True and identity['registry']==p['module_sha256'];t=identity['company'];day=identity['today'];r['identity']=identity;save()
  assert a.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid='lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)'::regprocedure").fetchone()==(p['writer_sha256'],)
  assert not a.execute("SELECT has_function_privilege(current_user,'lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)','EXECUTE')").fetchone()[0]
  baseline=facts();old_journals=journals();src=current_invoice(a,t)
  if src is None:
   r.update(status='HOLD_PINNED_OWNED_INVOICE_UNAVAILABLE_NO_WRITES',financial_write_attempts=0);assert facts()==baseline;save();print(json.dumps(r,default=str));raise SystemExit(0)
  assert src['source']==pin['source']and src['supplier']['value']==pin['supplier']['value']and src['number']==pin['number']and src['date']==pin['date']and src['gross_minor']==pin['gross_minor']and src['payable_account']['value']==pin['payable_account']['value']
  query=dict(company_id=t,id=None,supplier_id=None,document_kind=None,q='',page=1,per_page=100)
  choices=read(a,"SELECT lajur.baca_uang_pemasok71('accounts',%s)",(Jsonb(query),));cash=next((x['value']for x in choices['items']if x['value']=='1110'),None)
  if not cash or Decimal(src['remaining_minor'])<100:
   r.update(status='HOLD_OWNED_SOURCE_CAPACITY_OR_CASH_UNAVAILABLE_NO_WRITES',financial_write_attempts=0);assert facts()==baseline;save();print(json.dumps(r,default=str));raise SystemExit(0)
  assert a.execute('SELECT lajur.periode_jurnal_manual35(%s::date)',(day,)).fetchone()==(True,)
  protected=invariants(a,t);r.update(source=src,before=baseline,protected_before=protected);save()
  ids={k:str(uuid.uuid4())for k in ['payment','pay_key','reversal','reverse_key','other_invoice']};r['ids']=ids;save();amount=100;ap=src['payable_account']['value'];ref='Pembayaran pembanding inti74';reverse_ref='Pembalik pembayaran pembanding inti74'
  preview=read(a,PREVIEW,(ids['payment'],invoice,day,cash,amount,ref));s=preview['snapshot'];assert Decimal(s['sisa_sebelum'])==Decimal(src['remaining_minor'])and Decimal(s['sisa_sesudah'])==Decimal(src['remaining_minor'])-amount;assert facts()==baseline;r['steps']['payment_preview']=preview;save()
  pay_values=(ids['payment'],invoice,ids['pay_key'],preview['fingerprint'],day,cash,amount,ref)
  pay=dual(a,'purchase_pay_overlap',PAY,pay_values);assert pay==ids['payment']
  after_pay=facts();paid_journals=journals();assert len(paid_journals)==len(old_journals)+1 and all(paid_journals.get(k)==v for k,v in old_journals.items());assert vector(a,pay)=={cash:Decimal(-amount),ap:Decimal(amount)}
  pay_source=current_invoice(a,t);assert Decimal(pay_source['remaining_minor'])==Decimal(src['remaining_minor'])-amount and Decimal(pay_source['paid_minor'])==Decimal(src['paid_minor'])+amount and pay_source['allocated_minor']==src['allocated_minor']
  paid=invariants(a,t);assert all(paid[k]==protected[k]for k in ['stock','tax','source','source_items'])
  expected={k:Decimal(v)for k,v in protected['gl'].items()};expected[ap]=expected.get(ap,Decimal(0))+amount;expected[cash]=expected.get(cash,Decimal(0))-amount;assert {k:Decimal(v)for k,v in paid['gl'].items()}==expected
  unchanged('payment_explicit_replay',a,PAY,pay_values,expected=pay)
  unchanged('payment_changed_amount',a,PAY,(*pay_values[:6],amount+1,ref),reject=True)
  unchanged('payment_changed_invoice',a,PAY,(ids['payment'],ids['other_invoice'],*pay_values[2:]),reject=True)
  unchanged('payment_other_company',b,PAY,pay_values,reject=True,states=('P0002','P0003','42501'))
  inverse=read(a,INVERSE,(ids['reversal'],invoice,pay,reverse_ref));s=inverse['snapshot'];assert s['jenis']=='balik'and s['tanggal']==day and Decimal(s['jumlah'])==amount and Decimal(s['sisa_sesudah'])==Decimal(src['remaining_minor']);assert facts()==after_pay;r['steps']['reverse_preview']=inverse;save()
  reverse_values=(ids['reversal'],invoice,pay,ids['reverse_key'],inverse['fingerprint'],reverse_ref)
  reverse=dual(a,'purchase_reverse_overlap',REV,reverse_values);assert reverse==ids['reversal']
  final_journals=journals();assert len(final_journals)==len(old_journals)+2 and all(final_journals.get(k)==v for k,v in old_journals.items());assert vector(a,reverse)=={cash:Decimal(amount),ap:Decimal(-amount)}
  final_source=current_invoice(a,t);assert final_source==src;assert invariants(a,t)==protected
  unchanged('reverse_explicit_replay',a,REV,reverse_values,expected=reverse)
  unchanged('reverse_changed_reference',a,REV,(*reverse_values[:-1],reverse_ref+' berbeda'),reject=True)
  unchanged('reverse_other_company',b,REV,reverse_values,reject=True,states=('P0002','P0003','42501'))
  unchanged('payment_replay_after_reversal',a,PAY,pay_values,expected=pay)
  r.update(status='PASS_NATIVE_PURCHASE_PAY_REVERSE_OVERLAP_REPLAY_COLLISIONS',current=None,new_journals=2,old_journal_hashes_exact=True,stock_tax_source_exact=True,payable_restored=True,after=facts());save();print(json.dumps(r,default=str))
except SystemExit:raise
except BaseException as e:r.update(status='STOP_RECONCILE_NATIVE_PURCHASE_PAYMENT_NO_RETRY',error_type=type(e).__name__,error=str(e));save();raise
finally:owner.close()
'''
payload=dict(tag=args.receipt_tag,operation=m['operation'],module_sha256=final['module_sha256'],writer_sha256=writer_sha,source=source,provenance=dict(archive_sha256=am['archive_sha256'],member=member,member_sha256=am['files'][member]['sha256'],invoice_source=source['source']))
o.write_text(json.dumps(dict(status='INTENT_NATIVE_PURCHASE_PAYMENT_QA',operation=m['operation'],harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),full_ci=False,beta_touched=False),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',CHILD],input=json.dumps(payload),capture_output=True,text=True,timeout=130)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/native-payment74-purchase-'+args.receipt_tag+'.json'],capture_output=True,text=True,timeout=10)
r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1800:]);r['harness_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents','before','after','protected_before']}));raise SystemExit(x.returncode)
