"""Owned PG18.7 core-ledger QA only. No hosted service, socket, HTTP or System41 provision."""
from pathlib import Path
from datetime import date
from uuid import UUID,uuid4,uuid5
import hashlib,json,os,secrets,socket,subprocess,sys,shutil,time
import psycopg
from psycopg.types.json import Jsonb
SRC=Path(__file__).resolve().parents[3];BASE=SRC.parent.parent;OUT=BASE/'output/lajur-reports108-tim3';BIN=BASE/'lajur-close99-runtime/pg187/usr/lib/postgresql/18/bin';SHARE=BASE/'lajur-close99-runtime/pg187/usr/share/postgresql/18';RUN=BASE/('lajur-reports108-runtime-'+uuid4().hex);DB=RUN/'db';RUN.mkdir(mode=0o700);OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(SRC/'rebuild'))
from app import neraca as reader,arus_kas as cash
from app.neraca_tampilan import render
from app.pasang_pilot import install
SEED=json.loads((SRC/'rebuild/qa/neraca101/shared-cutoff-seed.json').read_text());FACTOR=SEED['minor_per_seed_unit'];NS=uuid4();passwords=[secrets.token_urlsafe(36)for _ in range(5)];admin=secrets.token_urlsafe(36);started=False;roles={'postgres':admin,'lajur_pilot_identity':passwords[0],'lajur_pilot_a':passwords[1],'lajur_pilot_b':passwords[2]}
env=dict(PATH='/usr/bin:/bin',LANG='en_US.utf8',LD_LIBRARY_PATH=str(BASE/'lajur-close99-runtime/pg187/usr/lib/x86_64-linux-gnu'),PYTHONDONTWRITEBYTECODE='1')
probe=socket.socket();probe.bind(('127.0.0.1',0));PORT=probe.getsockname()[1];probe.close()
REMAINDER=sys.argv[1:]==['--remaining-delta']
if sys.argv[1:]not in([],['--remaining-delta']):raise ValueError('Unknown QA mode')
R=dict(status='STARTED',scope='PG18.7 exact108 canonical core1–3 delta only; NOT full schema75/System41',checks=[],schema_changes_product=False,hosted=False)
def save(): (OUT/'CASH-READER-NATIVE-DELTA.json').write_text(json.dumps(R,indent=2,default=str)+'\n')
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
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=SRC,text=True).strip()=='1308f6f714f8dc7afa482610ac80d4ef99113ece'
 R['reader_sha256']=hashlib.sha256((SRC/'rebuild/app/neraca.py').read_bytes()).hexdigest()
 p=RUN/'init-password';p.write_text(admin+'\n');p.chmod(0o600)
 a=subprocess.run([str(BIN/'initdb'),'-D',str(DB),'-L',str(SHARE),'-U','postgres','--pwfile',str(p),'--auth-local=scram-sha-256','--auth-host=scram-sha-256','--locale=en_US.utf8','--encoding=UTF8'],env=env,capture_output=True,text=True);p.unlink();assert a.returncode==0,a.stderr[-400:]
 a=subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1','-keyout',str(RUN/'server.key'),'-out',str(RUN/'server.crt')],capture_output=True,text=True);assert a.returncode==0;(RUN/'server.key').chmod(0o600)
 options=f"-c listen_addresses='127.0.0.1' -c unix_socket_directories='' -c ssl=on -c ssl_cert_file='{RUN/'server.crt'}' -c ssl_key_file='{RUN/'server.key'}' -c port={PORT} -c shared_buffers=16MB -c max_connections=16 -c work_mem=2MB -c log_statement=none"
 a=subprocess.run([str(BIN/'pg_ctl'),'-D',str(DB),'-l',str(RUN/'postgres.log'),'-o',options,'-w','start'],env=env,capture_output=True,text=True);assert a.returncode==0;started=True
 with connect()as c:
  check('Owned PG18.7 loopback TLS verify-full',c.pgconn.ssl_in_use and c.execute("SELECT current_setting('server_version_num'),current_setting('data_directory'),host(inet_server_addr())").fetchone()==('180007',str(DB),'127.0.0.1'))
  paths=[SRC/'rebuild/migrations'/f for f in('0001_draf.sql','0002_sesi_rekening.sql','0003_jurnal.sql')];R['canonical_ddl']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths};install(c,passwords,*[p.read_bytes()for p in paths],local_socket=False)
 companies={};actors={};codes={alias:'9'+str(i).zfill(3)for i,alias in enumerate(SEED['accounts'],1)};codes.update(cashA='1101',cashB='9901')
 for label,role in [('A','lajur_pilot_a'),('B','lajur_pilot_b')]:
  with connect(role)as c:
   actors[label],companies[label]=c.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
   c.execute("SELECT lajur.buat_rekening('1100','Kelompok kas sintetis','aset','debit',NULL)")
   for alias,(kind,normal)in SEED['accounts'].items():c.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)',(codes[alias],'Sintetis '+alias,kind,normal,'1100'if alias in('cashA','cashB')else None))
 def post(j):
  label=j['company'];role='lajur_pilot_a'if label=='A'else'lajur_pilot_b';ident=fid(j['id']);key=fid('request-'+j['id'])
  with connect(role)as c:
   present=c.execute('SELECT id FROM lajur.jurnal WHERE id=%s',(ident,)).fetchone()
   if not present:
    rows=[dict(akun=codes[x['account']],debit=x['debit']*FACTOR,kredit=x['credit']*FACTOR)for x in j['lines']];c.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)',(ident,companies[label],actors[label],j.get('memo','Fixture sintetis'),Jsonb(rows)))
   journal=c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,date.fromisoformat(j['date']),key)).fetchone()[0]
   return journal

 business={j['id']:post(j)for j in SEED['journals']};A,B=companies['A'],companies['B'];period=cash.Period(date(2026,1,2),date(2026,1,31))
 def cash_snapshot(role,company,p=period):
  with connect(role,False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');return cash.read(c,p,expected_company=company)
 if not REMAINDER:
  r=cash_snapshot('lajur_pilot_a',A)
  check('New SQL opening1000 plus net-70 equals closing930',tuple(x//FACTOR for x in(r.opening,r.net,r.closing,r.difference))==(1000,-70,930,0))
  check('Pure transfer100/100 excluded; gross external50 in120 out',tuple(x//FACTOR for x in(r.pure_transfer_debit,r.pure_transfer_credit,r.unmapped_in,r.unmapped_out))==(100,100,50,120))
  check('No inferred direct classification',r.classification_state=='UNMAPPED'and not r.classification_complete)
  check('Cash hierarchy includes nonprefix descendant9901',codes['cashB']in r.cash_codes)
  check('Two-tenant cash isolated',cash_snapshot('lajur_pilot_b',B).closing==9999*FACTOR)
  with connect('lajur_pilot_a',False)as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
   try:cash.read(c,period,expected_company=B)
   except PermissionError:check('Wrong requested company rejected before ledger',True)
   else:raise AssertionError('Cross-tenant reader accepted')
  with connect('lajur_pilot_a')as c:
   try:cash.read(c,period,expected_company=A)
   except PermissionError:check('Autocommit idle reader rejected',True)
   else:raise AssertionError('No snapshot accepted')
  with connect('lajur_pilot_a',False)as held:
   held.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');frozen=cash.read(held,period,expected_company=A)
   closing=post(SEED['illustrative_closing']);again=cash.read(held,period,expected_company=A)
   check('Same RR snapshot excludes later closing commit',again==frozen)
  after=cash_snapshot('lajur_pilot_a',A)
  check('Conditional noncash closing changes evidence but not cash totals',after.closing==r.closing and after.net==r.net and after.ledger_fingerprint!=r.ledger_fingerprint)
  with connect('lajur_pilot_a')as c:
   c.execute("SELECT lajur.ubah_rekening(%s,%s,'aset','debit','1100',false)",(codes['cashB'],'Kas historis sintetis'))
  check('Inactive cash remains in history',cash_snapshot('lajur_pilot_a',A).closing==r.closing)
 mixed=dict(id='mixed-fee-no-auto-classification',company='A',date='2026-01-25',memo='Synthetic mixed allocation',lines=[dict(account='cashA',debit=100,credit=0),dict(account='cashB',debit=0,credit=100),dict(account='cashA',debit=0,credit=5),dict(account='recurring',debit=5,credit=0)])
 # Restore selectable cash through canonical metadata writer before posting.
 with connect('lajur_pilot_a')as c:c.execute("SELECT lajur.ubah_rekening(%s,%s,'aset','debit','1100',true)",(codes['cashB'],'Kas sintetis'))
 posted=post(mixed);m=cash_snapshot('lajur_pilot_a',A);mr=next(x for x in m.rows if x.journal==posted)
 check('Mixed cash/expense is not stripped as pure transfer',not mr.pure_transfer and mr.debit==100*FACTOR and mr.credit==105*FACTOR and m.net==-75*FACTOR)
 with connect()as c:count=census(c)
 check('Reader repetition same snapshot content',cash_snapshot('lajur_pilot_a',A)==m)
 with connect()as c:check('Reader does not post or duplicate journals',census(c)==count)
 check('Posting retry retains same journal',post(mixed)==posted)
 with connect('lajur_pilot_a',False)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');c.execute("SET LOCAL TimeZone='UTC'");u=cash.read(c,period,expected_company=A);c.execute("SET LOCAL TimeZone='Asia/Jakarta'");check('Session timezone does not change cutoff/fingerprint',cash.read(c,period,expected_company=A)==u)
 R.update(status='PASS',full_schema75='NOT_TESTED',System41='NOT_TESTED',hosted=False,classification_complete=False,oracle=dict(opening=1000,inflow=50,outflow=120,pure_transfer=100,closing=930,net=-70),scope='New cash reader canonical PG18.7 core SQL + RLS delta only; no duplicate Neraca acceptance')
 save();print(json.dumps(dict(status='PASS',checks=len(R['checks']),scope=R['scope'])))
except BaseException as e:
 R.update(status='FAIL',error_type=type(e).__name__,error=str(e)[:1200]);save();raise
finally:
 stopped=True
 if started:
  r=subprocess.run([str(BIN/'pg_ctl'),'-D',str(DB),'-m','fast','-w','stop'],env=env,capture_output=True,text=True);stopped=r.returncode==0
 if stopped:
  assert RUN.parent==BASE and RUN.name.startswith('lajur-reports108-runtime-')and not RUN.is_symlink()and RUN.stat().st_uid==os.getuid();shutil.rmtree(RUN)
 (OUT/'CASH-NATIVE-CLEANUP.json').write_text(json.dumps(dict(stopped=stopped,root_absent=not RUN.exists(),only_task_runtime=True,shared_binaries_sources_untouched=True),indent=2)+'\n')
