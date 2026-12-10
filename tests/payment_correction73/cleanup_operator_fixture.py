"""Immediately clean the finished operator fixture; retain unique QA proof only."""
from pathlib import Path
import json,hashlib,os,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';A=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';D=['/usr/local/bin/docker','--context','desktop-linux']
stage=json.loads((F/'OPERATOR73-STAGED.json').read_text());done=json.loads((F/'OPERATOR73-RUN.json').read_text());assert done['status']=='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'and done['result']['cleanup']=='UNFROZEN'
cid=stage['container'];assert cid==done['container']=='500c75d8a6b425383bda36629156b9974aac4183896d745e560355aa7a31036b'
out=F/'OPERATOR73-CLEANUP.json';assert not out.exists();archive=A/('payment73-operator-'+stage['operation']+'-proof.tar');assert not archive.exists()
r=dict(status='INTENT_CLEAN_FINISHED_OPERATOR_FIXTURE',container=cid,operation=stage['operation'],archive_path=str(archive),beta_changes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def run(args,body=None,timeout=30):
 q=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-1200:])
 return q.stdout
save();meta=json.loads(run(['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'
namespace='/var/lib/postgresql/lajur-release-payment73';finish=namespace+'/runs/'+stage['operation']+'/operation-finished.json';raw=run(['exec',cid,'cat',finish]);proof=json.loads(raw);assert proof['status']=='PASS'and proof['phase']=='COMPLETED'and proof['cleanup']['status']=='UNFROZEN'
q="SELECT jsonb_build_object('clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'prepared',(SELECT count(*)FROM pg_prepared_xacts),'module',lajur.registri_koreksi_pembayaran73());"
check=json.loads(run(['exec','-u','postgres',cid,'psql','-X','-qAt','-d','postgres','-c',q]));assert check==dict(clients=0,prepared=0,module=stage['module'][1])
fd=os.open(archive,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'wb')as stream:
 p=subprocess.run(D+['exec','-u','0',cid,'tar','-C','/var/lib/postgresql','-cf','-','lajur-release-payment73'],stdout=stream,stderr=subprocess.PIPE,timeout=45);stream.flush();os.fsync(stream.fileno());assert p.returncode==0
hashes=set()
with tarfile.open(archive,'r:')as tf:
 for m in tf:
  assert not m.name.startswith('/')and'..'not in Path(m.name).parts
  if not m.isfile():continue
  h=hashlib.sha256();f=tf.extractfile(m)
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
  hashes.add(h.hexdigest())
assert hashlib.sha256(raw).hexdigest()in hashes
# Both mandatory source/target backups are retained in the completed proof namespace.
source=json.loads((F/'OPERATOR73-FINAL-PROOF.json').read_text());required=[]
for name in('source_restore','target_restore'):
 v=source[name];pin=v.get('dump_sha256')or v.get('sha256')
 if pin:required.append(pin)
assert len(required)==2 and all(pin in hashes for pin in required)
# Retain both source and target dump proofs before removing the owned runtime.
r.update(status='PROOF_ARCHIVE_VERIFIED',archive_bytes=archive.stat().st_size,archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),finished_proof_sha256=hashlib.sha256(raw).hexdigest(),pre_cleanup=check);save()
assert run(['exec',cid,'cat',finish])==raw
run(['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_ctl','-D','/var/lib/postgresql/18/docker','-m','fast','-w','stop']);r['status']='OWNED_POSTGRES_STOPPED';save();run(['stop','--time','5',cid]);run(['rm',cid]);assert subprocess.run(D+['inspect',cid],capture_output=True).returncode!=0
r.update(status='PASS_FINISHED_OPERATOR_FIXTURE_REMOVED',evidence_retained=True);save();print(json.dumps({k:v for k,v in r.items()if k!='pre_cleanup'}))
