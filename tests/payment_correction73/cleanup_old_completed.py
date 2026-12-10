"""Exact five old completed fixtures from independent inventory; no bulk prune.
Retain only unique operation proofs/dumps privately, then remove disposable data.
"""
import hashlib,json,os,subprocess,tarfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';A=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';D=['/usr/local/bin/docker','--context','desktop-linux']
p=F/'OLD-FIXTURE-INVENTORY.json';assert hashlib.sha256(p.read_bytes()).hexdigest()=='fa681999c036f3e5d977357b02ae128571e7f8b03960761f515a5e7e75124768';inventory=json.loads(p.read_text());items=inventory['safe_remove'];assert len(items)==5
protected={x['container_id']for x in inventory['skip']};assert not protected&{x['container_id']for x in items}
out=F/'OLD-FIXTURE-CLEANUP.json';resume=sys.argv[1:]==['--resume'];assert sys.argv[1:]in([],['--resume']);assert out.exists()if resume else not out.exists()
r=dict(status='INTENT_EXACT_OLD_FIXTURE_CLEANUP',results=[],skipped=inventory['skip'],beta_touched=False,images_volumes_bind_sources_deleted=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def command(args,body=None,timeout=30):
 q=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-1400:])
 return q.stdout
if resume:
 old=out.read_bytes();r=json.loads(old);assert r['status']=='STOP_RECONCILE_OLD_CLEANUP'and len(r['results'])==4 and all(x['status']=='PASS_COMPLETED_FIXTURE_REMOVED'for x in r['results'])
 h=out.with_name('OLD-FIXTURE-CLEANUP-PREFLIGHT-HISTORY.json');assert not h.exists();h.write_bytes(old)
 r.update(status='RESUME_VERIFIED_LEGACY_LOOPBACK_FIXTURE',prior_receipt=h.name,legacy_network_exception='Only exact c30451... completed numbering37 fixture; default bridge,5432 bound only127.0.0.1,0 clients,noappserver,never current73 dependency')
else:r['container_count_before']=len(command(['ps','-aq']).splitlines())
save()
try:
 for item in items:
  cid=item['container_id']
  if any(x['container']==cid and x['status']=='PASS_COMPLETED_FIXTURE_REMOVED'for x in r['results']):
   assert subprocess.run(D+['inspect',cid],capture_output=True).returncode!=0
   continue
  meta=json.loads(command(['inspect',cid]))[0];assert meta['State']['Running']and meta['Image']==item['image']and meta['Config']['Labels']==item['owner_labels']
  if cid=='c30451cffbe9d77b1c41c50f8fb6368a439d6672158d556bfb2445345a8e3b69':
   assert resume and meta['HostConfig']['NetworkMode']=='default'and meta['HostConfig']['PortBindings']=={'5432/tcp':[{'HostIp':'127.0.0.1','HostPort':'0'}]}
  else:assert meta['HostConfig']['NetworkMode']=='none'
  assert meta['HostConfig']['Tmpfs']=={item['expected_tmpfs_target']:item['tmpfs_options']}
  binds=[{k:m[k]for k in('Type','Source','Destination','RW')}for m in meta['Mounts']if m['Type']=='bind'];assert binds==item['bind_mounts']
  raw=command(['exec',cid,'cat',item['completed_receipt_path']]);assert hashlib.sha256(raw).hexdigest()==item['completed_receipt_sha256'];done=json.loads(raw);assert done['status']=='PASS'and done['phase']=='COMPLETED'and done['cleanup']['status']=='UNFROZEN'
  check="SELECT jsonb_build_object('clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'active',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND state='active'AND pid<>pg_backend_pid()),'data_directory',current_setting('data_directory'));"
  observed=json.loads(command(['exec','-u','postgres',cid,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d','postgres','-c',check]));assert observed==dict(clients=0,active=0,data_directory=item['expected_pgdata'])
  code="""from pathlib import Path
import os,json
names=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit()or int(p.name)==os.getpid():continue
 try:
  state=next(x for x in(p/'status').read_text().splitlines()if x.startswith('State:')).split()[1]
  if state!='Z':names.append((p/'comm').read_text().strip())
 except(FileNotFoundError,PermissionError):pass
assert set(names)<={'postgres','sh','sleep','tail'},names
print(json.dumps(sorted(set(names))))"""
  processes=json.loads(command(['exec',cid,'/usr/local/bin/python','-B','-c',code]))
  archive=A/('completed-fixture-'+cid[:12]+'-proof.tar');assert not archive.exists()
  entry=dict(container=cid,status='INTENT_ARCHIVE_UNIQUE_PROOF',operation=item['completed_operation'],sessions=observed,process_names=processes,archive=str(archive));r['results'].append(entry);save()
  namespace=Path(item['proof_namespace_to_preserve']);assert str(namespace).startswith('/var/lib/postgresql/lajur-release-')and namespace.name.startswith('lajur-release-')
  fd=os.open(archive,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
  with os.fdopen(fd,'wb')as stream:
   q=subprocess.run(D+['exec','-u','0',cid,'tar','-C',str(namespace.parent),'-cf','-',namespace.name],stdout=stream,stderr=subprocess.PIPE,timeout=55);stream.flush();os.fsync(stream.fileno())
  assert q.returncode==0,q.stderr.decode()[-700:]
  hashes=set();files=0;total=0
  with tarfile.open(archive,'r:')as tf:
   for member in tf:
    assert not member.name.startswith('/')and'..'not in Path(member.name).parts
    if not member.isfile():continue
    h=hashlib.sha256();f=tf.extractfile(member)
    for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    hashes.add(h.hexdigest());files+=1;total+=member.size
  expected={item['completed_receipt_sha256'],item['runner_code']['expected_sha256'],item['backup_sha256']}
  if item['target_backup_sha256']:expected.add(item['target_backup_sha256'])
  assert expected<=hashes,'Unique proof/dump missing from archive'
  ah=hashlib.sha256()
  with archive.open('rb')as stream:
   for chunk in iter(lambda:stream.read(1024**2),b''):ah.update(chunk)
  entry.update(status='UNIQUE_PROOF_ARCHIVE_VERIFIED',archive_sha256=ah.hexdigest(),archive_bytes=archive.stat().st_size,archived_files=files,source_target_proofs_preserved=True);save()
  # Recheck source completion and zero clients immediately before graceful stop.
  assert command(['exec',cid,'cat',item['completed_receipt_path']])==raw
  assert json.loads(command(['exec','-u','postgres',cid,'psql','-X','-q','-At','-d','postgres','-c',check]))['clients']==0
  entry['status']='INTENT_STOP_COMPLETED_OWNED_POSTGRES';save();command(['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_ctl','-D',item['expected_pgdata'],'-m','fast','-w','stop'],timeout=20)
  entry['status']='POSTGRES_STOPPED';save();command(['stop','--time','5',cid],timeout=15);entry['status']='CONTAINER_STOPPED';save();command(['rm',cid],timeout=10)
  q=subprocess.run(D+['inspect',cid],capture_output=True);assert q.returncode!=0;entry['status']='PASS_COMPLETED_FIXTURE_REMOVED';save()
 r.update(status='PASS_FIVE_OLD_COMPLETED_FIXTURES_REMOVED',count=len(r['results']),container_count_after=len(command(['ps','-aq']).splitlines()));assert r['container_count_after']==r['container_count_before']-5;save();print(json.dumps({k:v for k,v in r.items()if k not in('results','skipped')}))
except BaseException as e:r.update(status='STOP_RECONCILE_OLD_CLEANUP',error=str(e));save();raise
