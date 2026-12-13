"""One new official-PG fixture for real Purchasing -> same-parent adoption.
No old13/15/6 test rerun, private EXECUTE grant, clock change or Beta access.
"""
import json,os,sys,tempfile,hashlib,subprocess,time,re
from pathlib import Path
from uuid import uuid4
from datetime import date
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'

def inside(extra_case=None):
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()
 assert os.geteuid()!=0 and not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108']
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 from app import startup75 as driver,migration_ownership_core as core
 import native_startup75 as setup
 import next108_asset_catalogue as cat,period_control_source
 checks=[];stage='seed';ids={};reference=None;guard_sql=None
 def check(name,value):
  assert value,name;checks.append(dict(name=name,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 def read(role,q,args=()):
  with connect(role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');r=c.execute(q,args).fetchone();c.execute('ROLLBACK');return r
 def write(role,q,args=()):
  with connect(role)as c:
   c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');r=c.execute(q,args).fetchone();c.execute('COMMIT');return r
 def meta(c):return c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0]
 def apply(c):
  pin=json.loads(Path('/qa108/src/rebuild/qa/next108/ASSET-SOURCE-PIN.json').read_text())
  c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
  for n,h in sorted(pin['pins'].items()):
   data=Path('/qa108/src',n).read_bytes();assert hashlib.sha256(data).hexdigest()==h;c.execute(data.decode())
  c.execute(period_control_source.assembled())
  for name in cat.FRAGMENTS:
   nonlocal stage
   stage='install:'+name;c.execute(Path('/qa108/src/backend/migrations',name).read_text())
 def ledger():
  with setup.admin()as c:return c.execute('SELECT count(*),(SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal)FROM lajur.jurnal').fetchone()
 def deny(name,role,q,args):
  before=ledger()
  try:write(role,q,args)
  except psycopg.Error as e:
   if e.sqlstate not in('22023','P0002','P0003','42501'):raise
   check(name,before==ledger());return
  raise AssertionError(name+': request unexpectedly accepted')
 tmp=tempfile.TemporaryDirectory(prefix='asset-financial-native-');private=Path(tmp.name);private.chmod(0o700);core.GLOBAL_OWNER=private/'owner.json'
 try:
  setup.seed();driver.execute75(core,Path('/app/approved75'),private/'receipt',str(uuid4()),os.environ['CANDIDATE_SHA'])
  # Reference is compiled from closed source in this isolated factory BEFORE
  # business state. Roll it back, reapply exact source, compare full normalized
  # metadata independently, then install the real checking guard (never a stub).
  metadata_sql=Path('/qa108/src/backend/migrations/pending_asset_catalogue_reader.sql').read_text().split('AS $$',1)[1].split('$$;',1)[0].replace('p_objects','NULL::text[]')
  with setup.admin()as c:
   before=c.execute(metadata_sql).fetchone()[0]
   c.execute('BEGIN');apply(c);after=meta(c);c.execute('ROLLBACK')
   reference=cat.reference(before,after,environment='OWNED_ACTIONS_SOCKET_ONLY_PG180007_REFERENCE_ROLLED_BACK',base_sha=BASE,source_sha256=cat.source_key())
   expected=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(reference['objects']),)).fetchone()[0]
   guard_sql=cat.guard(reference,catalogue_sha256=expected)
   c.execute('BEGIN');apply(c)
   actual=meta(c);same_reference={k:actual.get(k)for k in reference['objects']}==reference['objects'];assert same_reference
   if extra_case is None:check('controlled source reference equals actual independently reapplied code/schema/ACL, before business posting',same_reference)
   c.execute(guard_sql);guard_matches=c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==(cat.TOKEN,);assert guard_matches
   if extra_case is None:check('real source/schema/worker/period checking guard accepts this exact candidate',guard_matches)
   c.execute('COMMIT')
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
  if extra_case is not None:
   return extra_case(dict(connect=connect,read=read,write=write,deny=deny,ledger=ledger,check=check,checks=checks,company=company,actor=actor,other_company=other_company,other_actor=other_actor,role=role,today=today,supplier=supplier,purchase=purchase,reference=reference,guard_sql=guard_sql,catalogue_sha256=expected))
  stage='parent purchase recognition'
  parent_source=purchase(60000000)
  with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,parent_source['doc'],parent_source['unit'])).fetchone()
  reg=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,reg[0],uuid4(),Jsonb(dict(nomor=reg[1],nama=reg[2],kategori=reg[3],catatan=reg[4],mode='tanpa'))))
  reg_rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,reg_rev,uuid4(),Jsonb(dict(tanggal=str(today)))))
  before_register=read(role,'SELECT count(*)FROM lajur.aset_register')[0]
  stage='improvement recognition'
  improvement=purchase(30000000,parent)
  check('improvement recognition uses one invoice/AP and does not create another asset register',read(role,'SELECT count(*)FROM lajur.aset_register')[0]==before_register)
  old=ledger();write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',improvement['call']);check('same recognition retry returns original event without another journal',old==ledger())
  with setup.admin()as c:
   allocation,journal=c.execute('SELECT id,jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,improvement['doc'])).fetchone()
  def book(r=role):return read(r,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]
  def adopt(amount):
   data=dict(versi=str(book()['version']),jenis='renovasi',efektif=str(today),alasan='Renovasi sintetis',referensi='Sumber asli '+str(journal),komponen='',sumber=str(journal)+':1',jumlah=f'{amount//100}.{amount%100:02d}',umur='',residu='',mulai='')
   preview=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
   key=uuid4();args=(parent,key,Jsonb(dict(input=data,fingerprint=preview['fingerprint'])))
   event=write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",args)[0]
   return args,event
  old=ledger();stage='same-parent partial adoption'
  args,event=adopt(10000000);after_first=book()
  args2,event2=adopt(15000000);args3,event3=adopt(5000000)
  state=book();check('100 +150 +50 share the same300 ceiling and add to the same600 parent with no duplicate capital GL',state['cost']==90000000 and old==ledger()and read(role,'SELECT count(*)FROM lajur.aset_register')[0]==before_register)
  old=ledger();write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",args3);check('adoption retry is idempotent and retains original receipt',old==ledger()and book()['cost']==90000000)
  deny('other company cannot preview or adopt this parent/source','lajur_pilot_b',"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),args3[2]))
  deny('recognized improvement receipt cannot be cancelled through old receipt route',role,"SELECT lajur.simpan_penerimaan_pembelian65(%s,%s,%s,1,1,'batal',%s)",(improvement['doc'],uuid4(),uuid4(),Jsonb(dict(alasan='Uji dependency'))))
  stage='canonical balances'
  with setup.admin()as c:
   control=c.execute("SELECT sum(b.debit-b.kredit)FILTER(WHERE b.akun='1500'),sum(b.kredit-b.debit)FILTER(WHERE b.akun='2100'),sum(b.debit-b.kredit)FROM lajur.baris_jurnal b WHERE b.perusahaan_id=%s",(company,)).fetchone()
   check('canonical asset/AP control balances are900 and all posted journals balance',control==(90000000,90000000,0))
  ids=dict(company=str(company),other_company=str(other_company),parent=str(parent),acquisition=str(acquisition),parent_document=str(parent_source['doc']),improvement_document=str(improvement['doc']),improvement_allocation=str(allocation),source_journal=str(journal),adoptions=[str(event),str(event2),str(event3)],server_day=str(today))
  print('NEXT108_ASSET_FINANCIAL_RESULT='+json.dumps(dict(status='VERIFIED_CURRENT_DAY_PURCHASING_ADOPTION_DELTA_NOT_FULL_RELEASE',checks=checks,ids=ids,reference=reference,reference_catalogue_sha256=expected,guard_sql=guard_sql,reused_native_source6=True,reused_ports13=True,reused_reports15=True,full_ci=False,beta_changed=False,limits=['Not historical December40 or complete shared910/1030/1080 oracle','CIP readiness/reversal/return, concurrency, cooldown/fences and successor rollout still need delta proof','No registry allocation, host Reports change or release-ready claim']),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print(('NEXT108_ASSET_FINANCIAL_FAILURE='if extra_case is None else'NEXT108_ASSET_SETTLEMENT_FAILURE=')+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),stage=stage,position=getattr(getattr(e,'diag',None),'statement_position',None),message=str(e)[:1100],passed=checks)),flush=True);raise
 finally:tmp.cleanup()

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT108_ASSET_FINANCIAL_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped shared fixture command failed: '+args[0])
 return r.stdout

def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert event['base']['sha']==BASE and event['head']['repo']['private']and event['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert event['head']['sha']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-financial-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+run_id,
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_asset_financial.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_ASSET_FINANCIAL_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_ASSET_FINANCIAL_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-financial-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_ASSET_FINANCIAL_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
