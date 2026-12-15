"""Image-extracted normal/recovery/normal app read against retained source76 facts.
No database rollback, TLS override, real data or old worker test rerun.
"""
import json,os,sys,time,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import hashlib,secrets
 from uuid import uuid4
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import startup75 as old,startup76 as candidate,migration_ownership_core as core,next110_startup as readiness
 checks=[]
 def check(name,v):assert v,name;checks.append(dict(name=name,status='PASS'))
 def connect(who):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(who)));return c
 def read(who,q,args=()):
  with connect(who)as c:c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');r=c.execute(q,args).fetchone();c.execute('ROLLBACK');return r
 def write(who,q,args=()):
  with connect(who)as c:c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');r=c.execute(q,args).fetchone();c.execute('COMMIT');return r
 with tempfile.TemporaryDirectory(prefix='recovery76-owned-')as tmp:
  root=Path(tmp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();old.execute75(core,Path('/app/approved75'),root/'old',str(uuid4()),os.environ['CANDIDATE_SHA'])
   candidate.execute76(core,Path('/app/approved76'),root/'new',str(uuid4()),os.environ['CANDIDATE_SHA'])
   role='lajur_pilot_a';actor,company=read(role,'SELECT *FROM lajur.konteks()');other_actor,other_company=read('lajur_pilot_b','SELECT *FROM lajur.konteks()')
   # Existing Purchasing65 validates CURRENT_DATE while the orchestration uses
   # WIB. Use a legitimate book date accepted by BOTH actual server calendars;
   # preserve the same default session timezone as human/System app connections.
   # Do not change clocks, timestamp serialization, guards or operational data.
   server_date,business_day=read(role,"SELECT CURRENT_DATE,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date")
   today=min(server_date,business_day)
   supplier=uuid4();write(role,'SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(supplier,['pemasok'],'Pemasok Perbaikan Uji','','','','',Jsonb({}),''))
   write(role,"SELECT lajur.buat_rekening('1420','Uang Muka Pemasok Uji','aset','debit','1000')")
   write(role,"SELECT lajur.buat_rekening('1510','Aset Dalam Pengerjaan Uji','aset','debit','1000')")
   def purchase(amount,parent=None,kind='kapitalisasi_sumber',ready=True,units=1,doc_kind='pembelian',before_recognition=None,book_day=None,revise_receipt=False):
    doc,item,unit,version,receipt,event,key=[uuid4()for _ in range(7)]
    day=book_day or today
    assert units in(1,2)and amount%units==0
    unit_price=amount//units
    raw=dict(pemasok=str(supplier),tanggal=str(day),berlaku_sampai='',nomor_pemasok='',termin='',referensi='Uji sumber '+str(doc),pesan='',item=[dict(id=str(item),produk='',nama='Barang atau pekerjaan uji',jenis='Peralatan',merek='',model='',spesifikasi='',deskripsi='',jumlah=str(units),satuan='unit',harga=f'{unit_price//100}.{unit_price%100:02d}')])
    if parent:raw['tujuan_perbaikan']=[dict(item_id=str(item),asset_id=str(parent),kind=kind,policy_reference='Kebijakan buku sintetis eksplisit',ready_on=str(day)if ready else None)]
    write(role,"SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,0,'buat',%s,%s,NULL,'')",(doc,version,uuid4(),doc_kind,Jsonb(raw)))
    received=dict(tanggal=str(day),tanggal_penguasaan=str(day),nomor_bukti='QA-'+str(doc),referensi='Bukti uji',penguasaan='terverifikasi',unit=[dict(id=str(u),item=str(item),jumlah='1',serial='',lokasi='Lokasi uji')for u in [unit]+[uuid4()for _ in range(units-1)]])
    write(role,"SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,0,'catat',%s)",(doc,receipt,uuid4(),Jsonb(received)))
    if revise_receipt:
     receipt=uuid4();received['referensi']='Versi penerimaan kedua sintetis'
     write(role,"SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,1,'ubah',%s)",(doc,receipt,uuid4(),Jsonb(received)))
    before=before_recognition(doc)if before_recognition is not None else None
    data=dict(tanggal=str(day),tanggal_tagihan=str(day),nomor_tagihan='INV-'+str(doc),penerimaan=str(receipt),scope_pajak='tanpa_ppn_biaya_bunga',biaya='0',bunga='0',akun_utang='2100',akun_dp='1420',item=[dict(id=str(item),harga=f'{unit_price//100}.{unit_price%100:02d}',akun_aset='1510'if kind=='reklas_dari_pengerjaan'else'1500')],bukti='Pengakuan uji '+str(event))
    snap=read(role,"SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.pratinjau_keuangan_pembelian65(%s,%s,'akui',%s,NULL)s)x",(doc,event,Jsonb(data)))
    call=(doc,event,key,'akui',Jsonb(data),None,snap[1]);write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',call)
    return dict(doc=doc,item=item,unit=unit,version=version,receipt=receipt,event=event,key=key,input=data,call=call,amount=amount,before_recognition=before)

   source=purchase(60_000_000)
   with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,source['doc'],source['unit'])).fetchone()
   row=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
   write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,row[0],uuid4(),Jsonb(dict(nomor=row[1],nama=row[2],kategori=row[3],catatan=row[4],mode='tanpa'))))
   revision=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
   write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,revision,uuid4(),Jsonb(dict(tanggal=str(today)))))
   improvement=purchase(10_000_000,parent)
   with setup.admin()as c:journal=c.execute('SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,improvement['doc'])).fetchone()[0]
   data=dict(versi='0',jenis='renovasi',efektif=str(today),alasan='Adopsi sumber untuk proof pemulihan',referensi='Sumber '+str(journal),komponen='',sumber=str(journal)+':1',jumlah='100000.00',umur='',residu='',mulai='')
   preview=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
   write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=preview['fingerprint']))))
   book=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]
   check('full76 public writer retains one adjusted parent with cost/book70 and no depreciation',book['cost']==book['book_value']==70_000_000 and book['accumulated']==0 and book['book_verified']is True)
   token=secrets.token_urlsafe(36);csrf=secrets.token_urlsafe(36)
   with setup.admin()as c:c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval'1 hour')",(hashlib.sha256(token.encode()).hexdigest(),actor,company,hashlib.sha256(csrf.encode()).hexdigest()))
   configuration=root/'probe-session.json';configuration.write_text(json.dumps(dict(token=token,company=str(company),asset=str(parent),name=book['name'],secret=secrets.token_urlsafe(36))));configuration.chmod(0o600)
   table_names=['revisi_penyesuaian_aset_kandidat','komponen_penyesuaian_aset_kandidat','rencana_komponen_aset_kandidat','ruang_revisi_aset_kandidat','receipt_penyesuaian_aset_kandidat','klaim_sumber_penyesuaian_aset_kandidat','pelaksanaan_komponen_aset_kandidat','alokasi_perbaikan_pembelian']
   def facts():
    with setup.admin()as c:
     base=candidate.facts(core,c,time.monotonic()+90)
     extra={n:c.execute(sql.SQL("SELECT md5(coalesce(string_agg(row_to_json(x)::text,'|'ORDER BY row_to_json(x)::text),''))FROM lajur.{} x").format(sql.Identifier(n))).fetchone()[0]for n in table_names}
     return base,extra
   before=facts();observed=[]
   for profile in('normal','recovery','normal'):
    result=subprocess.run(['/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/recovery76/application_probe.py','/qa108/profiles/'+profile,str(configuration)],text=True,capture_output=True,timeout=25)
    if result.returncode:raise RuntimeError('Image-extracted app GET failed: '+result.stderr[-1800:])
    lines=[x for x in result.stdout.splitlines()if x.startswith('NEXT110_RECOVERY_APP_READ=')];assert len(lines)==1
    observed.append(json.loads(lines[0].split('=',1)[1]));after=facts();candidate.same_facts(before[0],after[0]);assert before[1]==after[1]
   check('normal recovery-forward normal image app reads all retain canonical book70 through genuine synthetic session and tenant scope',len(observed)==3 and [x['profile']for x in observed]==['normal','recovery','normal']and all(x['book_minor']==70_000_000 and x['status']==200 for x in observed))
   check('all canonical legacy and component source/claim/journal facts unchanged across both profile transitions',facts()[1]==before[1])
   with setup.admin()as c:check('full76 readiness and zero leaked connections remain after three application requests',readiness.ready(c)and c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
   build=json.loads(Path('/qa108/profiles/BUILD-PROOF.json').read_text())
   print('NEXT110_RECOVERY_APP_RESULT='+json.dumps(dict(status='VERIFIED_IMAGE_EXTRACTED_APP_READ_TRANSITIONS_NOT_TLS_OR_BOOT',checks=checks,observed=observed,build=build,host_clock_changed=False,beta_changed=False,full_ci=False,limits=['Actual images compiled; application code executes in same pinned Python inside PG fixture','DB connector uses reviewed local-peer fixture seam; no production TLS/RustHTTP/container-user startup proof','Not database rollback, worker startup or complete multi-module Reports oracle']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_RECOVERY_APP_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1900],passed=checks)),flush=True);raise

def extract_profiles(target,run_id,attempt):
 import hashlib
 images={k:os.environ['RECOVERY_'+k.upper()+'_IMAGE']for k in('normal','recovery')}
 proof=dict(images={},scope='ACTUAL_IMAGE_CODE_AND_COMPILED_ASSETS_NOT_CONTAINER_BOOT')
 built=json.loads(Path(os.environ['RECOVERY_BUILD_PROOF']).read_text());assert built['normal_source_sha']==os.environ['CANDIDATE_SHA']and built['same_compiler_inputs_except_three_reviewed_overlay_files']
 proof['compiler_build']=built
 with tempfile.TemporaryDirectory(prefix='recovery76-image-code-')as tmp:
  root=Path(tmp)
  for key,image in images.items():
   assert image=='lajur-recovery76-'+key+':'+run_id+'-'+attempt
   container='lajur-recovery76-extract-'+key+'-'+run_id+'-'+attempt
   try:
    run(['docker','create','--name',container,'--label','lajur.qa.run='+run_id,'--network','none',image])
    destination=root/key;destination.mkdir()
    run(['docker','cp',container+':/app/.',str(destination)])
    info=json.loads(run(['docker','inspect',container]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
    assert info['Image']==built['images'][key]['image_id']
    proof['images'][key]=dict(image_id=info['Image'],binary_sha256=hashlib.sha256((destination/'bin/lajur-api').read_bytes()).hexdigest(),asset_manifest_sha256=hashlib.sha256((destination/'frontend/dist/.vite/manifest.json').read_bytes()).hexdigest())
   finally:
    found=subprocess.run(['docker','inspect',container],capture_output=True,text=True)
    if found.returncode==0:
     assert json.loads(found.stdout)[0]['Config']['Labels']['lajur.qa.run']==run_id;run(['docker','rm','-v',container])
  app_hash=lambda folder:{x.relative_to(folder).as_posix():hashlib.sha256(x.read_bytes()).hexdigest()for x in folder.rglob('*')if x.is_file()}
  assert app_hash(root/'normal/app')==app_hash(root/'recovery/app'),'Recovery must not replace Python metadata/read/worker code'
  proof['identical_runtime_app_files']=len(app_hash(root/'normal/app'))
  run(['docker','exec',target,'mkdir','-p','/qa108/profiles'])
  for key in images:run(['docker','cp',str(root/key),target+':/qa108/profiles/'+key])
  manifest=root/'BUILD-PROOF.json';manifest.write_text(json.dumps(proof));run(['docker','cp',str(manifest),target+':/qa108/profiles/BUILD-PROOF.json'])
 print('OWNED_RECOVERY_IMAGE_EXTRACT_CONTAINERS_AND_TEMP_REMOVED',flush=True)

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT110_RECOVERY_APP_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')=='refs/heads/diag/recovery110-native'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
 assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']=='refs/heads/diag/recovery110-native'
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-recovery-app110-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+run_id,'--network','none','--cpus','.5','--memory','500000000',
   '-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer',
   '--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770'])
  started=True
  for _ in range(100):
   r=subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True)
   if r.returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0]
  assert info['Config']['Labels']['lajur.qa.run']==run_id and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']
  assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in ['rebuild','backend','docs']:run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  extract_profiles(name,run_id,attempt)
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+run_id,
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_recovery_app110.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_RECOVERY_APP_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_RECOVERY_APP110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-recovery-app110-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_RECOVERY_APP110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
