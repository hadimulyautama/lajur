"""User requested immediate removal of finished fixtures; preserve QA evidence.
Remove only three exact stopped/archived containers and their redundant NEW cold
archives. Original release QA receipts/logical proof archives remain protected.
"""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';A=ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives';D=['/usr/local/bin/docker','--context','desktop-linux']
proof=json.loads((F/'COMPLETED-CAPACITY-COLD-ARCHIVE.json').read_text());assert proof['status']=='PASS_THREE_COMPLETED_FIXTURES_COLD_ARCHIVED_MEMORY_RELEASED'
out=F/'COMPLETED-CAPACITY-REMOVED.json';assert not out.exists()
r=dict(status='INTENT_REMOVE_FINISHED_FIXTURES',authorization='Pak Wahid: fixture pengujian kalau selesai langsung dihapus saja',results=[],active_qa_touched=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for x in iter(lambda:f.read(1024**2),b''):h.update(x)
 return h.hexdigest()
save()
for item in proof['results']:
 cid=item['container'];assert item['status']=='PASS_COMPLETED_CONTAINER_STOPPED_COLD_DATA_RETAINED'
 meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert not meta['State']['Running']and meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'
 p=Path(item['archive']);assert p.parent==A and p.name=='capacity72-'+cid[:12]+'-cold-pgdata.tar'and sha(p)==item['archive_sha256']
 m=p.with_suffix('.manifest.json');assert sha(m)==item['manifest_sha256']
 x=dict(container=cid,status='INTENT_REMOVE_STOPPED',cold_archive_bytes=p.stat().st_size);r['results'].append(x);save()
 subprocess.run(D+['rm',cid],check=True,capture_output=True,timeout=10);q=subprocess.run(D+['inspect',cid],capture_output=True);assert q.returncode!=0
 x['status']='CONTAINER_REMOVED';save();p.unlink();m.unlink();x.update(status='PASS_FINISHED_FIXTURE_REMOVED',cold_duplicate_removed=True,evidence_retained=True);save()
r.update(status='PASS_THREE_FINISHED_FIXTURES_REMOVED',count=len(r['results']),redundant_cold_archive_bytes_removed=sum(x['cold_archive_bytes']for x in r['results']));save();print(json.dumps({k:v for k,v in r.items()if k!='results'}))
