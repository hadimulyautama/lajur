"""Scoped prototype/reference proof; no source76 reseal or app activation.

Compiles the new facade in an independently rolled-back reference, checks all
old controlled objects plus both private helpers, reapplies and compares. The
old complete source76 startup seal MUST reject this proposal. Never claim this
prototype guard is a replacement for final source/registry/native HTTP checks.
"""
import json,os,sys,time,subprocess,tempfile,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
def inside():
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
 assert not any(k.startswith('RAILWAY_')for k in os.environ)
 sys.path[:0]=['/app','/qa108/src/rebuild/tools','/qa108/src/rebuild','/qa108/src/rebuild/qa/startup108','/qa108/src/rebuild/qa/next108']
 from uuid import uuid4
 from calendar import monthrange
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup,month_preview_bridge110 as bridge
 from month_preview_fixture110 import purchase
 from app import startup75 as prior,startup76 as installed,migration_ownership_core as core,next110_startup as readiness
 checks=[]
 def check(name,value):assert value,name;checks.append(dict(name=name,status='PASS'))
 def connect(role):
  c=setup.admin();c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));return c
 def read(role,q,args=()):
  with connect(role)as c:c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');r=c.execute(q,args).fetchone();c.execute('ROLLBACK');return r
 def write(role,q,args=()):
  with connect(role)as c:c.execute('BEGIN ISOLATION LEVEL READ COMMITTED');r=c.execute(q,args).fetchone();c.execute('COMMIT');return r
 def metadata(c):return c.execute('SELECT lajur._metadata_penyesuaian108(NULL)').fetchone()[0]
 def owner(c):c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute('SELECT pg_advisory_xact_lock(714602983771::bigint)')
 def deny(role,q,args,code,ro=True):
  try:
   if ro:read(role,q,args)
   else:write(role,q,args)
  except Exception as e:assert getattr(e,'sqlstate',None)==code,(code,getattr(e,'sqlstate',None));return
  raise AssertionError('Expected exact refusal '+code)
 with tempfile.TemporaryDirectory(prefix='month110-owned-')as temp:
  root=Path(temp);root.chmod(0o700);core.GLOBAL_OWNER=root/'owner.json'
  try:
   setup.seed();prior.execute75(core,Path('/app/approved75'),root/'old',str(uuid4()),os.environ['CANDIDATE_SHA']);installed.execute76(core,Path('/app/approved76'),root/'new',str(uuid4()),os.environ['CANDIDATE_SHA'])
   role='lajur_pilot_a';actor,company=read(role,'SELECT *FROM lajur.konteks()');_,other=read('lajur_pilot_b','SELECT *FROM lajur.konteks()')
   server,book_day=read(role,"SELECT CURRENT_DATE,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date");today=min(server,book_day)
   start=today.replace(day=1);end=today.replace(day=monthrange(today.year,today.month)[1])
   with setup.admin()as c:
    rows=c.execute('SELECT id,awal,akhir FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND %s BETWEEN awal AND akhir',(company,start,end)).fetchall();assert len(rows)==1
    period,old_start,old_end=rows[0];c.execute('UPDATE lajur.periode SET awal=%s,akhir=%s WHERE id=%s',(start,end,period))
    from datetime import timedelta
    if old_start<start:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,old_start,start-timedelta(days=1)))
    if old_end>end:c.execute('INSERT INTO lajur.periode VALUES(%s,%s,%s,%s,true)',(uuid4(),company,end+timedelta(days=1),old_end))
   supplier=uuid4();write(role,'SELECT lajur.simpan_kontak(%s,0,%s,%s,%s,%s,%s,%s,%s,%s,true)',(supplier,['pemasok'],'Pemasok Uji Bulanan','','','','',Jsonb({}),''))
   write(role,"SELECT lajur.buat_rekening('1420','Uang Muka Pemasok Uji','aset','debit','1000')")
   ctx=dict(read=read,write=write,role=role,today=today,supplier=supplier)
   first=purchase(ctx,60_000_000)
   with setup.admin()as c:parent=c.execute('SELECT aset_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,first['doc'],first['unit'])).fetchone()[0]
   r=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,));write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,r[0],uuid4(),Jsonb(dict(nomor=r[1],nama=r[2],kategori=r[3],catatan=r[4],mode='tanpa'))))
   revision=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0];write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,revision,uuid4(),Jsonb(dict(tanggal=str(today)))))
   improvement=purchase(ctx,10_000_000,parent)
   expected=read(role,"SELECT lajur.baca_kontrol_periode_buku('preview',%s)",(Jsonb(dict(period_id=str(period))),))[0]['snapshot']
   assert expected['total_outstanding']>=1 and any(x['module']=='sumber_perbaikan'and x['document_id']==str(improvement['doc'])for x in expected['outstanding'])
   raw=bridge.compose();manifest=bridge.manifest()
   with setup.admin()as c:
    before=metadata(c);facts=installed.facts(core,c,time.monotonic()+90)
    old_public=c.execute("SELECT pg_get_functiondef('lajur.baca_kontrol_periode_buku(text,jsonb)'::regprocedure)").fetchone()[0]
    old_guard=c.execute("SELECT pg_get_functiondef('lajur._kontrak_shared_penyesuaian_aset()'::regprocedure)").fetchone()[0]
    old_names=re.search(r'observed:=lajur._metadata_penyesuaian108\((ARRAY\[.*?\]::text\[\])\);',old_guard,re.S).group(1)
    c.execute('BEGIN');owner(c);c.execute(raw);reference=metadata(c);c.execute('ROLLBACK')
    changed={k:v for k,v in reference.items()if before.get(k)!=v};new_names={'function:'+x for x in bridge.PRIVATE};assert set(changed)==new_names|{'function:'+bridge.PUBLIC}
    assert all(before[k]['acl']==v['acl']for k,v in changed.items()if k in before)
    check('reference compiles with exactly two private helpers and one same-OID same-ACL facade, then rolls back to exact76',metadata(c)==before)
    c.execute('BEGIN');owner(c);c.execute(raw);actual=metadata(c);assert actual==reference
    # Build a stricter prototype guard from the source-compiled REFERENCE,
    # retaining every old object and adding both private helper definitions.
    names=c.execute('SELECT '+old_names).fetchone()[0];assert len(names)==112
    names=sorted(names+list(new_names));assert len(names)==114
    ref_subset={k:reference[k]for k in names};digest=c.execute("SELECT encode(sha256(convert_to(%s::jsonb::text,'UTF8')),'hex')",(Jsonb(ref_subset),)).fetchone()[0]
    names_sql='ARRAY['+','.join("'"+x.replace("'","''")+"'"for x in names)+']::text[]'
    guard=old_guard.replace(old_names,names_sql).replace('<>112','<>114').replace('07b14090b4fabbbf90bcc29494e668eb41d743456195dbbf2b8ecfa864015c56',digest)
    assert guard!=old_guard and '<>114'in guard and digest in guard
    c.execute(guard);c.execute('RESET ROLE');c.execute('COMMIT')
    check('source reference reapplied exactly and stricter prototype guard accepts all114 objects while unsealed runtime stays held',c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==('asset-adjustment/prospective-components/v1',)and not readiness.ready(c))
   payload=dict(company_id=str(company),**{'from':str(start),'to':str(end)},page=1,account_page=1,per_page=20)
   def month(who=role,**changes):return read(who,"SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload|changes),))[0]
   actual=month();check('monthly and stored-period snapshots have identical canonical cutoff, ledger totals, outstanding source and fingerprint',actual==expected)
   small=month(per_page=10);later=month(page=2,account_page=2,per_page=100)
   check('server page parameters remain bounded without altering full ledger or outstanding totals',small['per_page']==10 and later['page']==2 and later['account_page']==2 and len(later['outstanding'])==0 and small['total_outstanding']==actual['total_outstanding']==later['total_outstanding']and small['snapshot_fingerprint']==actual['snapshot_fingerprint']==later['snapshot_fingerprint'])
   deny('lajur_pilot_b',"SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload),),'42501')
   for field,value in [('page',0),('account_page',1000001),('per_page',15),('today','2000-01-01'),('from',str(start.replace(day=2)))]:deny(role,"SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload|{field:value}),),'22023')
   deny(role,"SELECT lajur.baca_kontrol_periode_buku('month_preview',%s)",(Jsonb(payload),),'25001',False)
   deny(role,'SELECT lajur._pratinjau_bulanan110(%s)',(Jsonb(payload),),'42501')
   check('foreign tenant, caller clock, invalid paging/range, write transaction and direct private helper are refused',True)
   with setup.admin()as c:
    c.execute('BEGIN');owner(c);c.execute("ALTER FUNCTION lajur._pratinjau_bulanan110(jsonb)SET work_mem='5MB'");assert c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==(None,);c.execute('ROLLBACK')
    check('prototype guard rejects private-helper metadata drift',c.execute('SELECT lajur.kontrak_penyesuaian_aset()').fetchone()==('asset-adjustment/prospective-components/v1',))
    c.execute('BEGIN');owner(c);c.execute(old_public);c.execute(old_guard)
    for signature in reversed(bridge.PRIVATE):c.execute('DROP FUNCTION '+signature)
    c.execute('RESET ROLE');c.execute('COMMIT');restored=metadata(c)
    installed.same_facts(facts,installed.facts(core,c,time.monotonic()+90))
    check('forward code restoration returns exact76 metadata/readiness and preserves all financial facts with zero leaked connections',restored==before and readiness.ready(c)and c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]==0)
   print('NEXT110_MONTH_PREVIEW_RESULT='+json.dumps(dict(status='VERIFIED_NATIVE_UNSEALED_READ_BRIDGE_NOT_RUNTIME_OR_RELEASE',checks=checks,manifest=manifest,reference_catalogue_sha256=digest,controlled_objects=114,canonical_cutoff=actual['cutoff'],outstanding=actual['total_outstanding'],prototype_guard=guard,beta_changed=False,full_ci=False,limits=['Independent final reseal/installer/startup/reader and Rust/API wiring still required','Prototype reference guard is not a released registry/seal','No native RustHTTP/TLS/browser or due-worker replay']),sort_keys=True),flush=True)
  except BaseException as e:
   print('NEXT110_MONTH_PREVIEW_FAILURE='+json.dumps(dict(type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e)[:1900],passed=checks)),flush=True);raise

def run(args,timeout=120):
 r=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if r.returncode:
  detail=next((x for x in r.stdout.splitlines()if x.startswith('NEXT110_MONTH_PREVIEW_FAILURE=')),None)
  if detail:print(detail,flush=True)
  raise RuntimeError('Scoped monthly fixture command failed: '+args[0]+' '+r.stderr[-500:])
 return r.stdout
def host():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 assert os.environ.get('GITHUB_REF')=='refs/heads/diag/month-preview110-native'and not any(k.startswith(('RAILWAY_','PG','LAJUR_'))for k in os.environ)
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']=='refs/heads/diag/month-preview110-native'
 assert event['after']==os.environ['GITHUB_SHA']==os.environ['CANDIDATE_SHA']==run(['git','rev-parse','HEAD']).strip()
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit()
 name='lajur-month110-'+rid+'-'+attempt;image=os.environ['PERIOD_QA_IMAGE'];started=False
 try:
  import secrets
  run(['docker','run','-d','--name',name,'--label','lajur.qa.run='+rid,'--network','none','--cpus','.5','--memory','500000000','-e','POSTGRES_PASSWORD='+secrets.token_urlsafe(32),'-e','POSTGRES_INITDB_ARGS=--auth-local=peer','--entrypoint','/usr/local/bin/docker-entrypoint.sh',image,'postgres','-c','listen_addresses=','-c','unix_socket_permissions=0770']);started=True
  for _ in range(100):
   if subprocess.run(['docker','exec','--user','postgres',name,'pg_isready','-h','/var/run/postgresql','-U','postgres'],capture_output=True).returncode==0:break
   time.sleep(.1)
  else:raise TimeoutError('Owned monthly fixture startup')
  info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid and info['HostConfig']['NetworkMode']=='none'and not info['HostConfig']['PortBindings']and info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
  run(['docker','exec',name,'mkdir','-p','/qa108/src'])
  for part in('rebuild','backend','docs'):run(['docker','cp',str(ROOT/part),name+':/qa108/src/'+part])
  out=run(['docker','exec','--user','postgres','-e','LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY','-e','GITHUB_RUN_ID='+rid,'-e','CANDIDATE_SHA='+os.environ['CANDIDATE_SHA'],name,'/usr/local/bin/python','-B','/qa108/src/rebuild/qa/next108/native_month_preview110.py','--inside'],600)
  lines=[x for x in out.splitlines()if x.startswith('NEXT110_MONTH_PREVIEW_RESULT=')];assert len(lines)==1;print(lines[0],flush=True)
 finally:
  if started:
   info=json.loads(run(['docker','inspect',name]))[0];assert info['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH110_FIXTURE_AND_VOLUME_REMOVED',flush=True)
def cleanup():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 rid,attempt=os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'];assert rid.isdigit()and attempt.isdigit();name='lajur-month110-'+rid+'-'+attempt
 found=subprocess.run(['docker','inspect',name],capture_output=True,text=True)
 if found.returncode:return
 assert json.loads(found.stdout)[0]['Config']['Labels']['lajur.qa.run']==rid;run(['docker','rm','-f','-v',name]);assert not run(['docker','ps','-aq','--filter','name=^/'+name+'$']).strip();print('OWNED_MONTH110_FIXTURE_AND_VOLUME_REMOVED_FALLBACK',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--inside']:inside()
 elif sys.argv[1:]==['--cleanup']:cleanup()
 else:assert not sys.argv[1:];host()
