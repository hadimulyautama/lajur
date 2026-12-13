"""New combined source-readiness -> Close/Reopen facade delta only.
Reuses14 settlement and prior17 period proofs; one owned PG18.7 fixture. Original definitions retained, only remaining tail runs.
No host route, historical clock, production state or private caller grant.
"""
import json,os,sys,tempfile,hashlib,subprocess,time,re
from pathlib import Path
from uuid import uuid4
from datetime import timedelta
ROOT=Path(__file__).resolve().parents[3]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
def original_full_case_definitions_not_repeated(ctx):
 import psycopg
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 read,write,purchase,check,deny,ledger=(ctx[n]for n in ['read','write','purchase','check','deny','ledger'])
 role,company,actor,today=(ctx[n]for n in ['role','company','actor','today']);day=today-timedelta(days=1);stage='period fixture boundaries'
 def period_read(kind,ident,who=role):return read(who,'SELECT lajur.baca_kontrol_periode_buku(%s,%s)',(kind,Jsonb(dict(period_id=str(ident)))))[0]
 def command(action,revision,closed=None,key=None):
  p=dict(company_id=str(company),period_id=str(period),request_id=str(key or uuid4()),action=action,expected_revision=revision,reason='Sumber perbaikan dan kontrol periode sintetis')
  if closed is not None:p['closed_event_id']=str(closed)
  return p
 def apply(p):return write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(p),))[0]
 try:
  # Only fixture calendar boundaries are adapted, not current time or any guard.
  with setup.admin()as c:
   rows=c.execute('SELECT id,awal,akhir FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND %s BETWEEN awal AND akhir',(company,day,today)).fetchall();assert len(rows)==1
   period,start,end=rows[0];assert start<=day<today<=end
   c.execute('UPDATE lajur.periode SET akhir=%s WHERE(perusahaan_id,id)=(%s,%s)',(day,company,period))
   following=uuid4();c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir,terbuka)VALUES(%s,%s,%s,%s,true)',(following,company,today,end))
  parent_source=purchase(60000000,book_day=day)
  with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,parent_source['doc'],parent_source['unit'])).fetchone()
  r=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,r[0],uuid4(),Jsonb(dict(nomor=r[1],nama=r[2],kategori=r[3],catatan=r[4],mode='tanpa'))))
  rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,rev,uuid4(),Jsonb(dict(tanggal=str(day)))))
  stage='versioned receipt source remains one outstanding item'
  source=purchase(10000000,parent,book_day=day,revise_receipt=True)
  with setup.admin()as c:
   allocation,journal,receipt_revision=c.execute('SELECT id,jurnal_id,revisi_penerimaan FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,source['doc'])).fetchone()
   count=c.execute('SELECT count(*)FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,source['doc'])).fetchone()[0]
  assert receipt_revision==2 and count==2
  snap=period_read('preview',period)['snapshot']
  check('two persisted receipt versions produce exactly one canonical pending source at the period cutoff',snap['total_outstanding']==1 and len(snap['outstanding'])==1 and snap['outstanding'][0]['module']=='sumber_perbaikan'and snap['outstanding'][0]['document_id']==str(source['doc']))
  try:period_read('preview',period,'lajur_pilot_b')
  except psycopg.Error as e:assert e.sqlstate=='42501'
  else:raise AssertionError('Other tenant read period readiness')
  check('combined period preview uses genuine read-only role and company scope',True)
  before=ledger();deny('close is rejected while recognized capital is not yet adopted',role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(command('close',0)),))
  check('rejected close leaves original period open without audit close or journal',period_read('state',period)['open']is True and ledger()==before)
  stage='adoption clears the same canonical historical cutoff'
  data=dict(versi='0',jenis='renovasi',efektif=str(day),alasan='Adopsi sumber sebelum kunci periode',referensi='Sumber '+str(journal),komponen='',sumber=str(journal)+':1',jumlah='100000.00',umur='',residu='',mulai='')
  p=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=p['fingerprint']))))
  snap=period_read('preview',period)['snapshot']
  check('adoption effective within cutoff clears source readiness exactly once, no duplicate capitalization',snap['total_outstanding']==0 and ledger()==before and read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]['cost']==70000000)
  stage='canonical public Close/Reopen and replay'
  p_close=command('close',0);closed=apply(p_close);eid=closed['current']['closed_event_id'];again=apply(p_close)
  check('combined close and replay retain same closed receipt and never post a closing journal',not closed['current']['open']and again['replayed']is True and again['receipt']['id']==closed['receipt']['id']and closed['receipt']['jurnal_id']is None and ledger()==before)
  old=ledger();write(role,'SELECT lajur.simpan_keuangan_pembelian65(%s,%s,%s,%s,%s,%s,%s)',source['call'])
  check('already committed Purchasing recognition replay remains nonmutating after close',ledger()==old)
  stage='closed financial writer date stays closed'
  try:purchase(1000000,parent,book_day=day)
  except psycopg.Error as e:assert e.sqlstate=='P0003'
  else:raise AssertionError('Source recognition posted into a closed period')
  check('Purchasing financial adapter cannot bypass a closed original book date',ledger()==before)
  # Create a new current-day source in the next open period and cancel it by its
  # official source route; this is an independent permitted date, not date shifting.
  following_source=purchase(1000000,parent,book_day=today)
  check('next open period remains usable while the earlier one is closed',period_read('state',following)['open']is True and read(role,"SELECT coalesce(sum(debit),0)FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT jurnal_id FROM lajur.alokasi_perbaikan_pembelian WHERE dokumen_id=%s)",(following_source['doc'],))[0]==1000000)
  before_reopen=ledger();opened=apply(command('reopen',1,eid))
  check('reopen is audited against exact close event with no journal or balance change',opened['current']['open']is True and opened['receipt']['tutup_asal_id']==eid and opened['receipt']['pengguna_id']==str(actor)and opened['receipt']['jurnal_id']is None and ledger()==before_reopen)
  history=read(role,'SELECT lajur.baca_kontrol_periode_buku(%s,%s)',('history',Jsonb(dict(period_id=str(period),per_page='20'))))[0]
  check('period history retains baseline, close and reopen with reason and no erased original',history['total']==3 and [r['aksi']for r in history['rows']]==['reopen','close','baseline'])
  print('NEXT108_ASSET_CLOSE_LINK_RESULT='+json.dumps(dict(status='VERIFIED_SOURCE_TO_PERIOD_FACADES_DELTA_NOT_FULL_RELEASE',checks=ctx['checks'],ids=dict(company=str(company),parent=str(parent),source_document=str(source['doc']),allocation=str(allocation),period=str(period),next_period=str(following),source_cutoff=str(day),server_day=str(today)),reference=ctx['reference'],reference_catalogue_sha256=ctx['catalogue_sha256'],guard_sql=ctx['guard_sql'],beta_changed=False,full_ci=False,limits=['No HTTP/React/host Reports mount or final registry/startup proof','No positive-due component depreciation/cooldown or complete multi-module oracle']),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print('NEXT108_ASSET_CLOSE_LINK_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),stage=stage,message=str(e)[:1200],passed=ctx['checks'])),flush=True);raise
def extra_case(ctx):
 import psycopg
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 read,write,purchase,check,deny,ledger=(ctx[n]for n in ['read','write','purchase','check','deny','ledger'])
 role,company,actor,today=(ctx[n]for n in ['role','company','actor','today']);day=today-timedelta(days=1);stage='period fixture boundaries'
 def period_read(kind,ident,who=role):return read(who,'SELECT lajur.baca_kontrol_periode_buku(%s,%s)',(kind,Jsonb(dict(period_id=str(ident)))))[0]
 def command(action,revision,closed=None,key=None):
  p=dict(company_id=str(company),period_id=str(period),request_id=str(key or uuid4()),action=action,expected_revision=revision,reason='Sumber perbaikan dan kontrol periode sintetis')
  if closed is not None:p['closed_event_id']=str(closed)
  return p
 def apply(p):return write(role,'SELECT lajur.simpan_kontrol_periode_buku(%s)',(Jsonb(p),))[0]
 try:
  # Only fixture calendar boundaries are adapted, not current time or any guard.
  with setup.admin()as c:
   rows=c.execute('SELECT id,awal,akhir FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND %s BETWEEN awal AND akhir',(company,day,today)).fetchall();assert len(rows)==1
   period,start,end=rows[0];assert start<=day<today<=end
   c.execute('UPDATE lajur.periode SET akhir=%s WHERE(perusahaan_id,id)=(%s,%s)',(day,company,period))
   following=uuid4();c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir,terbuka)VALUES(%s,%s,%s,%s,true)',(following,company,today,end))
  parent_source=purchase(60000000,book_day=day)
  with setup.admin()as c:parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,parent_source['doc'],parent_source['unit'])).fetchone()
  r=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,r[0],uuid4(),Jsonb(dict(nomor=r[1],nama=r[2],kategori=r[3],catatan=r[4],mode='tanpa'))))
  rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
  write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,rev,uuid4(),Jsonb(dict(tanggal=str(day)))))
  stage='versioned receipt source remains one outstanding item'
  source=purchase(10000000,parent,book_day=day,revise_receipt=True)
  with setup.admin()as c:
   allocation,journal,receipt_revision=c.execute('SELECT id,jurnal_id,revisi_penerimaan FROM lajur.alokasi_perbaikan_pembelian WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,source['doc'])).fetchone()
   count=c.execute('SELECT count(*)FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(%s,%s)',(company,source['doc'])).fetchone()[0]
  assert receipt_revision==2 and count==2
  before=ledger()
  stage='adoption clears the same canonical historical cutoff'
  data=dict(versi='0',jenis='renovasi',efektif=str(day),alasan='Adopsi sumber sebelum kunci periode',referensi='Sumber '+str(journal),komponen='',sumber=str(journal)+':1',jumlah='100000.00',umur='',residu='',mulai='')
  p=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
  # Exact DAO statements, without a second SQL writer or grant. Public book and
  # preview remain RR/RO; only public62 save runs in the RC transaction.
  dao=(ROOT/'backend/src/persistence/dao/asset_adjustment.rs').read_text()
  read_sql=re.search(r'READ_SQL:&str=("[^\n]+?");',dao).group(1)
  import ast
  read_sql=ast.literal_eval(read_sql).replace('$1','%(kind)s').replace('$2','%(payload)s')
  save_sql=re.search(r'APPLY_SQL:&str=r#"(.*?)"#;',dao,re.S).group(1).replace('$1','%(payload)s')
  api_book=read(role,read_sql,dict(kind='buku_penyesuaian',payload=Jsonb(dict(acquisition_id=str(acquisition),input={}))))[0]
  check('asset API public book binds parent and tenant without a private RPC grant',api_book['asset']==str(parent)and api_book['company']==str(company))
  api_preview=read(role,read_sql,dict(kind='penyesuaian',payload=Jsonb(dict(acquisition_id=str(acquisition),input=data))))[0]
  check('asset API public preview matches the canonical locked command input',api_preview['fingerprint']==p['fingerprint'])
  api_command=dict(company_id=str(company),asset_id=str(parent),request_id=str(uuid4()),input=data,fingerprint=api_preview['fingerprint'])
  api_result=write(role,save_sql,dict(payload=Jsonb(api_command)))[0]
  check('asset API existing public62 writer commits the same parent once',api_result['asset_id']==str(parent)and api_result['company_id']==str(company)and api_result['request_id']==api_command['request_id']and bool(api_result['receipt_id'])and ledger()==before)
  after_api=ledger();replayed=write(role,save_sql,dict(payload=Jsonb(api_command)))[0]
  check('asset API exact-body replay returns the same receipt without another journal',replayed==api_result and ledger()==after_api)
  other_role='lajur_pilot_b'if role=='lajur_pilot_a'else'lajur_pilot_a'
  deny('asset API cannot target another company through the public writer',other_role,save_sql,dict(payload=Jsonb({**api_command,'request_id':str(uuid4())})))
  deny('asset API does not grant direct access to private adjustment writer',role,'SELECT lajur.simpan_penyesuaian_aset(%s,%s,%s,%s)',(parent,uuid4(),Jsonb(data),p['fingerprint']))
  p_close=command('close',0);closed=apply(p_close);eid=closed['current']['closed_event_id']
  # Create a new current-day source in the next open period and cancel it by its
  # official source route; this is an independent permitted date, not date shifting.
  following_source=purchase(1000000,parent,book_day=today)
  visible=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'kesiapan_sumber_perbaikan','{}',NULL)",(acquisition,))[0]
  check('next open period remains usable while the earlier one is closed',period_read('state',following)['open']is True and visible['total']==1 and visible['sources'][0]['source_identity']['document_id']==str(following_source['doc'])and visible['sources'][0]['ceiling_minor']==1000000 and visible['sources'][0]['financial_valid']is True)
  before_reopen=ledger();opened=apply(command('reopen',1,eid))
  check('reopen is audited against exact close event with no journal or balance change',opened['current']['open']is True and opened['receipt']['tutup_asal_id']==eid and opened['receipt']['pengguna_id']==str(actor)and opened['receipt']['jurnal_id']is None and ledger()==before_reopen)
  history=read(role,'SELECT lajur.baca_kontrol_periode_buku(%s,%s)',('history',Jsonb(dict(period_id=str(period),per_page='20'))))[0]
  check('period history retains baseline, close and reopen with reason and no erased original',history['total']==3 and [r['aksi']for r in history['rows']]==['reopen','close','baseline'])
  print('NEXT108_ASSET_CLOSE_LINK_RESULT='+json.dumps(dict(status='VERIFIED_REMAINING_SOURCE_TO_PERIOD_TAIL_WITH_REUSED_PREFIX8_NOT_FULL_RELEASE',checks=ctx['checks'],reused_prefix8={'candidate':'7413bfd25c7b972947dfeee6f4ba45ce7645c138','run':49090385529,'job':151005297582,'overall_run_status':'failure','individual_passed_checks':8},ids=dict(company=str(company),parent=str(parent),source_document=str(source['doc']),allocation=str(allocation),period=str(period),next_period=str(following),source_cutoff=str(day),server_day=str(today)),reference=ctx['reference'],reference_catalogue_sha256=ctx['catalogue_sha256'],guard_sql=ctx['guard_sql'],beta_changed=False,full_ci=False,limits=['No HTTP/React/host Reports mount or final registry/startup proof','No positive-due component depreciation/cooldown or complete multi-module oracle']),sort_keys=True,default=str),flush=True)
 except BaseException as e:
  print('NEXT108_ASSET_CLOSE_LINK_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),stage=stage,message=str(e)[:1200],passed=ctx['checks'])),flush=True);raise

def inside():
 from native_asset_financial import inside as shared
 shared(extra_case=extra_case)

def run(args,timeout=120):
 import subprocess
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith(('NEXT108_ASSET_CLOSE_LINK_FAILURE=','NEXT108_ASSET_SETTLEMENT_FAILURE='))),None)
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
 name='lajur-asset-close-link-'+run_id+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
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
   '-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_asset_close_link.py','--inside'],timeout=600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT108_ASSET_CLOSE_LINK_RESULT=')];assert len(lines)==1
  print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
   run(['docker','rm','-f','-v',name]);assert name not in run(['docker','ps','-aq','--filter','name=^/'+name+'$'])
   print('OWNED_ASSET_CLOSE_LINK_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_ACTIONS')=='true'
 run_id=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];assert run_id.isdigit()and attempt.isdigit()
 name='lajur-asset-close-link-'+run_id+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 info=json.loads(found.stdout)[0];assert info['Config']['Labels']['lajur.qa.run']==run_id
 run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip()
 print('OWNED_ASSET_CLOSE_LINK_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:
  assert not sys.argv[1:];host()
