"""Owned PG18.7 core-ledger QA only. No hosted service, socket, HTTP or System41 provision."""
from pathlib import Path
from datetime import date
from uuid import UUID,uuid4,uuid5
import hashlib,json,os,secrets,socket,subprocess,sys,shutil,time
import psycopg
from psycopg.types.json import Jsonb
SRC=Path(__file__).resolve().parents[3];BASE=SRC.parent.parent;OUT=BASE/'output/lajur-neraca101-tim3';BIN=BASE/'lajur-close99-runtime/pg187/usr/lib/postgresql/18/bin';SHARE=BASE/'lajur-close99-runtime/pg187/usr/share/postgresql/18';RUN=BASE/('lajur-neraca101-runtime-'+uuid4().hex);DB=RUN/'db';RUN.mkdir(mode=0o700);OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(SRC/'rebuild'))
from app import neraca as reader
from app.neraca_tampilan import render
from app.pasang_pilot import install
SEED=json.loads((Path(__file__).parent/'shared-cutoff-seed.json').read_text());FACTOR=SEED['minor_per_seed_unit'];NS=uuid4();passwords=[secrets.token_urlsafe(36)for _ in range(5)];admin=secrets.token_urlsafe(36);started=False;roles={'postgres':admin,'lajur_pilot_identity':passwords[0],'lajur_pilot_a':passwords[1],'lajur_pilot_b':passwords[2]}
env=dict(PATH='/usr/bin:/bin',LANG='en_US.utf8',LD_LIBRARY_PATH=str(BASE/'lajur-close99-runtime/pg187/usr/lib/x86_64-linux-gnu'),PYTHONDONTWRITEBYTECODE='1')
probe=socket.socket();probe.bind(('127.0.0.1',0));PORT=probe.getsockname()[1];probe.close()
DELTA=sys.argv[1:]==['--snapshot-delta']
if sys.argv[1:]not in([],['--snapshot-delta']):raise ValueError('Unknown QA mode')
R=dict(status='STARTED',scope='PG18.7 canonical core fixture using exact101 migrations1–3; not full schema74/System41',checks=[],schema_changes_product=False,hosted=False)
def save(): (OUT/'NATIVE-CORE-ACCEPTANCE.json').write_text(json.dumps(R,indent=2,default=str)+'\n')
def check(name,ok):
 if not ok:raise AssertionError(name)
 R['checks'].append(name);save()
def connect(role='postgres',autocommit=True):return psycopg.connect(host='localhost',hostaddr='127.0.0.1',port=PORT,dbname='postgres',user=role,password=roles[role],sslmode='verify-full',sslrootcert=str(RUN/'server.crt'),autocommit=autocommit,connect_timeout=3)
def fid(name):return uuid5(NS,name)
def census(c):return c.execute('SELECT(SELECT count(*)FROM lajur.jurnal),(SELECT count(*)FROM lajur.baris_jurnal)').fetchone()
def selection(c,company,day):return reader.read(c,reader.Cutoff(day),expected_company=company)
def snapshot(role,company,day):
 with connect(role,False)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');return selection(c,company,day)
try:
 if any(k.startswith('RAILWAY_')for k in os.environ):raise RuntimeError('Hosted context forbidden')
 assert subprocess.run(['git','merge-base','--is-ancestor','7c6724f9d69ab37637db5e92a1d8c8fa7583ba48','HEAD'],cwd=SRC,capture_output=True).returncode==0
 R['reader_sha256']=hashlib.sha256((SRC/'rebuild/app/neraca.py').read_bytes()).hexdigest()
 p=RUN/'init-password';p.write_text(admin+'\n');p.chmod(0o600)
 a=subprocess.run([str(BIN/'initdb'),'-D',str(DB),'-L',str(SHARE),'-U','postgres','--pwfile',str(p),'--auth-local=scram-sha-256','--auth-host=scram-sha-256','--locale=en_US.utf8','--encoding=UTF8'],env=env,capture_output=True,text=True);p.unlink();assert a.returncode==0,a.stderr[-400:]
 a=subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1','-keyout',str(RUN/'server.key'),'-out',str(RUN/'server.crt')],capture_output=True,text=True);assert a.returncode==0;(RUN/'server.key').chmod(0o600)
 options=f"-c listen_addresses='127.0.0.1' -c unix_socket_directories='' -c ssl=on -c ssl_cert_file='{RUN/'server.crt'}' -c ssl_key_file='{RUN/'server.key'}' -c port={PORT} -c shared_buffers=16MB -c max_connections=16 -c work_mem=2MB -c log_statement=none"
 a=subprocess.run([str(BIN/'pg_ctl'),'-D',str(DB),'-l',str(RUN/'postgres.log'),'-o',options,'-w','start'],env=env,capture_output=True,text=True);assert a.returncode==0;started=True
 with connect()as c:
  check('Owned PG18.7 loopback TLS verify-full',c.pgconn.ssl_in_use and c.execute("SELECT current_setting('server_version_num'),current_setting('data_directory'),host(inet_server_addr())").fetchone()==('180007',str(DB),'127.0.0.1'))
  paths=[SRC/'rebuild/migrations'/f for f in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')];R['canonical_ddl']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths};install(c,passwords,*[p.read_bytes()for p in paths],local_socket=False)
 companies={};actors={};codes={alias:'9'+str(i).zfill(3)for i,alias in enumerate(SEED['accounts'],1)}
 for label,role in [('A','lajur_pilot_a'),('B','lajur_pilot_b')]:
  with connect(role)as c:
   actors[label],companies[label]=c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
   for alias,(kind,normal)in SEED['accounts'].items():c.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,NULL)',(codes[alias],'Sintetis '+alias,kind,normal))
 def post(j):
  label=j['company'];role='lajur_pilot_a'if label=='A'else'lajur_pilot_b';ident=fid(j['id']);key=fid('request-'+j['id'])
  with connect(role)as c:
   present=c.execute('SELECT id FROM lajur.jurnal WHERE id=%s',(ident,)).fetchone()
   if not present:
    rows=[dict(akun=codes[x['account']],debit=x['debit']*FACTOR,kredit=x['credit']*FACTOR)for x in j['lines']];c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(ident,companies[label],actors[label],j.get('memo','Fixture sintetis'),Jsonb(rows)))
   journal=c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,date.fromisoformat(j['date']),key)).fetchone()[0]
   return journal
 business={j['id']:post(j)for j in SEED['journals']};day=date.fromisoformat(SEED['cutoff']);A,B=companies['A'],companies['B'];ra=snapshot('lajur_pilot_a',A,day);rb=snapshot('lajur_pilot_b',B,day)
 if DELTA:
  from psycopg.pq import TransactionStatus
  with connect('lajur_pilot_a')as c:
   c.execute("SET default_transaction_isolation='repeatable read'");c.execute('SET default_transaction_read_only=on')
   assert c.info.transaction_status==TransactionStatus.IDLE
   try:selection(c,A,day)
   except PermissionError:check('Autocommit defaults RR/read-only still require one explicit transaction',True)
   else:raise AssertionError('Autocommit spanning snapshots accepted')
  with connect('lajur_pilot_a',False)as c:
   try:selection(c,A,day)
   except PermissionError:check('Idle transaction rejected before querying ledger',True)
   else:raise AssertionError('Idle connection accepted')
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');check('Explicit RR read-only transaction accepted after guard',selection(c,A,day).equity==2060*FACTOR)
  with connect()as admin_c:count=census(admin_c)
  snapshot('lajur_pilot_a',A,day)
  with connect()as admin_c:check('Reader/preview-only phase creates no transfer journal',census(admin_c)==count)
  closing=post(SEED['illustrative_closing']);post_close=snapshot('lajur_pilot_a',A,day)
  with connect('lajur_pilot_a')as c:
   receipt=c.execute('SELECT id,perusahaan_id,tanggal FROM lajur.jurnal WHERE id=%s',(closing,)).fetchone()
  check('Conditional closing evidence binds actual canonical receipt to tenant and cutoff',receipt==(closing,A,day)and post_close.canonical_equity==2060*FACTOR and post_close.canonical_result_balance==0 and post_close.equity==2060*FACTOR and post_close.verified_operating_profit is None)
  R['conditional_identity_manifest']=dict(scope='synthetic QA evidence only; no product event/classification persisted',company_id=str(A),cutoff=str(day),business_journal_ids=[str(v)for k,v in business.items()if k!='tenant-B-sentinel'],conditional_close_journal_ids=[str(closing)],source_seed_id=SEED['illustrative_closing']['id'],classification_state_product='UNRESOLVED',classification_revision_product=None)
  R.update(status='PASS',scope='Native delta: explicit transaction guard and conditional synthetic receipt identity; core setup DDL1–3 only',System41='NOT_TESTED',full_schema74='NOT_TESTED');save();print(json.dumps(dict(status='PASS',checks=len(R['checks']),scope=R['scope'])))
 else:
  check('Shared oracle before close A2090 L30 E2000 plus residual60 once',tuple(x//FACTOR for x in(ra.assets,ra.liabilities,ra.canonical_equity,ra.canonical_result_balance,ra.equity,ra.difference))==(2090,30,2000,60,2060,0));check('Real RLS tenantB sentinel9999 separate from A',rb.assets==9999*FACTOR and rb.company==B and ra.company==A)
  (OUT/'neraca-before-close.html').write_text(render(ra))
  with connect()as c:before=census(c)
  check('Repeated reader creates no journal or audit',snapshot('lajur_pilot_a',A,day)==ra)
  with connect()as c:check('Reader census unchanged',census(c)==before)
  with connect('lajur_pilot_a',False)as held:
   held.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');frozen=selection(held,A,day);closing=post(SEED['illustrative_closing']);again=selection(held,A,day);check('One RR snapshot excludes later committed closing',again==frozen)
  after=snapshot('lajur_pilot_a',A,day);check('New snapshot sees close and E2060 without double addition',tuple(x//FACTOR for x in(after.assets,after.liabilities,after.canonical_equity,after.canonical_result_balance,after.equity))==(2090,30,2060,0,2060));check('New committed ledger has a different fingerprint',after.ledger_fingerprint!=ra.ledger_fingerprint);check('No structural identities invented despite zero nominal net',after.classification_state=='UNRESOLVED'and after.classification_revision is None and after.verified_operating_profit is None and after.nominal_activity_lines>0 and after.structural_events==());check('TenantB fingerprint unaffected by A close',snapshot('lajur_pilot_b',B,day)==rb)
  (OUT/'neraca-after-close.html').write_text(render(after))
  with connect('lajur_pilot_a')as c:
   amount=c.execute("SELECT sum(b.kredit-b.debit)FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE b.jurnal_id=ANY(%s::uuid[])AND r.kategori IN('pendapatan','beban')",([x for k,x in business.items()if k!='tenant-B-sentinel'],)).fetchone()[0]
   check('Historical business result60 only from explicit synthetic receipt set',int(amount)==60*FACTOR)
   cash=c.execute('SELECT sum(debit-kredit)FROM lajur.baris_jurnal WHERE akun=ANY(%s)AND jurnal_id=ANY(%s::uuid[])',([codes['cashA'],codes['cashB']],[x for k,x in business.items()if k not in('opening','tenant-B-sentinel')],)).fetchone()[0];check('QA cash control remains minus70 with internal transfer net0',int(cash)==-70*FACTOR)
   count=census(c);check('Posting retry returns same closing identity',post(SEED['illustrative_closing'])==closing);check('Retry no duplicate posted journal',census(c)==count)
  with connect('lajur_pilot_a',False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');c.execute("SET LOCAL TimeZone='UTC'");utc=selection(c,A,day);c.execute("SET LOCAL TimeZone='Asia/Jakarta'");check('Fingerprint and book cutoff independent of session display timezone',selection(c,A,day)==utc)
  mirror={**SEED['illustrative_closing'],'id':'conditional-close-mirror','date':'2026-02-01','lines':[dict(account=x['account'],debit=x['credit'],credit=x['debit'])for x in SEED['illustrative_closing']['lines']]};post(mirror);check('Cutoff31Jan excludes later close mirror',snapshot('lajur_pilot_a',A,day)==after);reopened=snapshot('lajur_pilot_a',A,date(2026,2,1));check('Conditional mirror restores residual60 with E still2060',reopened.canonical_equity==2000*FACTOR and reopened.canonical_result_balance==60*FACTOR and reopened.equity==2060*FACTOR)
  ordinary=dict(id='ordinary-sale-reversal',company='A',date='2026-02-02',memo='Penutup bukan bukti klasifikasi',lines=[dict(account='revenue',debit=200,credit=0),dict(account='receivable',debit=0,credit=200)]);post(ordinary);op=snapshot('lajur_pilot_a',A,date(2026,2,2));check('Ordinary operation mirror is not excluded from canonical balances',op.assets==1890*FACTOR and op.equity==1860*FACTOR and op.difference==0 and op.classification_state=='UNRESOLVED')
  with connect('lajur_pilot_a')as c:
   draft=uuid4();c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(draft,A,actors['A'],'Draft only',Jsonb([dict(akun=codes['cashA'],debit=999999,kredit=0)])))
  check('Unposted draft does not enter report',snapshot('lajur_pilot_a',A,day)==after)
  with connect('lajur_pilot_a',False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
   try:selection(c,B,day)
   except PermissionError:check('Wrong requested company rejected by server-bound context',True)
   else:raise AssertionError('Cross-tenant scope accepted')
  with connect('lajur_pilot_a',False)as c:
   try:selection(c,A,day)
   except PermissionError:check('Read committed/write-enabled connection rejected',True)
   else:raise AssertionError('Wrong transaction accepted')
  with connect(autocommit=False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
   try:selection(c,A,day)
   except PermissionError:check('Unbound owner/superuser not a reporting principal',True)
   else:raise AssertionError('Owner accepted')
  with connect('lajur_pilot_a',False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');x=selection(c,A,day)
   try:c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,'forbidden','[]')",(uuid4(),A,actors['A']))
   except psycopg.errors.ReadOnlySqlTransaction:check('Database enforces reporting transaction read-only',True)
   else:raise AssertionError('Read-only write accepted')
  R.update(status='PASS',oracle=dict(before=dict(assets=2090,liabilities=30,canonical_equity=2000,residual=60,equity=2060),after=dict(assets=2090,liabilities=30,canonical_equity=2060,residual=0,equity=2060),unit='IDR thousands',conditional_operating_profit_from_QA_receipt_set=60,cash_QA_control=-70),product_classification='UNRESOLVED; no universal marker',System41='NOT_TESTED',full_schema74='NOT_TESTED');save();print(json.dumps(dict(status=R['status'],checks=len(R['checks']),scope=R['scope'])))
except BaseException as e:
 R.update(status='FAIL',error_type=type(e).__name__,error=str(e)[:1200]);save();raise
finally:
 stopped=True
 if started:
  r=subprocess.run([str(BIN/'pg_ctl'),'-D',str(DB),'-m','fast','-w','stop'],env=env,capture_output=True,text=True);stopped=r.returncode==0
 if stopped:
  assert RUN.parent==BASE and RUN.name.startswith('lajur-neraca101-runtime-')and not RUN.is_symlink()and RUN.stat().st_uid==os.getuid();shutil.rmtree(RUN)
 (OUT/'NATIVE-CLEANUP.json').write_text(json.dumps(dict(stopped=stopped,root_absent=not RUN.exists(),only_task_runtime=True,shared_binaries_sources_untouched=True),indent=2)+'\n')
