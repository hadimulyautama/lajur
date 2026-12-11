"""Remove only the two exact completed synthetic containers owned by this run."""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';out=W/'docs/qa/conversion96/CLEANUP.json';assert not out.exists();proof=json.loads((W/'docs/qa/conversion96/HTTP-READONLY.json').read_text());assert proof['status']=='VERIFIED_HTTP_GENUINE_TENANT_CHOICES'
m=json.loads((Q/'FIXTURE74-SOURCE73-conversion96.json').read_text());b=json.loads((Q/'RUNTIME74-ARM64-211915300d04.json').read_text());assert b['status']=='PASS_OFFLINE_PRODUCTION_RUNTIME_BUILD';d=['/usr/local/bin/docker','--context','desktop-linux'];ids=[m['container'],b['container']];assert len(set(ids))==2
for cid in ids:
 meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Id']==cid and meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'
 if cid==m['container']:assert meta['Config']['Labels']['lajur.operation']==m['operation']
 else:assert meta['Name'].lstrip('/')==b['container_name']and meta['State']['ExitCode']==0
archive=Path(b['binary_archive']);assert hashlib.sha256(archive.read_bytes()).hexdigest()==b['binary_archive_sha256']
r=dict(status='INTENT_CLEANUP_COMPLETED_SYNTHETIC_ONLY',containers=ids,operation=m['operation'],proof='HTTP-READONLY.json',source_fixtures_untouched=True,beta_touched=False);out.write_text(json.dumps(r,indent=2)+'\n')
for cid in ids:
 subprocess.run(d+['rm','-f',cid],capture_output=True,check=True,timeout=20)
 assert subprocess.run(d+['inspect',cid],capture_output=True,timeout=10).returncode!=0
r.update(status='VERIFIED_COMPLETED_FIXTURE_CLEANUP',removed_containers=2);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
