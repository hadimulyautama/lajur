"""One owned disposable clone: actual CLOSED period; genuine public callers.
No source/Beta writes, grants, role switching, private financial calls or retries.
"""
import copy,hashlib,json,os,subprocess,sys,time,uuid
from pathlib import Path
from native_client import ROOT,DOCKER,literal
from lot72_client import Client
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'LOT72-CLOSED-PERIOD-FINAL-5a-resume.json';assert not out.exists(),'Read receipts; no automatic repeat'
m=json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text());cid=m['container'];assert cid=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'and m['module'][1]=='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
prior=json.loads((F/'LOT72-CLOSED-PERIOD-FINAL-5a.json').read_text());assert prior['phase']=='PREFLIGHT'and prior['intents']==[]and prior['error']=='Insufficient post-clone headroom'
db=prior['database'];private=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';assert private.is_dir();sourcefile=private/(db+'-source.dump');closedfile=private/(db+'-closed.dump')
s=dict(status='INTENT_ISOLATED_CLOSED_PERIOD',container=cid,source_database=m['database'],database=db,module=m['module'],phase='PREFLIGHT',intents=[],source_writes=False,beta_changes=False)
def save():out.write_text(json.dumps(s,indent=2,default=str)+'\n')
def run(args,raw=None,timeout=45):
 p=subprocess.run(DOCKER+args,input=raw,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError(p.stderr.decode()[-1800:])
 return p.stdout
def sql(database,q):return run(['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d',database],q.encode()).decode().strip()
def intent(phase):s['phase']=phase;s['intents'].append(dict(phase=phase,state='BEFORE_SOLE_CALL'));save()
def ack():s['intents'][-1]['state']='ACK_OBSERVED';save()
def snapshot(database):
 code="""import json,sys,time,psycopg
sys.path.insert(0,'/var/lib/postgresql/lajur-release-package72/code')
import package72_maintenance as op
core,_,_=op.inherited().load_engine()
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=sys.argv[1],autocommit=True)as c:r=core.read_snapshot(c,time.monotonic()+60)
print(json.dumps(r,default=str))
"""
 return json.loads(run(['exec','-u','postgres',cid,'/usr/local/bin/python','-B','-c',code,database]))
def archive(path,raw):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
try:
 save();assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',cid]).strip()==b'none'
 assert sql('postgres','SELECT count(*)FROM pg_database WHERE datname='+literal(db))=='0'
 cap=json.loads(sql(m['database'],"SELECT jsonb_build_object('usage',pg_database_size(current_database()),'journals',(SELECT count(*)FROM lajur.jurnal));"));assert cap['journals']==78
 free=int(run(['exec',cid,'/usr/local/bin/python','-c',"import os;f=os.statvfs('/var/lib/postgresql');print(f.f_bavail*f.f_frsize)"]).strip());required=max(512*1024**2,5*cap['usage']+256*1024**2);assert free-cap['usage']-32*1024**2>=required,'Insufficient post-clone headroom'
 s['capacity']=dict(free=free,database_bytes=cap['usage'],required=required,reserved_extra_bytes=32*1024**2);s['source_before']=snapshot(m['database']);save()
 intent('DUMP_SYNTHETIC_SOURCE');raw=run(['exec','-u','postgres',cid,'pg_dump','-Fc','--serializable-deferrable','-d',m['database']]);s['source_archive']=archive(sourcefile,raw);ack()
 intent('CREATE_OWNED_NEW_DATABASE');sql('postgres','CREATE DATABASE "'+db+'" TEMPLATE template0;');ack()
 intent('RESTORE_SOURCE_ARCHIVE');run(['exec','-i','-u','postgres',cid,'pg_restore','--single-transaction','--exit-on-error','-d',db],raw);ack();raw=None
 restored=snapshot(db);assert restored==s['source_before'],'Source and restored full212-table/4-sequence snapshot differ';s['restored_source_identical']=True;save()
 t='831c5c06-9595-4019-b496-bf1d363050a6';period=json.loads(sql(db,"SELECT to_jsonb(z)FROM lajur.periode z WHERE perusahaan_id='"+t+"'::uuid AND(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date BETWEEN awal AND akhir;"));assert period['terbuka']is True
 intent('CONFIGURE_ONLY_CLONE_EXISTING_PERIOD_CLOSED');changed=sql(db,"BEGIN;UPDATE lajur.periode SET terbuka=false WHERE id="+literal(period['id'])+"::uuid AND perusahaan_id='"+t+"'::uuid AND terbuka RETURNING id;COMMIT;");assert changed==period['id'];ack()
 closed=snapshot(db);expected=copy.deepcopy(restored);expected['tables']['periode']=closed['tables']['periode'];assert closed==expected and closed['tables']['periode']['count']==restored['tables']['periode']['count'];s['only_clone_period_fact_changed']=True;s['closed_period_before']=period;save()
 manifest=copy.deepcopy(m);manifest.update(database=db,source_database=m['database'],archive_path=str(sourcefile),backup_sha256=s['source_archive']['sha256'],clone_purpose='isolated actualclosedperiod negative only');mp=F/'LOT72-CLOSED-FIXTURE-FINAL-5a.json';assert not mp.exists();mp.write_text(json.dumps(manifest,indent=2)+'\n');c=Client(mp)
 assert c.sql("SELECT to_jsonb(lajur.periode_jurnal_manual35((CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date));")is False
 assert c.sql("SELECT to_jsonb(lajur.periode_jurnal_manual35((CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date));",'b')is True
 old=json.loads((F/'browser/qa-independent-lot72-one-parent-resume-9980-summary.json').read_text());body=copy.deepcopy(old['commands'][0]);body.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),fingerprint=None);body['input']['date']=c.identity['today'];body['input']['materials'][0]['lots']=[dict(lot_id='edf6bb00-3523-810c-5fd3-736f5991478d',revision=next(x for x in c.read_lot('lots',warehouse_id=body['input']['warehouse_id'],product_id=body['input']['materials'][0]['product_id'])['items']if x['lot_id']=='edf6bb00-3523-810c-5fd3-736f5991478d')['revision'],quantity_base='1')]
 code="""import json,sys,psycopg
from pathlib import Path
p=json.load(sys.stdin);a=json.loads(Path('/tmp/lajur-native68/runtime71/auth.private.json').read_text());results=[]
for op,name in[('preview','pratinjau_konversi_lot72'),('apply','simpan_konversi_lot72')]:
 body=dict(p['body']);body['fingerprint']=None if op=='preview'else'0'*64
 c=psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,options='-c statement_timeout=5000 -c lock_timeout=4000')
 try:
  assert c.pgconn.ssl_in_use;c.execute('BEGIN')
  try:c.execute('SELECT lajur.'+name+'(%s::jsonb)',(json.dumps(body),));raise AssertionError('Unexpected ACK; rollback, no retry')
  except psycopg.Error as e:
   assert e.sqlstate=='22023'and'periode terbuka'in str(e).lower(),str(e)
   results.append(dict(operation=op,sqlstate=e.sqlstate,message=e.diag.message_primary,commit=False))
 finally:c.rollback();c.close()
print(json.dumps(dict(results=results,tls_verify_full=True,principal='lajur_pilot_a',all_connections_closed=True)))
"""
 intent('TWO_PUBLIC_NEGATIVES_ALWAYS_ROLLBACK');proof=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',code],json.dumps(dict(database=db,body=body)).encode()));s['public_proof']=proof;ack();assert snapshot(db)==closed and snapshot(m['database'])==s['source_before']
 s['source_after_identical']=True;s['closed_after_identical']=True;save();intent('ARCHIVE_OWNED_CLOSED_FIXTURE');s['closed_archive']=archive(closedfile,run(['exec','-u','postgres',cid,'pg_dump','-Fc','-d',db]));ack()
 assert sql('postgres','SELECT count(*)FROM pg_stat_activity WHERE datname='+literal(db))=='0'
 intent('DROP_ONLY_OWNED_REDUNDANT_CLONE_AFTER_ARCHIVE');sql('postgres','DROP DATABASE "'+db+'";');ack();assert sql('postgres','SELECT count(*)FROM pg_database WHERE datname='+literal(db))=='0'
 s.update(status='PASS_ACTUAL_CLOSED_PERIOD_PUBLIC_PREVIEW_APPLY_TWO_NEGATIVES',phase='COMPLETED',clone_removed=True,limits=['Synthetic actualclosedperiod only; no race with live settings UI','No source/Beta writes or added privileges']);save();print(s['status'])
except BaseException as e:s.update(status='STOP_RECONCILE_CLOSED_FIXTURE_NO_RETRY',error_type=type(e).__name__,error=str(e)[:2500]);save();raise
