"""Only NEW CIP/settlement/reversal/race cases, in the same owned fixture.
Nine prior financial checks are evidence-reused; no second seed/DB/owner.
"""
import json,os,sys,tempfile,hashlib,subprocess,time,re
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def extra_case(ctx):
 from psycopg.types.json import Jsonb
 import psycopg
 import native_startup75 as setup
 read,write,purchase,check,deny,ledger,connect=(ctx[n]for n in ['read','write','purchase','check','deny','ledger','connect'])
 company,actor,role,today=(ctx[n]for n in ['company','actor','role','today']);stage='parent prerequisite';ids={}
 def money(doc,action,data,source=None):
  event,key=uuid4(),uuid4();fp=read(role,"SELECT encode(sha256(convert_to(lajur.pratinjau_keuangan_pembelian65(%s,%s,%s,%s,%s)::text,'UTF8')),'hex')",(doc,event,action,Jsonb(data),source))[0]
  args=(doc,event,key,action,Jsonb(data),source,fp);write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',args);return event,args
 def control():
  with setup.admin()as c:return c.execute("SELECT coalesce(sum(b.debit-b.kredit)FILTER(WHERE b.akun='1500'),0),coalesce(sum(b.debit-b.kredit)FILTER(WHERE b.akun='1510'),0),coalesce(sum(b.kredit-b.debit)FILTER(WHERE b.akun='2100'),0),coalesce(sum(b.debit-b.kredit)FILTER(WHERE b.akun='1420'),0),coalesce(sum(b.debit-b.kredit),0)FROM lajur.baris_jurnal b WHERE b.perusahaan_id=%s",(company,)).fetchone()
 try:
  # Official writer prerequisites only; do not reassert prior nine case results.
  parent_source=purchase(60000000)
  with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,parent_source['doc'],parent_source['unit'])).fetchone()
  r=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,r[0],uuid4(),Jsonb(dict(nomor=r[1],nama=r[2],kategori=r[3],catatan=r[4],mode='tanpa'))))
  rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,rev,uuid4(),Jsonb(dict(tanggal=str(today)))))
  d,key=uuid4(),uuid4();write(role,'INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,%s,%s)RETURNING id',(d,company,actor,'Synthetic opening funding',Jsonb([dict(akun='1110',debit=100000000,kredit=0),dict(akun='3100',debit=0,kredit=100000000)])));write(role,'SELECT lajur.posting_draf(%s,1,%s,%s)',(d,today,key))
  cash_before=read(role,"SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal WHERE akun='1110'")[0]
  def advance(doc):return money(doc,'dp',dict(tanggal=str(today),jumlah='2000000',akun_dp='1420',akun_kas='1110',bukti='DP uji '+str(doc)))[0]
  stage='two-unit CIP invoice and DP allocation'
  cip=purchase(10000000,parent,kind='reklas_dari_pengerjaan',ready=False,units=2,doc_kind='pesanan',before_recognition=advance,book_day=today-timedelta(days=1))
  money(cip['doc'],'alokasi',dict(tanggal=str(today),jumlah='2000000',dp_sumber=str(cip['before_recognition']),bukti='Alokasi DP uji'))
  money(cip['doc'],'bayar',dict(tanggal=str(today),jumlah='3000000',akun_kas='1110',bukti='Pelunasan sebagian uji'))
  check('one100 CIP invoice with two source units reuses DP20 and payment30: AP50, DP0, cash down50 exactly once',control()==(60000000,10000000,65000000,0,0)and read(role,"SELECT coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal WHERE akun='1110'")[0]==cash_before-5000000)
  with setup.admin()as c:allocations=c.execute('SELECT id,jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)ORDER BY baris_penerimaan',(company,cip['doc'])).fetchall()
  assert len(allocations)==2
  def book():return read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]
  def payload(journal,amount):return dict(versi=str(book()['version']),jenis='renovasi',efektif=str(today),alasan='Pengerjaan sintetis siap',referensi='Sumber '+str(journal),komponen='',sumber=str(journal)+':1',jumlah=f'{amount//100}.{amount%100:02d}',umur='',residu='',mulai='')
  def preview(data):return read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
  pending=payload(allocations[0][1],5000000);before=ledger()
  try:preview(pending)
  except psycopg.Error as e:assert e.sqlstate=='P0003'
  else:raise AssertionError('Unready WIP was accepted')
  check('unready CIP cannot be adopted and remains separate from register book value',ledger()==before and book()['cost']==60000000)
  stage='manual source readiness without financial journal'
  for allocation,journal in allocations:
   data=dict(allocation_id=str(allocation),ready_on=str(today),reference='Kesiapan uji '+str(allocation));key=uuid4();args=(parent,key,Jsonb(data));before=ledger()
   ack=write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'siap_perbaikan',%s)",args)
   again=write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'siap_perbaikan',%s)",args)
   check('ready fact '+str(allocation)+' is idempotent and creates no financial journal',ack==again and ledger()==before)
  deny('other company cannot mark this source ready','lajur_pilot_b',"SELECT lajur.simpan_aset_register62(%s,0,%s,'siap_perbaikan',%s)",(parent,uuid4(),Jsonb(dict(allocation_id=str(allocations[0][0]),ready_on=str(today),reference='Wrong company'))))
  flags=book();check('ready sources are visible as incomplete until adoption, not a verified full book',flags['pending_source_count']==2 and flags['pending_source_minor']=='10000000'and flags['book_verified']is False)
  data=payload(allocations[0][1],5000000);p=preview(data);write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=p['fingerprint']))))
  stage='concurrent adoption on remaining50'
  data=payload(allocations[1][1],5000000);p=preview(data);value=Jsonb(dict(input=data,fingerprint=p['fingerprint']));a,b=connect(role),connect(role)
  try:
   a.execute('BEGIN ISOLATION LEVEL READ COMMITTED');b.execute('BEGIN ISOLATION LEVEL READ COMMITTED')
   first=a.execute("SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),value)).fetchone()[0]
   def second():
    try:r=b.execute("SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),value)).fetchone();b.execute('COMMIT');return 'COMMITTED',r
    except psycopg.Error as e:b.execute('ROLLBACK');return e.sqlstate,e.diag.message_primary
   with ThreadPoolExecutor(max_workers=1)as pool:
    waiting=pool.submit(second);deadline=time.monotonic()+8
    while time.monotonic()<deadline:
     with setup.admin()as probe:state=probe.execute('SELECT wait_event_type,wait_event FROM pg_stat_activity WHERE pid=%s',(b.info.backend_pid,)).fetchone()
     if state==('Lock','advisory'):break
     time.sleep(.03)
    else:raise AssertionError('Second adoption did not wait on canonical advisory lock')
    a.execute('COMMIT');result=waiting.result(timeout=20)
   check('two transactions cannot both adopt the same remaining50 with stale preview',result[0]=='P0003'and book()['cost']==70000000 and control()==(70000000,0,65000000,0,0))
  finally:
   for c in(a,b):
    try:c.execute('ROLLBACK')
    finally:c.close()
  historical=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'kesiapan_sumber_perbaikan',%s,NULL)",(acquisition,Jsonb(dict(cutoff=str(today-timedelta(days=1)),per_page='20'))))[0]
  current=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'kesiapan_sumber_perbaikan','{}',NULL)",(acquisition,))[0]
  check('later readiness/claims are not imported into the earlier cutoff',historical['total']==2 and all(x['ready_at_cutoff']is False and x['used_at_cutoff_minor']=='0'and x['pending_minor']=='5000000'and x['requires_review']is False for x in historical['sources'])and current['total']==0 and book()['book_verified']is True)
  try:read('lajur_pilot_b',"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'kesiapan_sumber_perbaikan','{}',NULL)",(acquisition,))
  except psycopg.Error as e:assert e.sqlstate in('42501','P0002','P0003')
  else:raise AssertionError('Other tenant read these source statuses')
  check('source-status reader also enforces the current company',True)
  stage='unused capitalization source reversal'
  unused=purchase(10000000,parent)
  reverse,args=money(unused['doc'],'balik',dict(bukti='Pembalik sumber tidak terpakai'),unused['event'])
  before=ledger();write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',args)
  check('unused source reversal retains both original/reverse and replay does not double AP or capital',control()==(70000000,0,65000000,0,0)and ledger()==before and book()['cost']==70000000)
  stage='adopted original recognition correction fence'
  event,key=uuid4(),uuid4();data=dict(bukti='Uji koreksi asal setelah adopsi')
  # Empty preview hash is an existing supported RPC variant; server still
  # computes/validates the entire snapshot. Exercise the WRITE guard directly.
  fp=''
  deny('legacy recognition reversal cannot bypass the same-parent adjustment dependency',role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',(parent_source['doc'],event,key,'balik',Jsonb(data),parent_source['event'],fp))
  stage='legacy active-plan continuity before its future due date'
  active_source=purchase(60000000)
  with setup.admin()as c:
   active_parent,active_acq,recognition=c.execute('SELECT i.aset_id,i.perolehan_id,x.pengakuan_anak FROM lajur.identitas_unit_pembelian65 i JOIN lajur.pengakuan_unit_pembelian65 x ON(x.perusahaan_id,x.dokumen_id,x.unit_id)=(i.perusahaan_id,i.dokumen_id,i.unit_id)WHERE(i.perusahaan_id,i.dokumen_id,i.unit_id)=(%s,%s,%s)',(company,active_source['doc'],active_source['unit'])).fetchone()
  write(role,"SELECT lajur.simpan_profil_akun_aset62(%s,%s,1,%s)",(active_parent,uuid4(),Jsonb(dict(akun_aset='1500',akun_dp='1420',akun_utang='2100',akun_beban='5600',akun_akumulasi='1590',referensi='Profil penyusutan uji'))))
  r=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(active_parent,))
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(active_parent,r[0],uuid4(),Jsonb(dict(nomor=r[1],nama=r[2],kategori=r[3],catatan=r[4],mode='dengan'))))
  rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(active_parent,))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(active_parent,rev,uuid4(),Jsonb(dict(tanggal=str(today)))))
  write(role,"SELECT lajur.simpan_rencana_susut62(%s,%s,%s,'mulai',%s)",(active_parent,uuid4(),uuid4(),Jsonb(dict(pengakuan_id=str(recognition),mulai=str(today),metode='garis_lurus',umur_bulan='120',residu='0',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Aktivasi uji sebelum jatuh tempo'))))
  added=purchase(5000000,active_parent)
  with setup.admin()as c:
   added_journal=c.execute('SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,added['doc'])).fetchone()[0]
   first_due=c.execute('SELECT lajur.tanggal_susut63(%s::date,1)',(today,)).fetchone()[0]
  value=dict(versi='0',jenis='renovasi',efektif=str(today),alasan='Penerus rencana aktif',referensi='Sumber '+str(added_journal),komponen='',sumber=str(added_journal)+':1',jumlah='50000.00',umur='120',residu='0',mulai=str(first_due+timedelta(days=1)))
  try:read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(active_acq,Jsonb(value)))
  except psycopg.Error as e:assert e.sqlstate=='P0003'and'melewati periode'in str(e)
  else:raise AssertionError('Replacement skipped the next existing due date')
  value['mulai']=str(today)
  proposed=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(active_acq,Jsonb(value)))[0]
  before=ledger();write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(active_parent,uuid4(),Jsonb(dict(input=value,fingerprint=proposed['fingerprint']))))
  check('existing active depreciation continues at the same next twentieth; no pause, future posting or duplicate capital GL',ledger()==before)
  stage='company System after human creator deactivated'
  with setup.admin()as c:
   system_role=c.execute('SELECT role_name::text FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=%s',(company,)).fetchone()[0]
   root,version=c.execute('SELECT component.akar,revision.versi FROM lajur.komponen_penyesuaian_aset_kandidat component JOIN lajur.revisi_penyesuaian_aset_kandidat revision ON(revision.perusahaan_id,revision.aset_id)=(component.perusahaan_id,component.aset_id)WHERE(component.perusahaan_id,component.aset_id,component.id)=(%s,%s,%s)ORDER BY revision.versi DESC LIMIT 1',(company,parent,parent)).fetchone()
   active_root,active_version=c.execute('SELECT component.akar,revision.versi FROM lajur.komponen_penyesuaian_aset_kandidat component JOIN lajur.revisi_penyesuaian_aset_kandidat revision ON(revision.perusahaan_id,revision.aset_id)=(component.perusahaan_id,component.aset_id)WHERE(component.perusahaan_id,component.aset_id,component.id)=(%s,%s,%s)ORDER BY revision.versi DESC LIMIT 1',(company,active_parent,active_parent)).fetchone()
   c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(actor,))
  before=ledger();out=write(system_role,'SELECT lajur.jalankan_susut_aset62(%s,%s,1,%s)',(root,version,uuid4()))[0]
  check('company System remains authorized after creator revocation and never depreciates a without-depreciation plan',out['jenis']=='belum_dimulai'and out.get('jurnal')is None and ledger()==before)
  before=ledger();future=write(system_role,'SELECT lajur.jalankan_susut_aset62(%s,%s,1,%s)',(active_root,active_version,uuid4()))[0]
  check('real active company plan remains authorized after creator revocation and waits for its true due date',future['jenis']=='belum_jatuh_tempo'and future.get('jurnal')is None and ledger()==before)
  ids=dict(company=str(company),parent=str(parent),source_document=str(cip['doc']),source_event=str(cip['event']),allocations=[str(x[0])for x in allocations],reversed_source_document=str(unused['doc']),reversal=str(reverse),server_day=str(today))
  print('NEXT108_ASSET_SETTLEMENT_RESULT='+json.dumps(dict(status='VERIFIED_CIP_SETTLEMENT_READINESS_RACE_REVERSAL_DELTA_NOT_FULL_RELEASE',checks=ctx['checks'],ids=ids,reference=ctx['reference'],reference_catalogue_sha256=ctx['catalogue_sha256'],guard_sql=ctx['guard_sql'],reused_unchanged_financial_writer_evidence=True,reused_native6=True,reused_ports13=True,reused_reports15=True,full_ci=False,beta_changed=False,limits=['No historical December40 or complete shared multi-module oracle','Positive due component worker/cooldown, return UI/planner and final compatible successor gates remain','System without-depreciation result is NOT evidence of positive depreciation posting']),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print('NEXT108_ASSET_SETTLEMENT_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),stage=stage,message=str(e)[:1100],passed=ctx['checks'])),flush=True);raise

def inside():
 from native_asset_financial import inside as shared
 shared(extra_case=extra_case)

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT108_ASSET_SETTLEMENT_FAILURE=')),None)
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
 name='lajur-asset-settlement-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_asset_settlement.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_ASSET_SETTLEMENT_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_ASSET_SETTLEMENT_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-settlement-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_ASSET_SETTLEMENT_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
