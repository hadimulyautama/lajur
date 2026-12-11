"""Read-only metadata-seed preflight and private file staging, never DB writes."""
from pathlib import Path
import ast,json,hashlib,subprocess,io,tarfile,uuid
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-integrated2.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
out=Q/'ASSET74-METADATA65-MANIFEST-PREFLIGHT-v2.json';assert not out.exists();harness=W/'tests/direct_return74/metadata_seed65_history74_draft.py';assert hashlib.sha256(harness.read_bytes()).hexdigest()=='b005e7391fe6fa8f7fc449744135f7034c56fe4eb916cb9244b8332b85ff0933'
source=json.loads((Q/'ASSET74-HISTORY-SOURCE-RESUME-v2.json').read_text());assert source['status']=='PASS_NEW_PUBLIC_ASSET65_TWO_UNITS_READY_FOR_METADATA_FIXTURE'
seal=json.loads((Q/'INTEGRATED74-FINAL-APPLY.json').read_text());assert seal['status']=='PASS_OWNED_FINAL_DELTA_APPLY'
ready=json.loads((Q/'CANDIDATE74-INTEGRATED2-FINAL-READINESS.json').read_text());assert ready['status']=='PASS_NATIVE_SYNC_ASYNC_HEALTH_SYSTEM_SELECTOR_FIXTURE_ONLY'
drain=json.loads((Q/'HTTP74-INTEGRATED2-DRAIN.json').read_text());assert drain['status']=='PASS_EXACT_OWNED_RUNTIME_DRAINED'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
mod=ast.parse(harness.read_text());source_sql=ast.literal_eval(next(n.value for n in mod.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SOURCE_SQL'for t in n.targets)))
child=r"""from pathlib import Path
import sys,json,hashlib
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74-final32'];import psycopg
from app import financial_startup74 as gate
p=json.load(sys.stdin);a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
 result=dict(database_oid=c.execute("SELECT oid::bigint FROM pg_database WHERE datname=current_database()").fetchone()[0],table_count=c.execute("SELECT count(*)FROM pg_tables WHERE schemaname='lajur'").fetchone()[0],sequence_count=c.execute("SELECT count(*)FROM pg_sequences WHERE schemaname='lajur'").fetchone()[0],database_timezone=c.execute("SELECT current_setting('TimeZone')").fetchone()[0],binding_body_sha256=c.execute("SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid='lajur.binding_susut_posting_kandidat(uuid)'::regprocedure").fetchone()[0],registry_sha256=gate.MIGRATION_SHA,catalogue_sha256=gate.EXPECTED)
 assert c.execute(gate.CATALOG).fetchone()==(gate.EXPECTED,)
 result['principals']={}
 for key,company,role_oid in c.execute("SELECT CASE WHEN perusahaan_id=%s THEN'a'ELSE'b'END,perusahaan_id::text,role_oid::bigint FROM lajur.eksekutor_perusahaan41",('831c5c06-9595-4019-b496-bf1d363050a6',)):
  result['principals'][key]=dict(company_id=company,role='lajur_sistem_'+company.replace('-',''),role_oid=role_oid)
 result['assets']=[]
 for index,item in enumerate(sorted(p['assets'],key=lambda x:x['asset_id'])):
  rows=c.execute(p['source_sql'],(p['company'],p['document'],item['unit_id'])).fetchall();assert len(rows)==1
  unit,recognition,parent,child,register,profile,version,received,journal=rows[0]
  assert register['mode']=='dengan'and register['tanggal_siap']=='2026-10-01'and recognition['basis']==10000000000
  result['assets'].append(dict(variant='normal'if index==0 else'race',document_id=p['document'],version_id=version['id'],revision=version['revisi'],unit_id=unit['unit_id'],asset_id=unit['aset_id'],acquisition_id=unit['perolehan_id'],recognition_event_id=parent['id'],recognition_child_id=recognition['pengakuan_anak']))
 result['accounts_verified']=[]
 for code,kind,normal in [('1700','aset','debit'),('1790','aset','kredit'),('6100','beban','debit')]:
  row=c.execute('SELECT kategori,saldo_normal,aktif,NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode))FROM lajur.rekening r WHERE(perusahaan_id,kode)=(%s,%s)',(p['company'],code)).fetchone();assert row==(kind,normal,True,True),(code,row);result['accounts_verified'].append(code)
result['expected_due_before']={}
for key,item in result['principals'].items():
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',user=item['role'],password=a['db_passwords'][item['role']],dbname='postgres',sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION READ ONLY');rows=[x[0]for x in c.execute('SELECT *FROM lajur.aset_susut_jatuh_tempo62(%s,%s)',(10,[]))];assert rows==[];result['expected_due_before'][key]=rows
result.update(status='PASS_METADATA65_SOURCE_JOIN_ACCOUNTS_QUEUES_READONLY_PREFLIGHT',operation=p['operation'],container=p['container'],full_ci=False,beta_touched=False);print(json.dumps(result))
"""
payload=dict(assets=source['assets'],source_sql=source_sql,company=source['company'],document=source['ids']['document'],operation=m['operation'],container=m['container'])
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),text=True,capture_output=True,timeout=40);out.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:out.write_text(json.dumps(dict(status='STOP_READONLY_METADATA65_PREFLIGHT',error=x.stderr[-2500:]),indent=2)+'\n');print(x.stderr[-2500:]);raise SystemExit(x.returncode)
r=json.loads(x.stdout);out.write_text(json.dumps(r,indent=2)+'\n');folder='/var/lib/postgresql/return74-bootstrap/history65-final32-input'
closure=dict(status='PASS_FINAL32_FIXTURE_SEAL_AND_READINESS_BOUND_TO_OPERATION',operation=m['operation'],container=m['container'],module_sha256=seal['module_sha256'],catalogue_sha256=seal['catalogue'],seal_receipt_sha256=hashlib.sha256((Q/'INTEGRATED74-FINAL-APPLY.json').read_bytes()).hexdigest(),readiness_receipt_sha256=hashlib.sha256((Q/'CANDIDATE74-INTEGRATED2-FINAL-READINESS.json').read_bytes()).hexdigest())
h=dict(r,kind='ROOT_APPROVED_METADATA65_HISTORY74_SEED_ONLY',root_reviewed=True,harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),operation=m['operation'],container=m['container'],database='postgres',runtime_source='/var/lib/postgresql/metadata74-final32',source_pins={'app/'+k:v for k,v in ready['source_files'].items()},source_fixture_manifest=folder+'/fixture.json',source_fixture_manifest_sha256=hashlib.sha256(mp.read_bytes()).hexdigest(),background_workers_off=True,runtime_stopped=True,unresolved_operations_closed=True,allow_dispatch=False,company_id=source['company'],human_role='lajur_pilot_b',accounts=dict(ASSET='1700',ACCUM='1790',EXPENSE='6100'),output='/var/lib/postgresql/return74-bootstrap/history65-final32-proof')
for row in h['assets']:row.update(plan_id=str(uuid.uuid4()),activation_key=str(uuid.uuid4()))
files={'fixture.json':mp.read_bytes(),'source65.json':(Q/'ASSET74-HISTORY-SOURCE-RESUME-v2.json').read_bytes(),'runtime-drain.json':(Q/'HTTP74-INTEGRATED2-DRAIN.json').read_bytes(),'final-seal.json':(json.dumps(closure,indent=2)+'\n').encode(),'metadata_seed65.py':harness.read_bytes()}
h['receipts']=[dict(path=folder+'/'+name,sha256=hashlib.sha256(files[name]).hexdigest(),expected_status=json.loads(files[name])['status'])for name in ['source65.json','runtime-drain.json','final-seal.json']]
files['ASSET74-HISTORY-SOURCE.json']=(json.dumps(h,indent=2)+'\n').encode();stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as tf:
 for name,data in files.items():
  entry=tarfile.TarInfo(name);entry.size=len(data);entry.mode=0o600;entry.uid=entry.gid=999;tf.addfile(entry,io.BytesIO(data))
subprocess.run(d+['exec','-u','postgres',m['container'],'mkdir','-m','700',folder],check=True,capture_output=True)
subprocess.run(d+['exec','-i','-u','postgres',m['container'],'tar','-C',folder,'-xf','-'],input=stream.getvalue(),check=True,capture_output=True)
r.update(staged_folder=folder,manifest_sha256=hashlib.sha256(files['ASSET74-HISTORY-SOURCE.json']).hexdigest(),seed_executed=False);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['assets','principals']}))
