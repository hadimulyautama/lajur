"""One-shot sealed73 install/backup/restore in NEW disposable native databases.
No hosted target, no credentials/data exported; archive contains synthetic facts only.
"""
import hashlib,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
import payment_correction73_source as source
from app import payment_correction_startup73 as spec
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
from lot72_client import Client as SourceClient
from native_client import DOCKER,literal
c=SourceClient();m=c.manifest;assert m['module']==[source.prior.VERSION,source.PRIOR_SHA]
raw,module,_,_=source.assembled();assert module==[spec.VERSION,spec.MIGRATION_SHA]and spec.pinned()
generation=sys.argv[1:]
assert generation in([],['4'])
version='4'if generation else'3'
name='uji_lajur_payment73_'+module[1][:12]+'_v'+version;restore=name+'_restore'
folder=ROOT/'docs/qa/payment_correction73';out=folder/('SEALED-INSTALL-v'+version+'.json');assert not out.exists(),'Read existing intent and reconcile, never repeat automatically'
archive=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives'/(name+'.dump');assert not archive.exists()
def run(args,body=None,timeout=60):
 q=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-3000:])
 return q.stdout
def sql(db,q):return run(['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],q.encode()).decode().strip()
assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',m['container']]).strip()==b'none'
pre=json.loads(sql('postgres',"SELECT jsonb_build_object('targets',(SELECT count(*)FROM pg_database WHERE datname IN("+literal(name)+','+literal(restore)+")),'source_clients',(SELECT count(*)FROM pg_stat_activity WHERE datname="+literal(m['database'])+"AND backend_type='client backend'))"));assert pre==dict(targets=0,source_clients=0)
data_dir=sql('postgres','SHOW data_directory');assert data_dir.startswith('/var/lib/postgresql/')
capacity=run(['exec',m['container'],'df','-B1',data_dir]).decode();assert len(capacity.splitlines())==2
# Require three exact DB sizes plus 256MiB untouched reserve. The first generic
# 512MiB check stopped before any mutation; measured DB size is about 34MB.
free=int(capacity.splitlines()[1].split()[3]);dbsize=int(sql('postgres','SELECT pg_database_size('+literal(m['database'])+')'));required=dbsize*3+256*1024*1024;assert free>required
image="SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.jurnal x),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x))"
before=json.loads(sql(m['database'],image))
r=dict(status='INTENT_SEALED73_DISPOSABLE',container=m['container'],source_database=m['database'],database=name,restore_database=restore,module=module,network='none',before=before,source_size=dbsize,free_bytes=free,required_bytes=required,beta_touched=False,financial_writes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save()
try:
 sql('postgres','CREATE DATABASE "'+name+'" TEMPLATE "'+m['database']+'"');r['phase']='CLONE_ACK';save()
 started=time.monotonic();sql(name,'BEGIN;\n'+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\nCOMMIT;');r.update(phase='MIGRATION_COMMIT_ACK',migration_seconds=time.monotonic()-started);save()
 after=json.loads(sql(name,image));assert after==before
 verification=json.loads(sql(name,"SELECT jsonb_build_object('registry',lajur.registri_koreksi_pembayaran73(),'compat',lajur.registri_lot_fisik72(),'markers',(SELECT count(*)FROM lajur.migrasi_modul),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'))"));assert verification==dict(registry=module[1],compat=source.PRIOR_SHA,markers=70,tables=213)
 r.update(phase='EXACT73_VERIFIED',verification=verification,after=after);save()
 started=time.monotonic();data=run(['exec','-u','postgres',m['container'],'pg_dump','-Fc','-d',name]);archive.write_bytes(data);archive.chmod(0o600);run(['exec','-i','-u','postgres',m['container'],'pg_restore','--list'],data)
 r.update(phase='BACKUP_VERIFIED',backup_path=str(archive),backup_sha256=hashlib.sha256(data).hexdigest(),backup_bytes=len(data),backup_seconds=time.monotonic()-started);save()
 sql('postgres','CREATE DATABASE "'+restore+'" TEMPLATE template0');r['phase']='RESTORE_DATABASE_CREATED';save()
 started=time.monotonic();run(['exec','-i','-u','postgres',m['container'],'pg_restore','--exit-on-error','-d',restore],data)
 restored=json.loads(sql(restore,image));assert restored==after
 assert sql(restore,'SELECT lajur.registri_koreksi_pembayaran73()')==module[1]
 assert json.loads(sql(m['database'],image))==before
 r.update(status='PASS_SEALED73_BACKUP_RESTORE_INSTALL',phase='DONE',restore_seconds=time.monotonic()-started,restored=restored,source_unchanged=True);save()
 # Preserve old proof pointer before selecting sealed v3 for subsequent QA.
 pointer=folder/'FIXTURE-CURRENT.json';saved=folder/('FIXTURE-CURRENT-before-v'+version+'.json');assert pointer.exists()and not saved.exists();saved.write_bytes(pointer.read_bytes())
 manifest=dict(status='PASS_DISPOSABLE_CLONE_EXACT72',container=m['container'],database=name,source_database=m['database'],source_module=m['module'],module=module,network='none',generation=int(version),sealed=True,receipt=str(out.relative_to(ROOT)))
 (folder/('FIXTURE-v'+version+'.json')).write_text(json.dumps(manifest,indent=2)+'\n');pointer.write_text(json.dumps(manifest,indent=2)+'\n')
 print(json.dumps({k:r[k]for k in('status','database','module','verification','backup_bytes','restore_seconds')}))
except BaseException as e:
 r.update(status='STOP_RECONCILE_SEALED73',error=str(e));save();raise
