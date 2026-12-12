"""Private Actions-only temporal PG74/System proof; application source unchanged."""
from __future__ import annotations
import asyncio,calendar,hashlib,http.client,importlib,importlib.util,json,os,re,secrets,shutil,socket,subprocess,sys,tempfile,time,traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timezone
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[3]
BASE='4e35d6c340e2165635ea23835446ce10a630555e'
FOUNDATION='07600ba7bf51844e28fda54996436843305de028'
IMAGE='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
DB='lajur_asset105_fixture'
PATHS={'.github/workflows/closing-asset105.yml','rebuild/qa/closing_asset105/native.py','rebuild/qa/closing_asset105/fixture_clock.c','rebuild/qa/closing_asset105/REVIEW.md','rebuild/qa/closing_asset105/REUSED-POSITIVE.json','rebuild/qa/closing_asset105/REUSED-ISOLATION.json','rebuild/qa/closing_asset105/REUSED-OBSERVER.json','rebuild/qa/closing_asset105/REUSED-CONTEXT.json'}
report={'base':BASE,'scope':'Synthetic temporal PG74 genuine human/System only','full_ci':False,'checks':[],'browser_reused':48952291341,'beta_writes':False}
q=None;private=None;cid=None;process=None;name=None;offset_path=None;last_target=0

def check(name,ok,**data):
 assert ok,name
 report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def command(args,timeout=60,env=None):
 p=subprocess.run(args,text=True,capture_output=True,timeout=timeout,env=env)
 if p.returncode:raise RuntimeError('Scoped fixture command failed: '+args[0]+(' '+p.stderr[:2500]if args[0]=='cc'else''))
 return p.stdout

def scope():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert os.environ.get('ASSET105_QA_SCOPE')=='OWNED_SYNTHETIC_PG_ONLY'
 assert not any(k.startswith(('RAILWAY_','LAJUR_','PG'))for k in os.environ)
 e=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert e['base']['sha']==BASE and e['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert command(['git','rev-parse','HEAD']).strip()==e['head']['sha']
 assert set(command(['git','diff','--name-only',BASE,'HEAD']).splitlines())==PATHS
 out=Path(os.environ['ASSET105_OUT']).resolve();assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='asset105-public'and not out.exists()
 assert command(['git','-C',str(ROOT/'qa-foundation'),'rev-parse','HEAD']).strip()==FOUNDATION
 assert(datetime.now(timezone.utc).year,datetime.now(timezone.utc).month)==(2026,12),'Only the explicit December2026 fixture window is reviewed'
 return out

def clock_to(value):
 global last_target
 target=int(datetime.fromisoformat(value).timestamp());assert last_target<=target
 offset=target-int(time.time());assert 0<=offset<=90*86400
 tmp=offset_path.with_suffix('.new');tmp.write_text(str(offset)+'\n');os.chmod(tmp,0o644);tmp.replace(offset_path);last_target=target
 report.setdefault('temporal_steps',[]).append(dict(target_utc=value,offset_seconds=offset))

def compile_review_clock():
 global offset_path
 clock_dir=private/'clock';clock_dir.mkdir(mode=0o755);offset_path=clock_dir/'offset'
 raw=(ROOT/'rebuild/qa/closing_asset105/fixture_clock.c').read_text()
 for forbidden in ['clock_settime(', 'settimeofday(', 'adjtimex(', 'system(', 'execve(']:assert forbidden not in raw
 assert set(re.findall(r'^(?:int|time_t) ([a-z_]+)\(',raw,re.M))=={'clock_gettime','gettimeofday','time'}
 lib=clock_dir/'libfixture_clock.so';command(['cc','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror','-Wl,-z,relro,-z,now','-o',str(lib),str(ROOT/'rebuild/qa/closing_asset105/fixture_clock.c'),'-ldl'])
 report['clock_shim']={'source_sha256':hashlib.sha256(raw.encode()).hexdigest(),'binary_sha256':hashlib.sha256(lib.read_bytes()).hexdigest(),'compiler':command(['cc','--version']).splitlines()[0]}
 env=os.environ.copy();env.update(LD_PRELOAD=str(lib),ASSET105_FIXTURE_CLOCK='OWNED_SYNTHETIC_PG_ONLY',ASSET105_CLOCK_FILE=str(offset_path))
 code='import time,json;print(json.dumps([time.time(),time.monotonic()]))'
 for value in ['invalid\n','-1\n','999999999\n']:
  offset_path.write_text(value);p=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True);check('clock invalid offset fails closed '+value.strip(),p.returncode==78)
 offset_path.unlink();p=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True);check('clock missing offset fails closed',p.returncode==78)
 clock_to('2026-12-15T03:00:00+00:00')
 before=time.time();mono=time.monotonic();fake=json.loads(command([sys.executable,'-c',code],env=env));after=time.time()
 check('only child realtime changes, parent and monotonic unchanged',abs(fake[0]-last_target)<3 and abs(fake[1]-mono)<3 and 0<=after-before<3)
 return clock_dir

def load_helpers():
 global q
 sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools'),str(ROOT/'rebuild/qa/worker100')]
 p=ROOT/'qa-foundation/rebuild/qa/period101/period_automation.py'
 assert hashlib.sha1(b'blob '+str(p.stat().st_size).encode()+b'\0'+p.read_bytes()).hexdigest()=='8004fa9b4731c341130c4f7a076e493f0071fc38'
 spec=importlib.util.spec_from_file_location('asset105_foundation',p);q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q);q.ROOT=ROOT/'rebuild'
 spec=importlib.util.spec_from_file_location('asset105_previous_native',ROOT/'rebuild/qa/closing_preview101/native.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old);old.q=q
 return old

def start_pg(clock_dir):
 global cid,name
 name='lajur-asset105-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
 socket_dir=private/'socket';socket_dir.mkdir(mode=0o777);os.chmod(socket_dir,0o777);q.SOCKET=str(socket_dir)
 q.passwords['postgres']=secrets.token_urlsafe(40);os.environ['FIXTURE_ADMIN_PASSWORD']=q.passwords['postgres']
 env=os.environ.copy();env['POSTGRES_PASSWORD']=q.passwords['postgres']
 args=['docker','run','-d','--name',name,'--label','lajur.qa=asset105','--label','lajur.run='+os.environ['GITHUB_RUN_ID'],'--cpus','0.5','--memory','500000000','--memory-swap','500000000','-p','127.0.0.1:5432:5432','--mount','type=bind,source='+str(clock_dir)+',target=/asset105,readonly','--mount','type=bind,source='+str(socket_dir)+',target=/var/run/postgresql','-e','POSTGRES_PASSWORD','-e','LD_PRELOAD=/asset105/libfixture_clock.so','-e','ASSET105_FIXTURE_CLOCK=OWNED_SYNTHETIC_PG_ONLY','-e','ASSET105_CLOCK_FILE=/asset105/offset',IMAGE]
 cid=command(args,timeout=120,env=env).strip();assert re.fullmatch('[0-9a-f]{64}',cid)
 info=json.loads(command(['docker','inspect',cid]))[0]
 check('owned pinned PG container scope',info['Config']['Image']==IMAGE and info['Config']['Labels']['lajur.qa']=='asset105'and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000 and not info['HostConfig']['Privileged']and info['HostConfig']['NetworkMode']!='host'and not info['HostConfig'].get('CapAdd')and len(info['Mounts'])==3)
 until=time.monotonic()+35
 while True:
  try:
   with psycopg.connect(host='127.0.0.1',port=5432,user='postgres',dbname='postgres',password=q.passwords['postgres'],autocommit=True)as c:
    row=c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date::text").fetchone()
    if row==('2026-12-15',):break
  except psycopg.OperationalError:pass
  assert time.monotonic()<until,'Owned PG clock/bootstrap failed';time.sleep(.3)
 check('PG sees controlled date, runner date not changed',row==('2026-12-15',)and datetime.now(timezone.utc).date()==date(2026,12,12))

def connect(role='postgres',**kw):return q.connect(role,**kw)
def fingerprint(company=None):
 with connect()as c:
  return c.execute("SELECT md5(coalesce(string_agg(x::text,''ORDER BY x::text),''))FROM(SELECT to_jsonb(j)x FROM lajur.jurnal j WHERE(%s::uuid IS NULL OR j.perusahaan_id=%s)UNION ALL SELECT to_jsonb(b)FROM lajur.baris_jurnal b WHERE(%s::uuid IS NULL OR b.perusahaan_id=%s)UNION ALL SELECT to_jsonb(a)FROM lajur.audit_posting a WHERE(%s::uuid IS NULL OR a.perusahaan_id=%s))s",(company,)*6).fetchone()[0]

def asset(role,start):
 a=uuid4();h=uuid4();proof=uuid4();day='2026-12-15'
 with connect(role)as c:
  supplier=q.supplier(c)
  c.execute("SELECT lajur.simpan_aset_register62(%s,0,%s,'tambah',%s)",(a,uuid4(),Jsonb(dict(nomor='',nama='Mesin sintetis periode105',kategori='Mesin',catatan='Isolated QA',mode='dengan'))))
  profile=dict(akun_aset='1500',akun_dp='1400',akun_utang='2100',akun_beban='5300',akun_akumulasi='1590',referensi='Explicit synthetic profile')
  c.execute('SELECT lajur.simpan_profil_akun_aset62(%s,%s,0,%s)',(a,uuid4(),Jsonb(profile)))
  c.execute('SELECT lajur.buat_perolehan_aset62(%s,%s,%s,%s,%s,%s,%s,%s)',(h,uuid4(),a,supplier,'pesanan',date(2026,12,15),'PO-'+h.hex,'IDR'))
  c.execute("SELECT lajur.simpan_aset_register62(%s,1,%s,'catat_tiba',%s)",(a,uuid4(),Jsonb(dict(tanggal=day))))
  data=dict(jenis='bast',nomor='BAST-'+proof.hex,digest=hashlib.sha256(proof.bytes).hexdigest(),tanggal_serah_terima=day,tanggal_diterima=day,referensi='Synthetic ownership proof',mengganti='')
  c.execute("SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,0,'catat',%s)",(h,proof,uuid4(),uuid4(),Jsonb(data)))
  c.execute("SELECT lajur.simpan_penerimaan_aset62(%s,%s,%s,%s,1,'terima',%s)",(h,proof,uuid4(),uuid4(),Jsonb(dict(penguasaan='terverifikasi',tanggal_penguasaan=day,referensi_review='Explicit synthetic factual control'))))
  event=uuid4();key=uuid4();data=dict(tanggal=day,jumlah='10000000000',nomor_tagihan='INV-'+h.hex,tanggal_tagihan=day,bukti='Ownership',scope_pajak='tanpa_ppn_biaya_bunga',bunga='0',biaya='0',penerimaan_id=str(proof))
  fp=c.execute("SELECT encode(sha256(convert_to(lajur.snapshot_perolehan_aset62(%s,%s,'akui',%s,NULL)::text,'UTF8')),'hex')",(h,event,Jsonb(data))).fetchone()[0]
  c.execute("SELECT lajur.simpan_perolehan_aset62(%s,%s,%s,'akui',%s,NULL,%s)",(h,event,key,Jsonb(data),fp))
  rev=c.execute('SELECT revisi FROM lajur.aset_register WHERE id=%s',(a,)).fetchone()[0]
  c.execute("SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(a,rev,uuid4(),Jsonb(dict(tanggal=day))))
  activation=uuid4();key=uuid4();data=dict(pengakuan_id=str(event),mulai=start,metode='garis_lurus',umur_bulan='96',residu='400000000',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Explicit isolated temporal fixture; not HMU tax policy')
  before=fingerprint();c.execute("SELECT lajur.simpan_rencana_susut62(%s,%s,%s,'mulai',%s)",(a,activation,key,Jsonb(data)))
  check('manual activation '+role+' is metadata only',fingerprint()==before)
 return a,event

def request(port,target,auth=None):
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=15)
 try:
  c.request('GET',target,headers={'Authorization':auth}if auth else{});r=c.getresponse();raw=r.read(1048577);assert len(raw)<=1048576
  return r.status,json.loads(raw)
 finally:c.close()

def start_rust():
 global process
 from app.internal_channel import Producer,ServerIdentity,encode
 key=secrets.token_bytes(32);boot=secrets.token_hex(16);port=18635
 env={k:v for k,v in os.environ.items()if not k.startswith(('PG','LAJUR_','RAILWAY_','ASSET105_','LD_'))}
 env.update(LAJUR_DB_HOST=q.fixture.HOST,LAJUR_DB_NAME=DB,LAJUR_DB_CA=str(q.ca),LAJUR_ROLE_PASSWORDS_JSON=json.dumps({r:q.passwords[r]for r in ['lajur_pilot_a','lajur_pilot_b']}),LAJUR_INTERNAL_KEY=encode(key),LAJUR_INTERNAL_BOOT=boot,LAJUR_RECEIVING_INTERNAL_PORT=str(port))
 process=subprocess.Popen([str(ROOT/'backend/target/debug/lajur-api')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 producer=Producer(key,boot)
 def auth(role,target):
  with connect()as c:oid=c.execute('SELECT oid::bigint FROM pg_roles WHERE rolname=%s',(role,)).fetchone()[0]
  identity=ServerIdentity(str(q.actors[role]),str(q.companies[role]),role,oid,int(time.time()*1000)+60000)
  return producer.sign(identity,'GET',target,b'','',str(uuid4()))
 deadline=time.monotonic()+8
 while True:
  try:status,_=request(port,'/api/v1/accounting/closing-preview/snapshot?period=2026-12')
  except OSError:
   assert time.monotonic()<deadline and process.poll()is None;time.sleep(.1);continue
  check('native unsigned read rejected',status==403);break
 return port,auth

def preview(port,auth,expected,kind=None):
 target='/api/v1/accounting/closing-preview/snapshot?period=2026-12';status,body=request(port,target,auth('lajur_pilot_a',target));rows=body.get('snapshot',{}).get('outstanding',[])
 check('native preview '+str(expected)+' outstanding '+str(kind),status==200 and len(rows)==expected and body['snapshot']['total_outstanding']==expected and not body['closing_available']and(kind is None or rows[0]['last_kind']==kind))
 return body

def isolation_checks(port,auth,main_asset,other_asset,other_source):
 before=fingerprint();before_b=fingerprint(q.companies['lajur_pilot_b'])
 clock_to('2026-12-20T03:00:00+00:00')
 target='/api/v1/accounting/closing-preview/snapshot?period=2026-12'
 status,a=request(port,target,auth('lajur_pilot_a',target));status_b,b=request(port,target,auth('lajur_pilot_b',target))
 check('asset preview isolates due A from February-only B',status==200 and status_b==200 and a['snapshot']['total_outstanding']==1 and a['snapshot']['outstanding'][0]['document_id']==str(main_asset)and b['snapshot']['total_outstanding']==0 and b['snapshot']['company_id']==str(q.companies['lajur_pilot_b'])and b['snapshot']['journal_count']==1)
 check('both native preview reads leave canonical facts intact',fingerprint()==before)
 try:
  with connect(q.systems['lajur_pilot_b']['role'])as c:c.execute('SELECT lajur.jalankan_susut_aset62(%s,1,1,%s)',(main_asset,uuid4()))
 except psycopg.Error as e:check('foreign System dispatch rejected',e.sqlstate in('42501','P0002','P0003','P0001')and fingerprint()==before,sqlstate=e.sqlstate)
 else:raise AssertionError('Cross-company dispatch accepted')
 clock_to('2027-01-20T03:00:00+00:00')
 try:
  with connect('lajur_pilot_b')as c:
   data=dict(pengakuan_id=str(other_source),mulai='2026-12-15',metode='garis_lurus',umur_bulan='96',residu='400000000',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Negative retrospective activation test')
   c.execute("SELECT lajur.simpan_rencana_susut62(%s,%s,%s,'mulai',%s)",(other_asset,uuid4(),uuid4(),Jsonb(data)))
 except psycopg.Error as e:check('new retrospective activation still rejected',e.sqlstate=='P0003'and 'Aktivasi mencakup' in str(e)and fingerprint()==before)
 else:raise AssertionError('New retrospective activation accepted')
 with connect()as c:
  ids=[r[0]for r in c.execute('SELECT id FROM lajur.jurnal').fetchall()]
  check('correct observer uses canonical number table on source fixture',len(ids)==2 and c.execute('SELECT count(*)FROM lajur.audit_posting WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()==(2,)and c.execute('SELECT count(DISTINCT(perusahaan_id,nomor))FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()==(2,))
  check('tail setup has no depreciation posting',c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat').fetchone()==(0,))
  c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
 target='/api/v1/accounting/closing-preview/snapshot?period=2027-01';status,_=request(port,target,auth('lajur_pilot_a',target));check('inactive creator cannot read native preview',status==403)
 check('tail leaves tenantB financial facts unchanged',fingerprint(q.companies['lajur_pilot_b'])==before_b and fingerprint()==before)

def observer_checks():
 before=fingerprint();before_b=fingerprint(q.companies['lajur_pilot_b'])
 with connect()as c:
  ids=[r[0]for r in c.execute('SELECT id FROM lajur.jurnal').fetchall()]
  audit=c.execute('SELECT count(*)FROM lajur.audit_posting WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()[0]
  number=c.execute('SELECT count(*),count(DISTINCT(perusahaan_id,nomor)),count(DISTINCT nomor)FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()
  report['observer_counts']={'source_journals':len(ids),'source_audits':audit,'number_rows':number[0],'unique_company_number_pairs':number[1],'unique_texts_across_companies':number[2]}
  print('OBSERVER '+json.dumps(report['observer_counts']),flush=True)
  check('canonical source numbers unique per company, not globally',len(ids)==audit==number[0]==number[1]==2)
  check('observer fixture has no depreciation posting',c.execute('SELECT count(*)FROM lajur.entry_susut_kandidat').fetchone()==(0,))
  c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
 with connect('lajur_pilot_a')as c:inactive=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 check('inactive human canonical context empty',inactive==[])
 check('observer leaves both companies financial facts unchanged',fingerprint()==before and fingerprint(q.companies['lajur_pilot_b'])==before_b)

def reuse_proofs():
 records=[]
 for name,digest,head,count,kind in [('REUSED-POSITIVE.json','54315d8439e50896df8f57c6a604bb13bfbabad05444ccbe38ff83a10c6eecb6','0b34591f49272223423334537e2f653cfdb3e348',27,'UndefinedColumn'),('REUSED-ISOLATION.json','19114ba0c5ede7737d479dca566c8d6b97b47dd9d8c092e6e880c3c2b32ab185','79227ce851e026a85de751fd430d3c278dc625d9',14,'AssertionError'),('REUSED-OBSERVER.json','101061ab0fb47676da7e58c7249569ef66c00dd0549423b56a00ece39cd55449','b4682937f077496e594ac6d9ef418d596435c1be',11,'AssertionError'),('REUSED-CONTEXT.json','a77f76b0d6ed804deb3ab2f54635a089a8706f065f07068d3ce1ff63da627120','a695e66759455abb8c8e064cf7d8b0248aa21326',9,'InsufficientPrivilege')]:
  raw=(ROOT/'rebuild/qa/closing_asset105'/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
  e=json.loads(raw);assert e['head']==head and e['status']=='FAILED'and e['failure_type']==kind and len(e['checks'])==count and all(c['status']=='PASS'for c in e['checks'])
  assert e['cleanup']['owned_container_and_anonymous_volume_removed']and e['cleanup']['run_private_directory_removed']and e['clock_shim']==report['clock_shim']
  records.append(dict(file=name,head=head,passed_checks=count,whole_workflow='FAILED; only explicitly passed checks reused'))
 report['reused_native']={'records':records,'runs':[48956649372,48957531094,48958317922,48958745366],'positive_depreciation_or_native_API_tests_rerun':False}

def context_checks():
 before=fingerprint()
 with connect('lajur_pilot_a')as c:a=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 with connect('lajur_pilot_b')as c:b=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 check('genuine active human contexts scoped',a==[(q.actors['lajur_pilot_a'],q.companies['lajur_pilot_a'])]and b==[(q.actors['lajur_pilot_b'],q.companies['lajur_pilot_b'])])
 with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
 with connect('lajur_pilot_a')as c:inactive=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 check('inactive human canonical context empty',inactive==[])
 with connect('lajur_pilot_b')as c:other=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 # Direct System access to this human getter was correctly denied in48958745366.
 # Do not retry, grant it, or probe a different getter. Actual System posting is reused.
 check('other tenant human context survives revocation',other==b)
 with connect()as c:counts=c.execute('SELECT(SELECT count(*)FROM lajur.jurnal),(SELECT count(*)FROM lajur.aset_register),(SELECT count(*)FROM lajur.entry_susut_kandidat)').fetchone()
 check('context-only fixture no assets or postings and facts unchanged',counts==(0,0,0)and fingerprint()==before)

def revocation_tail_checks():
 before=fingerprint()
 with connect('lajur_pilot_b')as c:before_b=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
 with connect('lajur_pilot_b')as c:after_b=c.execute('SELECT * FROM lajur.konteks()').fetchall()
 check('remaining tenantB context unchanged after tenantA creator revoked',before_b==after_b==[(q.actors['lajur_pilot_b'],q.companies['lajur_pilot_b'])])
 with connect()as c:counts=c.execute('SELECT(SELECT count(*)FROM lajur.jurnal),(SELECT count(*)FROM lajur.aset_register),(SELECT count(*)FROM lajur.entry_susut_kandidat)').fetchone()
 check('final tail fixture zero assets journals depreciation and unchanged facts',counts==(0,0,0)and fingerprint()==before)

def main():
 global private,cid,q
 assert sys.argv[1:]in([],['--isolation-only'],['--observer-only'],['--context-only'],['--revocation-tail-only'])
 isolation_only=sys.argv[1:]==['--isolation-only'];observer_only=sys.argv[1:]==['--observer-only'];context_only=sys.argv[1:]==['--context-only'];tail_only=sys.argv[1:]==['--revocation-tail-only']
 out=scope();out.mkdir();private=Path(tempfile.mkdtemp(prefix='asset105-',dir=os.environ['RUNNER_TEMP']));os.chmod(private,0o755)
 report['head']=command(['git','rev-parse','HEAD']).strip();report['status']='RUNNING'
 try:
  clock_dir=compile_review_clock();old=load_helpers();start_pg(clock_dir)
  q.ca=old.fixture_tls(cid,private);q.install();q.prepare_worker_periods()
  if tail_only:
   reuse_proofs();revocation_tail_checks()
   report['status']='VERIFIED_FINAL_TAIL_WITH_REUSED_NATIVE_OBSERVER_CONTEXT';return
  if context_only:
   reuse_proofs();context_checks()
   report['status']='VERIFIED_CONTEXT_DELTA_PLUS_REUSED_NATIVE_AND_OBSERVER';return
  with connect()as c:
   for company in q.companies.values():
    for m in [1,2]:c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir)VALUES(%s,%s,%s,%s)',(uuid4(),company,date(2027,m,1),date(2027,m,calendar.monthrange(2027,m)[1])))
    assert c.execute("SELECT count(*)FROM lajur.rekening WHERE perusahaan_id=%s AND kode IN('1400','1500','1590','2100','5300')AND aktif",(company,)).fetchone()==(5,)
  main_asset,main_source=asset('lajur_pilot_a','2026-12-15');other_asset,other_source=asset('lajur_pilot_b','2027-02-01')
  with connect()as c:
   c.execute(sql.SQL('CREATE DATABASE {} TEMPLATE postgres').format(sql.Identifier(DB)))
  original=q.fixture.parameters
  def parameters(*a,**kw):return original(*a,**kw)|{'dbname':DB}
  q.fixture.parameters=parameters
  with connect()as c:
   c.execute(sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC').format(sql.Identifier(DB)))
   for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(v['role']for v in q.systems.values())]:c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(DB),sql.Identifier(role)))
  before_b=fingerprint(q.companies['lajur_pilot_b'])
  if observer_only:
   reuse_proofs();observer_checks()
   report['status']='VERIFIED_COMPOSED_NATIVE_PROOF_PLUS_SQL_OBSERVER_DELTA';return
  port,auth=start_rust()
  if isolation_only:
   previous=ROOT/'rebuild/qa/closing_asset105/REUSED-POSITIVE.json';raw=previous.read_bytes();assert hashlib.sha256(raw).hexdigest()=='54315d8439e50896df8f57c6a604bb13bfbabad05444ccbe38ff83a10c6eecb6'
   evidence=json.loads(raw);assert evidence['head']=='0b34591f49272223423334537e2f653cfdb3e348'and evidence['status']=='FAILED'and evidence['failure_type']=='UndefinedColumn'
   assert len(evidence['checks'])==27 and all(c['status']=='PASS'for c in evidence['checks'])and evidence['cleanup']['owned_container_and_anonymous_volume_removed']
   assert report['clock_shim']==evidence['clock_shim']
   report['reused_positive']={'run':48956649372,'passed_checks':27,'whole_workflow':'FAILED at optional observer, not represented as green','source':evidence['head'],'artifact_sha256':'d409a3b85c13f7a495c57cfbd065f5e215dd754045582892a75a8ac2655ccf87','two_due_journals_replayed_in_this_run':False}
   isolation_checks(port,auth,main_asset,other_asset,other_source)
   report['status']='VERIFIED_REUSED_POSITIVE_PLUS_NATIVE_ISOLATION_DELTA';return
  clock_to('2026-12-19T16:59:00+00:00');before=fingerprint();tick=asyncio.run(q.worker('aset_susut62_runner'));check('before Jakarta20th no depreciation',tick['selected']==0 and fingerprint()==before)
  clock_to('2026-12-20T03:00:00+00:00')
  with connect()as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal=%s',(q.companies['lajur_pilot_a'],date(2026,12,1)))
  preview(port,auth,1);before=fingerprint();tick=asyncio.run(q.worker('aset_susut62_runner'))
  check('closed December holds real due System event',tick['failed']==1 and tick['committed']==0 and fingerprint()==before)
  preview(port,auth,1,'gagal')
  with connect(q.systems['lajur_pilot_a']['role'])as c:queue=c.execute('SELECT * FROM lajur.aset_susut_jatuh_tempo62(%s,%s)',(5,[])).fetchall()
  check('failed cooldown queue empty is not completion',not queue)
  with connect()as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND awal=%s',(q.companies['lajur_pilot_a'],date(2026,12,1)))
  # Whole synthetic calendar advances; no receipt timestamp is edited.
  clock_to('2026-12-20T03:06:00+00:00');tick=asyncio.run(q.worker('aset_susut62_runner'))
  check('first automatic positive System posting succeeds',tick['committed']==1 and tick['failed']==0)
  preview(port,auth,0)
  first=fingerprint()
  with connect()as c:
   row=c.execute("SELECT permintaan_id,jurnal_id,pengguna_id,tanggal,jumlah FROM lajur.pelaksanaan_susut63 WHERE aset_id=%s AND jenis='berhasil'",(main_asset,)).fetchone();assert row
  check('first book date and System actor exact',str(row[3])=='2026-12-20'and row[4]==100000000 and str(row[2])==q.systems['lajur_pilot_a']['actor'])
  with connect(q.systems['lajur_pilot_a']['role'])as c:c.execute('SELECT lajur.jalankan_susut_aset62(%s,1,1,%s)',(main_asset,row[0]))
  with ThreadPoolExecutor(max_workers=2)as pool:list(pool.map(lambda _:asyncio.run(q.worker('aset_susut62_runner')),range(2)))
  check('receipt replay and two worker ticks do not duplicate',fingerprint()==first)
  with connect()as c:c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(q.actors['lajur_pilot_a'],))
  clock_to('2027-01-20T03:00:00+00:00');tick=asyncio.run(q.worker('aset_susut62_runner'))
  check('second positive System posting with creator inactive',tick['committed']==1 and tick['failed']==0)
  after=fingerprint();asyncio.run(q.worker('aset_susut62_runner'));check('second monthly replay stable',fingerprint()==after)
  with connect()as c:
   rows=c.execute("SELECT p.ordinal,p.tanggal,p.jumlah,p.pengguna_id,p.jurnal_id,j.diposting_oleh,sum(b.debit),sum(b.kredit),count(*)FROM lajur.pelaksanaan_susut63 p JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(p.perusahaan_id,p.jurnal_id)JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE p.aset_id=%s AND p.jenis='berhasil'GROUP BY p.ordinal,p.tanggal,p.jumlah,p.pengguna_id,p.jurnal_id,j.diposting_oleh ORDER BY p.ordinal",(main_asset,)).fetchall()
   check('two exact balanced monthly journals and immutable System provenance',len(rows)==2 and [(r[0],str(r[1]),r[2],r[6],r[7],r[8])for r in rows]==[(1,'2026-12-20',100000000,100000000,100000000,2),(2,'2027-01-20',100000000,100000000,100000000,2)]and all(str(r[3])==q.systems['lajur_pilot_a']['actor']and r[3]==r[5]for r in rows))
   check('accumulated2million netbook98million',sum(r[2]for r in rows)==200000000 and 10000000000-sum(r[2]for r in rows)==9800000000)
   sums=c.execute('SELECT sum(debit),sum(kredit)FROM lajur.baris_jurnal').fetchone();check('all canonical journals balanced',sums[0]==sums[1])
   ids=[r[4]for r in rows];legs=c.execute('SELECT DISTINCT akun FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s)',(ids,)).fetchall();check('depreciation never changes cash payable or stock accounts',set(x[0]for x in legs)=={'5300','1590'})
   check('schema74 seal unchanged',c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone()[0]=='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206')
  with connect()as c:
   amounts=dict(c.execute("SELECT akun,sum(debit-kredit)FROM lajur.baris_jurnal WHERE perusahaan_id=%s AND akun IN('1500','1590')GROUP BY akun",(q.companies['lajur_pilot_a'],)).fetchall())
   check('netbook reconciles to actual canonical GL',amounts=={'1500':10000000000,'1590':-200000000}and sum(amounts.values())==9800000000)
   check('one audit and unique number per depreciation journal',c.execute('SELECT count(*)FROM lajur.audit_posting WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()==(2,)and c.execute('SELECT count(DISTINCT(perusahaan_id,nomor))FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(%s)',(ids,)).fetchone()==(2,))
  before=fingerprint()
  try:
   with connect('lajur_pilot_b')as c:
    data=dict(pengakuan_id=str(other_source),mulai='2026-12-15',metode='garis_lurus',umur_bulan='96',residu='400000000',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Negative retrospective activation test')
    c.execute("SELECT lajur.simpan_rencana_susut62(%s,%s,%s,'mulai',%s)",(other_asset,uuid4(),uuid4(),Jsonb(data)))
  except psycopg.Error as e:check('new retrospective activation still rejected',e.sqlstate=='P0003'and 'Aktivasi mencakup' in str(e)and fingerprint()==before)
  else:raise AssertionError('New retrospective activation accepted')
  check('tenantB financial fingerprint unchanged',fingerprint(q.companies['lajur_pilot_b'])==before_b)
  before=fingerprint()
  try:
   with connect(q.systems['lajur_pilot_b']['role'])as c:c.execute('SELECT lajur.jalankan_susut_aset62(%s,1,1,%s)',(main_asset,uuid4()))
  except psycopg.Error as e:check('foreign System dispatch rejected',e.sqlstate in('42501','P0002','P0003','P0001')and fingerprint()==before,sqlstate=e.sqlstate)
  else:raise AssertionError('Cross-company dispatch accepted')
  target='/api/v1/accounting/closing-preview/snapshot?period=2027-01';status,_=request(port,target,auth('lajur_pilot_a',target));check('inactive creator cannot read native preview',status==403)
  report['worker_results']=q.report.get('worker_results',[]);report['status']='VERIFIED_NATIVE_ASSET74_TEMPORAL_FIXTURE_ONLY'
 except BaseException as e:
  report.update(status='FAILED',failure_type=type(e).__name__,failure_message=str(e)[:300]);traceback.print_exc();raise
 finally:
  if process is not None:
   process.terminate()
   try:process.wait(timeout=8)
   except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
  removed=False
  if cid is not None:
   info=json.loads(command(['docker','inspect',cid]))[0];assert info['Config']['Labels']['lajur.qa']=='asset105'and info['Name']=='/'+name
   command(['docker','rm','-f','-v',cid]);removed=not command(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
  if private is not None:
   # The service may own socket files; remove only this run's exact directory.
   command(['sudo','rm','-rf','--',str(private)])
  report['cleanup']={'owned_container_and_anonymous_volume_removed':removed,'rust_stopped':process is None or process.poll()is not None,'run_private_directory_removed':private is None or not private.exists(),'real_clock_changed':False}
  (out/'asset105.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
if __name__=='__main__':main()
