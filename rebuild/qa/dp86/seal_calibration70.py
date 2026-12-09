"""Seal measured native69→70 definitions/ACL without running a database."""
from pathlib import Path
import ast,hashlib,json,re,sys
W=Path(__file__).resolve().parents[3];sys.path[:0]=[str(W/'rebuild/tools'),str(W/'rebuild')]
assert len(sys.argv)==2
receipt=Path(sys.argv[1]).resolve();assert receipt.parent==W/'docs/qa/dp-pembelian86'
r=json.loads(receipt.read_text());assert r['status']=='PASS_DDL_ROLLBACK_CALIBRATED'
canon=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
delta={k:{op:sorted([ast.literal_eval(x)for x in xs],key=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')))for op,xs in parts.items()}for k,parts in r['metadata_delta'].items()}
p=W/'rebuild/app/advances_startup70.py';s=p.read_text();before={x['key']:x['before']for x in r['checks']if not x['is_registry']and x['before']!=x['after']};after={x['key']:x['after']for x in r['checks']if x['key']in before}
for name,value in dict(MIGRATION_SHA=r['module_sha256'],EXPECTED=r['expected'],PRIOR_BEFORE=before,PRIOR_AFTER=after,SYSTEM_AFTER=after['8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f']).items():s=re.sub(r'^'+name+r'=.*$',name+'='+repr(value),s,flags=re.M)
p.write_text(s)
p=W/'rebuild/tools/advances70_maintenance.py';s=p.read_text()
for name,value in dict(MODULE=['0070_uang_muka_pembelian',r['module_sha256']],TARGET_METADATA=r['after_metadata'],DELTA_SHA=canon(delta)).items():s=re.sub(r'^'+name+r'=.*$',name+'='+repr(value),s,flags=re.M)
p.write_text(s)
# Python timestamp bytecode may survive same-second, same-length pin edits.
# Only these rebuildable local cache files are removed, never run receipts.
for folder,name in[(W/'rebuild/tools','advances70_maintenance'),(W/'rebuild/app','advances_startup70')]:
 for f in(folder/'__pycache__').glob(name+'.*.pyc'):
  assert f.is_file()and not f.is_symlink();f.unlink()
import advances70_bundle as b
raw,rows,old,new=b.sources();assert new.pinned();checks0,checks1=b.checks(old),b.checks(new);sql=b.migration().encode()
for name,value in dict(CHECKS_BEFORE_SHA=canon(checks0),CHECKS_AFTER_SHA=canon(checks1),SQL_RENDER_SHA=hashlib.sha256(sql).hexdigest()).items():s=re.sub(r'^'+name+r'=.*$',name+'='+repr(value),s,flags=re.M)
p.write_text(s)
for f in(W/'rebuild/tools/__pycache__').glob('advances70_maintenance.*.pyc'):
 assert f.is_file()and not f.is_symlink();f.unlink()
p=W/'backend/src/persistence/dao/advances.rs';s=p.read_text();s,n=re.subn(r'REGISTRY_SHA:Option<&str>=Some\("[0-9a-f]{64}"\)', 'REGISTRY_SHA:Option<&str>=Some("'+r['module_sha256']+'")',s);assert n==1;p.write_text(s)
proof=dict(status='SEALED_NATIVE_CALIBRATION',module=r['module_sha256'],target_metadata=r['after_metadata'],delta_sha256=canon(delta),checks_before_sha256=canon(checks0),checks_after_sha256=canon(checks1),sql_sha256=hashlib.sha256(sql).hexdigest(),metadata_counts={k:{op:len(xs)for op,xs in v.items()}for k,v in delta.items()})
out=receipt.with_name(receipt.stem+'-SEAL.json');assert not out.exists();out.write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof,indent=2))
