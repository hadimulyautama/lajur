"""Revised119 immutable-image/operator/curated-reader/worker delta only.
No TLS bypass or claim of genuine RustHTTP. Original operator cases, monthly7,
Reports9+7 and recovery4 are reused only in their unchanged historical scopes.
"""
import json,os,sys,time,subprocess,tempfile,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BRANCH='refs/heads/diag/month-runtime110-native'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/qa108/src/rebuild/qa/next108']
 from uuid import uuid4
 from calendar import monthrange
 from datetime import timedelta
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import asyncio,psycopg,native_startup75 as setup
 from month_preview_fixture110 import purchase
 from app import startup75 as before,startup76 as candidate,migration_ownership_core as core,next110_startup as ready,jadwal_runner as engine,aset_susut62_runner as asset_runner
 checks=[]
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 def read(role,q,args=()):
  with setup.admin()as c:c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));c.commit();c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');r=c.execute(q,args).fetchone();c.execute('ROLLBACK');return r
 def write(role,q,args=()):
  with setup.admin()as c:c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));c.commit();c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');r=c.execute(q,args).fetchone();c.execute('COMMIT');return r
 with tempfile.TemporaryDirectory(prefix='month-runtime110-')as temp:
  root=Path(temp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();before.execute75(core,Path('/app/approved75'),root/'old',str(uuid4()),os.environ['CANDIDATE_SHA'])
   with setup.admin()as c:old=candidate.facts(core,c,time.monotonic()+90)
   manifest,_=candidate.load_artifact(Path('/app/approved76'))
   first=candidate.execute76(core,Path('/app/approved76'),root/'new',str(uuid4()),os.environ['CANDIDATE_SHA'])
   replay=candidate.execute76(core,Path('/app/approved76'),root/'replay',str(uuid4()),os.environ['CANDIDATE_SHA'])
   with setup.admin()as c:
    candidate.same_facts(old,candidate.facts(core,c,time.monotonic()+90));systems=[r[0]for r in c.execute('SELECT role_name::text FROM lajur.eksekutor_perusahaan41 ORDER BY perusahaan_id')];assert len(systems)==2
   check('actual revised76 image artifact installs once and replay does not invoke SQL; canonical facts retained',first.get('sql_invoked')is True and replay==dict(status='VERIFIED_TARGET_NOOP',sql_invoked=False)and not core.GLOBAL_OWNER.exists())
   for role in['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']+systems:
    with setup.admin()as c:
     c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));c.commit();c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
     good=ready.feature_ready(c)if role in systems else ready.ready(c)
     assert good and c.execute("SELECT has_table_privilege(current_user,'lajur.migrasi_modul','SELECT'),has_function_privilege(current_user,'lajur._metadata_penyesuaian108(text[])','EXECUTE')").fetchone()==(False,False)
     c.execute('ROLLBACK')
   check('staffA staffB identity and both Systems validate new119 metadata without raw-registry or private-RPC grants',True)
   role='lajur_pilot_a';actor,company=read(role,'SELECT *FROM lajur.konteks()');server,day=read(role,"SELECT CURRENT_DATE,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date");today=min(server,day)
   start=today.replace(day=1)-timedelta(days=1);end=start;start=start.replace(day=1)
   with setup.admin()as c:
    rows=c.execute('SELECT id,awal,akhir FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND %s BETWEEN awal AND akhir',(company,start,end)).fetchall();assert len(rows)==1
    period,s,e=rows[0];c.execute('UPDATE lajur.periode SET awal=%s,akhir=%s WHERE id=%s',(start,end,period))
    if s<start:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,s,start-timedelta(days=1)))
    if e>end:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,end+timedelta(days=1),e))
    other_before=c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id<>%s ORDER BY id',(company,)).fetchall();journals=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]
   payload=dict(company_id=str(company),**{'from':str(start),'to':str(end)},page=1,account_page=1,per_page=20)
   monthly=read(role,"SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload),))[0];period_preview=read(role,"SELECT lajur.baca_kontrol_periode_buku('preview',%s)",(Jsonb(dict(period_id=str(period))),))[0]['snapshot'];assert monthly==period_preview and monthly['total_outstanding']==0
   command=dict(company_id=str(company),period_id=str(period),request_id=str(uuid4()),action='close',expected_revision=0,reason='Uji kontrol periode kandidat119')
   ack=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(command),))[0];again=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(command),))[0]
   reopening=command|dict(request_id=str(uuid4()),action='reopen',expected_revision=1,closed_event_id=ack['current']['closed_event_id'])
   opened=write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(reopening),))[0]
   with setup.admin()as c:unchanged=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0]==journals and c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id<>%s ORDER BY id',(company,)).fetchall()==other_before
   check('new monthly facade equals canonical period preview and existing Close replay Reopen remain audited without journal or foreign-period mutation',again['replayed']is True and ack['receipt']['id']==again['receipt']['id']and opened['current']['open']is True and opened['current']['revision']==2 and unchanged)
   supplier=uuid4();write(role,'SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(supplier,['pemasok'],'Pemasok Uji Runtime119','','','','',Jsonb({}),''));write(role,"SELECT lajur.buat_rekening('1420','Uang Muka Pemasok Uji','aset','debit','1000')")
   ctx=dict(role=role,read=read,write=write,today=today,supplier=supplier);first_purchase=purchase(ctx,60_000_000)
   with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,first_purchase['doc'],first_purchase['unit'])).fetchone()
   row=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,));write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,row[0],uuid4(),Jsonb(dict(nomor=row[1],nama=row[2],kategori=row[3],catatan=row[4],mode='tanpa'))));revision=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0];write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,revision,uuid4(),Jsonb(dict(tanggal=str(today)))))
   improvement=purchase(ctx,10_000_000,parent)
   with setup.admin()as c:source=c.execute('SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,improvement['doc'])).fetchone()[0]
   data=dict(versi='0',jenis='renovasi',efektif=str(today),alasan='Sumber uji runtime119',referensi='Sumber '+str(source),komponen='',sumber=str(source)+':1',jumlah='100000.00',umur='',residu='',mulai='')
   preview=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0];write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=preview['fingerprint']))))
   book=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]
   check('public Purchasing and canonical asset reader retain one adopted70m parent under revised119 guard',book['cost']==book['book_value']==70_000_000 and book['accumulated']==0 and book['book_verified']is True)
   async def connect(role=None):
    c=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=False);await c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role or'lajur_pilot_identity')));await c.commit();return c
   with setup.admin()as c:ledger=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
   async def scan():return await engine.tick(engine.State(),asyncio.Event(),asset_runner.spec(),connect=connect)
   scan_result=asyncio.run(scan())
   with setup.admin()as c:
    same=c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()==ledger
    connections=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
   check('actual shared worker scans two Systems and records health under revised seal with no due posting or leaked connections',not scan_result.get('not_ready')and not scan_result['timed_out']and scan_result['errors']==scan_result['failed']==scan_result['selected']==scan_result['committed']==0 and scan_result['scanned_roles']==2 and scan_result['health_updates']==2 and scan_result['health_errors']==0 and same and connections==0)
   print('NEXT110_MONTH_RUNTIME_RESULT='+json.dumps(dict(status='VERIFIED_NATIVE_REVISED119_IMAGE_OPERATOR_READERS_AND_EMPTY_WORKER_NOT_TLS',checks=checks,worker_scan=scan_result,module=ready.MODULE,registry_sha256=ready.REGISTRY_SHA,sql_sha256=candidate.SQL_SHA,manifest_sha256=candidate.MANIFEST_SHA,monthly_cutoff=monthly['cutoff'],book_minor=book['book_value'],beta_changed=False,full_ci=False,limits=['Approved local-peer fixture seam, not actual RustHTTP/privateTLS or web-container boot','Worker scan only; unchanged positive-due proof is reused separately','Not final normal recovery forward images or complete shared1080 oracle']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_MONTH_RUNTIME_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1900],passed=checks)),flush=True);raise

def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT110_MONTH_RUNTIME_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped revised76 fixture command failed: '+args[0]+' '+r.stderr[-500:])
 return r.stdout
def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')==BRANCH and not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==BRANCH
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-month-runtime110-'+rid+'-'+attempt;started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',os.environ['PERIOD_QA_IMAGE'],'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770']);started=True
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned revised76 fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_month_runtime110.py','--inside'],600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_MONTH_RUNTIME_RESULT=')];assert len(lines)==1;print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH_RUNTIME110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-month-runtime110-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 assert json.loads(found.stdout)[0]['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH_RUNTIME110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:assert not sys.argv[1:];host()
