"""Archive completed adapter-unit proof; remove this exact owned runtime only."""
from pathlib import Path
import json,subprocess,hashlib,tarfile,os,shutil
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-source1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_PRIVATE_RETURN74_ADAPTER_UNIT_FIXTURE';o=Q/'RETURN74-SOURCE-PROBE-CLEANUP.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];labels=meta['Config']['Labels'];assert labels['lajur.fixture']=='synthetic'and labels['lajur.owner']=='root'and labels['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
finished=json.loads((Q/'RETURN74-GENUINE-APPLY-PROBE.json').read_text());assert finished['status']=='ADAPTER_UNIT_COMPLETE_NOT_RELEASE_QA'and finished['attempt']['status']=='HELD_AT_NATIVE_GUARD_ROLLED_BACK'
for name in ['genuine-return-probe.json','genuine-return-probe-v2.json','genuine-return-apply-probe.json']:
 p=Q/('CHILD-'+name);assert not p.exists();p.write_bytes(subprocess.check_output(d+['exec',cid,'cat','/var/lib/postgresql/return74-bootstrap/'+name]))
sql="""SELECT jsonb_build_object('other_clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'prepared',(SELECT count(*)FROM pg_prepared_xacts),'journal',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.baris_jurnal x),'purchase',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.pembelian_barang_stok x),'provenance_rows',(SELECT count(*)FROM lajur.asal_baris_retur74));"""
check=json.loads(subprocess.check_output(d+['exec','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres','-c',sql]));before=json.loads((Q/'RETURN74-SOURCE-SCHEMA.json').read_text())['before'];assert check['other_clients']==check['prepared']==check['provenance_rows']==0 and check['journal']==before['journal']and check['purchase']==before['purchase']
archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-source-probe1-proof.tar';assert not archive.exists()
files=[p for p in sorted(Q.iterdir())if p.is_file()and(p.name.startswith(('RETURN74-','TAX74-','CHILD-'))or p.name in [mp.name,'SOURCE73-FUNCTIONS.json','RETURN73-ATTRIBUTES.json'])];pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files}
r=dict(status='INTENT_ARCHIVE_COMPLETED_PROBE_AND_REMOVE_RUNTIME',container=cid,operation=m['operation'],check=check,files=pins,archive=str(archive),full_ci=False,beta_touched=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save()
with archive.open('xb')as stream:
 os.chmod(archive,0o600)
 with tarfile.open(fileobj=stream,mode='w')as tf:
  for p in files:tf.add(p,arcname=p.name,recursive=False)
with tarfile.open(archive)as tf:
 for member in tf:assert member.isfile()and hashlib.sha256(tf.extractfile(member).read()).hexdigest()==pins[member.name]
r.update(status='PROOF_ARCHIVE_VERIFIED',archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size);save()
subprocess.run(d+['stop','--time','10',cid],capture_output=True,check=True,timeout=20);subprocess.run(d+['rm',cid],capture_output=True,check=True,timeout=15);assert subprocess.run(d+['inspect',cid],capture_output=True).returncode!=0
cache=Q/'vite-cache';assert cache.parent.resolve()==Q.resolve()and not cache.is_symlink()
if cache.exists():shutil.rmtree(cache)
r.update(status='PASS_FINISHED_SOURCE_PROBE_FIXTURE_REMOVED',removed=True,cache_removed=not cache.exists());save();m.update(status='CLOSED_SOURCE_ADAPTER_UNIT_PROBE',removed=True,cleanup_receipt=str(o));mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','container','archive_sha256','archive_bytes','cache_removed']}))
