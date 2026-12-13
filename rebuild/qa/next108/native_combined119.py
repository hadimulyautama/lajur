"""Only new combined ledger/report-stock-asset-period composition on exact120.
Same approved owned socket factory; not native RustHTTP/TLS or full1080 oracle.
"""
import json,os,sys,time,subprocess,tempfile,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/combined119-native'
def inside(extra_case=None):
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/qa108/src/rebuild/qa/next108']
 from uuid import uuid4
 from datetime import timedelta
 import psycopg,native_startup75 as setup
 from psycopg import sql
 from psycopg.types.json import Jsonb
 from month_preview_fixture110 import purchase
 from app import startup75 as old,startup76 as installer,migration_ownership_core as core,next110_startup as ready,saldo_awal,utang_pemasok
 checks=[];observed={};M=100000
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 def read(role,q,args=()):
  with connect(role)as c:c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');r=c.execute(q,args).fetchone();c.execute('ROLLBACK');return r
 def write(role,q,args=()):
  with connect(role)as c:c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');r=c.execute(q,args).fetchone();c.execute('COMMIT');return r
 def post(role,company,actor,day,lines,label):
  d=uuid4()
  with connect(role)as c:
   c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(d,company,actor,label,Jsonb(lines)))
   result=c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(d,day,uuid4())).fetchone()[0];c.execute('COMMIT');return result
 def period_refusal(q,args):
  try:write('lajur_pilot_a',q,args)
  except psycopg.Error as e:return e.sqlstate in('22023','P0003','P0001')and'periode'in(e.diag.message_primary or'').lower()
  return False
 query=Path('/qa108/src/backend/src/persistence/dao/canonical_reports.sql').read_text();assert hashlib.sha256(query.encode()).hexdigest()=='12f922621adb120e5768411587891f77b6f3fd8e65cb3a84c44fa6b59ca0ef79';query=query.replace('$1','%(payload)s')
 with tempfile.TemporaryDirectory(prefix='combined119-owned-')as tmp:
  root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();old.execute75(core,Path('/app/approved75'),root/'old',str(uuid4()),os.environ['CANDIDATE_SHA']);installer.execute76(core,Path('/app/approved76'),root/'new',str(uuid4()),os.environ['CANDIDATE_SHA'])
   replay=installer.execute76(core,Path('/app/approved76'),root/'new',str(uuid4()),os.environ['CANDIDATE_SHA'])
   with setup.admin()as c:systems=[x[0]for x in c.execute('SELECT role_name::text FROM lajur.eksekutor_perusahaan41 ORDER BY perusahaan_id')]
   assert len(systems)==2
   for who in['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']+systems:
    with connect(who)as c:
     c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');assert(ready.feature_ready(c)if who in systems else ready.ready(c))and c.execute("SELECT has_table_privilege(current_user,'lajur.migrasi_modul','SELECT'),has_function_privilege(current_user,'lajur._metadata_penyesuaian108(text[])','EXECUTE')").fetchone()==(False,False);c.execute('ROLLBACK')
   check('actual120 immutable artifact replay and five real principals retain curated readiness without raw grants',replay==dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False))
   role='lajur_pilot_a';actor,company=read(role,'SELECT *FROM lajur.konteks()');other_actor,other=read('lajur_pilot_b','SELECT *FROM lajur.konteks()')
   server,wib=read(role,"SELECT CURRENT_DATE,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date");end=min(server,wib).replace(day=1)-timedelta(days=1);start=end.replace(day=1);opening=start-timedelta(days=1)
   with setup.admin()as c:
    existing=c.execute('SELECT id,awal,akhir FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND %s BETWEEN awal AND akhir',(company,start,end)).fetchall();assert len(existing)<=1
    if existing:
     period,s,e=existing[0];c.execute('UPDATE lajur.periode SET awal=%s,akhir=%s WHERE id=%s',(start,end,period))
     if s<start:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,s,start-timedelta(days=1)))
     if e>end:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,end+timedelta(days=1),e))
    else:period=uuid4();c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(period,company,start,end))
    for owner,day in((company,opening),(other,opening)):
     if c.execute('SELECT count(*)FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(owner,day)).fetchone()[0]==0:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),owner,day,day))
    other_periods=c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id=%s ORDER BY id',(other,)).fetchall()
   post(role,company,actor,opening,[dict(akun='1110',debit=1000*M,kredit=0),dict(akun='3100',debit=0,kredit=1000*M)],'Independent opening for combined119')
   post('lajur_pilot_b',other,other_actor,opening,[dict(akun='1110',debit=9999*M,kredit=0),dict(akun='3100',debit=0,kredit=9999*M)],'Other company combined sentinel')
   wh,supplier,product,invoice=[uuid4()for _ in range(4)]
   write(role,'SELECT lajur.simpan_gudang(%s,0,%s,%s,%s,%s,true)',(wh,'QA-JOINT','Gudang Gabungan Uji','Lokasi sintetis',''))
   write(role,'SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(supplier,['pemasok'],'Pemasok Gabungan Uji','','','','',Jsonb({}),''))
   write(role,'SELECT lajur.simpan_produk(%s,0,%s,%s,%s,%s,%s,%s,true,true,%s,%s,%s,%s,true,%s)',(product,'QA-JOINT-RAW','Bahan Gabungan Uji','barang','Uji','','kg',50000,20000,'4100','5100',Jsonb([])))
   revision=read(role,'SELECT revisi FROM lajur.profil_persediaan WHERE produk_id=%s',(product,))
   write(role,'SELECT lajur.simpan_profil_persediaan(%s,%s,%s,%s,true)',(product,revision[0]if revision else 0,'1300','5100'))
   def goods_args(doc,quantity='10',amount=200*M):return(doc,wh,supplier,start+timedelta(days=1),start+timedelta(days=1),end,'QA-JOINT-'+str(doc),'2100','Combined source goods',Jsonb([dict(produk=str(product),satuan='kg',jumlah=quantity,nilai=amount)]))
   snapshot_sql="SELECT encode(sha256(convert_to(lajur.snapshot_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)::text,'UTF8')),'hex')"
   goods_sql='SELECT lajur.simpan_pembelian_barang(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'
   args=goods_args(invoice);fp=read(role,snapshot_sql,args)[0];write(role,goods_sql,(invoice,uuid4(),fp,*args[1:]))
   pay=dict(company_id=str(company),request_id=str(uuid4()),event_id=str(uuid4()),document_id=str(uuid4()),revision=0,kind='batch_payment',action='create',reason='',input=dict(supplier_id=str(supplier),date=str(start+timedelta(days=10)),amount_minor=str(120*M),cash_account='1110',reference='Combined source payment',allocations=[dict(source=dict(scope='direct_goods',document_id=str(invoice),version_id=str(invoice),revision=1),amount_minor=str(120*M))]))
   pay['fingerprint']=read(role,'SELECT lajur.pratinjau_uang_pemasok71(%s)',(Jsonb(pay),))[0]['fingerprint'];write(role,'SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(pay),))
   write(role,"SELECT lajur.buat_rekening('1420','Uang Muka Pemasok Uji','aset','debit','1000')")
   book_day=start+timedelta(days=2);ctx=dict(role=role,read=read,write=write,today=book_day,supplier=supplier);acquired=purchase(ctx,600*M)
   with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,acquired['doc'],acquired['unit'])).fetchone()
   row=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,));write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,row[0],uuid4(),Jsonb(dict(nomor=row[1],nama=row[2],kategori=row[3],catatan=row[4],mode='tanpa'))));revision=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0];write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,revision,uuid4(),Jsonb(dict(tanggal=str(book_day)))))
   improvement=purchase(ctx,100*M,parent)
   with setup.admin()as c:source=c.execute('SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,improvement['doc'])).fetchone()[0]
   data=dict(versi='0',jenis='renovasi',efektif=str(book_day),alasan='Adopsi sumber gabungan',referensi='Sumber '+str(source),komponen='',sumber=str(source)+':1',jumlah='100000.00',umur='',residu='',mulai='')
   preview=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0];write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=preview['fingerprint']))))
   post(role,company,actor,start+timedelta(days=11),[dict(akun='1110',debit=30*M,kredit=0),dict(akun='3100',debit=0,kredit=30*M)],'Unattributed fixture receipt remains unknown')
   post(role,company,actor,start+timedelta(days=12),[dict(akun='1120',debit=70*M,kredit=0),dict(akun='1110',debit=0,kredit=70*M)],'Pure internal fixture transfer')
   # Prepared BEFORE locking, never recompute a safe fingerprint after closure.
   blocked_invoice=uuid4();blocked_args=goods_args(blocked_invoice,'1',20*M);blocked_fp=read(role,snapshot_sql,blocked_args)[0];blocked_call=(blocked_invoice,uuid4(),blocked_fp,*blocked_args[1:]);draft=uuid4()
   with connect(role)as c:c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(draft,company,actor,'Prepared but unposted before close',Jsonb([dict(akun='1110',debit=1,kredit=0),dict(akun='3100',debit=0,kredit=1)])))
   def payload(owner):return dict(company_id=str(owner),kind='cash',**{'from':str(start),'to':str(end)},page=1,per_page=100,q='')
   def report(c,owner):
    row=c.execute(query,dict(payload=Jsonb(payload(owner)))).fetchone()
    return row[0]if row else None
   def group(r,kind):return sum(int(x['debit_minor'])-int(x['credit_minor'])for x in r['cash']['groups']if x['category']==kind)
   with connect(role)as c:
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');assert ready.ready(c)
    before=report(c,company);monthly=c.execute("SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(dict(company_id=str(company),**{'from':str(start),'to':str(end)},page=1,account_page=1,per_page=20)),)).fetchone()[0]
    period_preview=c.execute("SELECT lajur.baca_kontrol_periode_buku('preview',%s)",(Jsonb(dict(period_id=str(period))),)).fetchone()[0]['snapshot']
    book=c.execute("SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,)).fetchone()[0]
    stock=saldo_awal.stock_summary(c,end,wh,product,page=1);stock_control=saldo_awal.reconciliation(c,end);ap=utang_pemasok.report(c,end)
    balances={x[0]:int(x[1])for x in c.execute('SELECT b.akun,sum(b.debit::numeric-b.kredit::numeric)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)WHERE j.tanggal<=%s AND j.diposting_pada IS NOT NULL GROUP BY b.akun',(end,))};c.execute('ROLLBACK')
   b=before['balance'];cash=before['cash'];accounts={x['code']:x for x in monthly['accounts']}
   observed=dict(cutoff=str(end),report={k:b[k]for k in('assets_minor','liabilities_minor','equity_accounts_minor','result_accounts_minor','debit_minor','credit_minor')},cash={k:cash[k]for k in('opening_minor','closing_minor')},invalid=before['invalid_journal_count'],book={k:book[k]for k in('cost','book_value','accumulated','book_verified')},stock=[dict(quantity=str(x[7]),minor=str(x[8]))for x in stock],stock_control=[dict(account=x[0],stock=str(x[2]),ledger=str(x[3]),difference=str(x[4]))for x in stock_control],ap_total=str(ap['total']),ap_control=[dict(account=x[0],ledger=str(x[2]),subledger=str(x[3]),difference=str(x[4]))for x in ap['control']],ledger=balances)
   print('NEXT110_COMBINED119_OBSERVED='+json.dumps(observed,sort_keys=True),flush=True)
   # Same reviewed fixture-callback pattern as native_asset_financial. A
   # separate explicitly named diagnostic may inspect a new read delta; it
   # never emits this full combined suite's success or replaces its failure.
   if extra_case is not None:return extra_case(dict(setup=setup,connect=connect,read=read,write=write,role=role,company=company,other=other,end=end,start=start,ctx=ctx,parent=parent,acquisition=acquisition,acquired=acquired,improvement=improvement,ready=ready,observed=observed,M=M))
   check('same RRRO cutoff reconciles posted report AP stock and adopted asset against independent1810 equals780 plus1030',int(b['assets_minor'])==1810*M and int(b['liabilities_minor'])==780*M and int(b['equity_accounts_minor'])==1030*M and int(b['result_accounts_minor'])==0 and b['debit_minor']==b['credit_minor']and before['invalid_journal_count']==0 and int(cash['opening_minor'])==1000*M and int(cash['closing_minor'])==910*M and book['cost']==book['book_value']==700*M and book['accumulated']==0 and book['book_verified']is True and len(stock)==1 and stock[0][7]==10 and stock[0][8]==200*M and balances['1300']==200*M and balances['1500']==700*M and balances['2100']==-780*M and ap['total']==780*M and all(x[-1]==0 for x in stock_control+ap['control']))
   check('monthly canonical readiness agrees with period and posted accounts while unknown30 and internal70 retain provenance',monthly==period_preview and monthly['cutoff']==str(end)and monthly['invalid_journal_count']==monthly['total_outstanding']==0 and len(monthly['accounts'])==monthly['total_accounts']and int(accounts['1300']['ending_minor'])==200*M and int(accounts['1500']['ending_minor'])==700*M and group(before,'operating')==-120*M and group(before,'unmapped')==30*M and group(before,'internal')==0 and before['cash']['unmapped_journals']==1)
   with connect('lajur_pilot_b')as c:c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');foreign=report(c,company);own=report(c,other);c.execute('ROLLBACK')
   check('other company sentinel and forged report scope remain isolated in the combined fixture',foreign is None and int(own['balance']['assets_minor'])==9999*M)
   tables=['jurnal','baris_jurnal','peristiwa_stok','aset_register','revisi_penyesuaian_aset_kandidat','klaim_sumber_penyesuaian_aset_kandidat','alokasi_perbaikan_pembelian','pembayaran_pembelian']
   def facts():
    with setup.admin()as c:return {t:c.execute(sql.SQL("SELECT md5(coalesce(string_agg(row_to_json(x)::text,'|'ORDER BY row_to_json(x)::text),''))FROM lajur.{} x").format(sql.Identifier(t))).fetchone()[0]for t in tables}
   financial=facts();write(role,'SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(pay),));check('payment retry in the combined state creates no second cash stock capital or liability record',facts()==financial)
   command=dict(company_id=str(company),period_id=str(period),request_id=str(uuid4()),action='close',expected_revision=0,reason='Tutup periode fixture gabungan119')
   closed=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(command),))[0];replay=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(command),))[0]
   check('close and exact replay preserve every financial table without creating closing or depreciation journals',replay['replayed']is True and replay['receipt']['id']==closed['receipt']['id']and closed['current']['open']is False and facts()==financial)
   denied_stock=period_refusal(goods_sql,blocked_call);denied_manual=period_refusal('SELECT lajur.posting_draf(%s,1,%s,%s)',(draft,start+timedelta(days=13),uuid4()))
   check('closed period refuses already previewed stock writer and manual posting without changing stock or journals',denied_stock and denied_manual and facts()==financial)
   reopening=command|dict(request_id=str(uuid4()),action='reopen',expected_revision=1,closed_event_id=closed['current']['closed_event_id'],reason='Buka kembali fixture gabungan119')
   opened=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(reopening),))[0];history=read(role,"SELECT lajur.baca_kontrol_periode_buku('history',%s)",(Jsonb(dict(period_id=str(period),page=1,per_page=20)),))[0]
   check('reopen is human audited and leaves original ledger stock and adjusted asset untouched',opened['current']['open']is True and opened['current']['revision']==2 and facts()==financial and len([x for x in history['rows']if x['aksi']=='close'])==1 and len([x for x in history['rows']if x['aksi']=='reopen'])==1 and all(x['pengguna_id']==str(actor)for x in history['rows']))
   inverse=dict(company_id=str(company),request_id=str(uuid4()),event_id=str(uuid4()),document_id=pay['document_id'],revision=1,kind='batch_payment',action='delete',reason='Koreksi sumber sesudah buka kembali pada tanggal asal',input=None)
   inverse['fingerprint']=read(role,'SELECT lajur.pratinjau_uang_pemasok71(%s)',(Jsonb(inverse),))[0]['fingerprint'];write(role,'SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(inverse),));after_inverse=facts();write(role,'SELECT lajur.simpan_uang_pemasok71(%s)',(Jsonb(inverse),))
   with connect(role)as c:
    c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');after=report(c,company);book_after=c.execute("SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,)).fetchone()[0];stock_after=saldo_awal.stock_summary(c,end,wh,product,page=1);ap_after=utang_pemasok.report(c,end);c.execute('ROLLBACK')
   check('source reversal after reopen and its retry reconcile cash1030 AP900 assets1930 without reversing stock or capital twice',facts()==after_inverse and int(after['cash']['closing_minor'])==1030*M and int(after['balance']['assets_minor'])==1930*M and int(after['balance']['liabilities_minor'])==900*M and int(after['balance']['equity_accounts_minor'])==1030*M and group(after,'operating')==0 and group(after,'unmapped')==30*M and ap_after['total']==900*M and all(x[-1]==0 for x in ap_after['control'])and book_after['cost']==book_after['book_value']==700*M and stock_after==stock)
   with setup.admin()as c:check('current120 seal other tenant periods and zero leaked connections remain intact',ready.ready(c)and c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id=%s ORDER BY id',(other,)).fetchall()==other_periods and c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
   import asyncio
   from app import jadwal_runner as engine,aset_susut62_runner as asset_runner
   async def worker_connect(role=None):
    c=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=False);await c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role or'lajur_pilot_identity')));await c.commit();return c
   last_facts=facts()
   async def scan():return await engine.tick(engine.State(),asyncio.Event(),asset_runner.spec(),connect=worker_connect)
   worker=asyncio.run(scan())
   with setup.admin()as c:worker_connections=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check('actual worker accepts120 System metadata and scans without posting inactive depreciation or changing the reconciled ledger',not worker.get('not_ready')and not worker['timed_out']and worker['errors']==worker['failed']==worker['selected']==worker['committed']==0 and worker['scanned_roles']==2 and worker['health_updates']==2 and worker['health_errors']==0 and facts()==last_facts and worker_connections==0)
   print('NEXT110_COMBINED119_RESULT='+json.dumps(dict(status='VERIFIED_NATIVE_COMBINED_REPORT_STOCK_ASSET_CLOSE_REOPEN_NOT_HTTP_TLS',checks=checks,worker_scan=worker,unit='IDR thousands',cutoff=str(end),server_business_day=str(wib),before=dict(cash=910,stock=200,asset=700,assets=1810,liabilities=780,equity=1030,operating=-120,unknown=30),after_source_reversal=dict(cash=1030,stock=200,asset=700,assets=1930,liabilities=900,equity=1030,operating=0,unknown=30),registry_sha256=ready.REGISTRY_SHA,host_clock_changed=False,beta_changed=False,full_ci=False,limits=['Approved local-peer principal seam, not native RustHTTP/privateTLS or container startup','Distinct combined receipt, not full1080/depreciation oracle','No depreciation activated; unchanged due-positive proof reused separately','Required artifact upload and binding review remain unchanged']),sort_keys=True),flush=True)
  except BaseException as e:print('NEXT110_COMBINED119_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1800],passed=checks,observed=observed)),flush=True);raise

def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT110_COMBINED119_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped combined119 command failed: '+args[0]+' '+r.stderr[-600:])
 return r.stdout
def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'and os.environ.get('GITHUB_REF')==BRANCH
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-combined119-'+rid+'-'+attempt;started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERIOD_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770']);started=True
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned combined119 startup')
  info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_combined119.py','--inside'],600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_COMBINED119_RESULT=')];assert len(lines)==1;print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_COMBINED119_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur';rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-combined119-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_COMBINED119_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:assert not sys.argv[1:];host()
