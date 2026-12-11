"""Archive and remove only the completed old asset SQL lab; new System lab stays.
Protected source helpers, source fixtures, evidence and Beta are never removed.
"""
from pathlib import Path
import hashlib,io,json,os,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-asset1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_INACTIVE_ASSET74_EFFECT_SQL_QA_ONLY';cid=m['container'];assert cid=='989a93bb01de7edfc9aeb99281eb2003da4375450f6d24b98bb4e0156f24b817';o=Q/'ASSET74-SQL-LAB-CLEANUP.json';assert not o.exists()
for name in ['ASSET74-RETURN-SCENARIO1.json','ASSET74-STOP-SCENARIO1.json','ASSET74-REGISTER-PROJECTION-GENUINE-v2.json','ASSET74-HARNESS-PRIVACY-ASSERTION.json']:
 assert json.loads((Q/name).read_text())['status'].startswith('PASS_')
for p in Q.glob('FIXTURE74-SOURCE73*.json'):
 f=json.loads(p.read_text())
 if f.get('status','').startswith('ACTIVE')and f.get('container')!=cid:assert f.get('source_container')!=cid
new=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());assert new['container']!=cid and new['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Id']==cid and meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.operation']==m['operation']and meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
sql="BEGIN READ ONLY;SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_hash',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'other_clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'prepared',(SELECT count(*)FROM pg_prepared_xacts));ROLLBACK;"
x=subprocess.run(d+['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,capture_output=True,text=True,timeout=30);assert x.returncode==0;facts=json.loads(x.stdout);assert facts==dict(journals=85,journal_hash='0dbc02c22bb3728a141f36a4c48ed1c4',other_clients=0,prepared=0)
r=dict(status='INTENT_ARCHIVE_COMPLETED_ASSET_SQL_LAB',container=cid,operation=m['operation'],facts=facts,new_system_lab_preserved=new['container'],full_ci=False,beta_touched=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save()
raw=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dump','--format=custom','--dbname=postgres'],timeout=60);assert raw.startswith(b'PGDMP')
archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-asset-sql1-proof.tar';assert not archive.exists();files=[p for p in sorted(Q.iterdir())if p.is_file()and p!=o];assert not any('auth.private'in p.name or p.suffix in ['.key','.pem']for p in files);pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files};pins['asset-sql1-final.dump']=hashlib.sha256(raw).hexdigest()
with archive.open('xb')as stream:
 os.chmod(archive,0o600)
 with tarfile.open(fileobj=stream,mode='w')as t:
  for p in files:t.add(p,arcname=p.name,recursive=False)
  e=tarfile.TarInfo('asset-sql1-final.dump');e.size=len(raw);e.mode=0o600;t.addfile(e,io.BytesIO(raw))
with tarfile.open(archive)as t:
 for member in t:
  assert member.isfile()and hashlib.sha256(t.extractfile(member).read()).hexdigest()==pins[member.name]
r.update(status='ARCHIVE_VERIFIED_BEFORE_CLEANUP',archive=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size,files=pins);save()
subprocess.run(d+['stop','--time','10',cid],capture_output=True,check=True,timeout=20);subprocess.run(d+['rm',cid],capture_output=True,check=True,timeout=15);check=subprocess.run(d+['container','inspect',cid],capture_output=True,text=True);assert check.returncode!=0 and 'No such container'in check.stderr
assert json.loads(subprocess.check_output(d+['inspect',new['container']]))[0]['State']['Running']is True
r.update(status='PASS_COMPLETED_ASSET_SQL_LAB_REMOVED',removed=True);save();m.update(status='CLOSED_AFTER_ASSET_SQL_QA',removed=True,cleanup_receipt=str(o));mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','container','archive_sha256','archive_bytes','new_system_lab_preserved']}))
