"""Verify only the explicitly limited no-listener image-build input set."""
import hashlib,json
from pathlib import Path
from verify_context import checked_files
HERE=Path(__file__).resolve().parent
SOURCE='85787cd76cb5770db61da163e12c7f31ec8f851a66929ac42b94c0c854c489f8'
INPUTS='d562d4c4596a629079cece8e058cfbc44a1f6fc4ee0b3d309118b79fcc5da062'
MANIFEST='f3bd68509f22209e3aa268ab82428a95311985c92e80757a6222b04b025bc110'
EXCLUDED={'lajur/migrations/060_configuration.sql','lajur/migrations/100_provider_events.sql','docs/api-v1.openapi.json','django_runtime/dp_get_readonly_review.py','django_runtime/dp_provider_composition_review.py','django_runtime/dp_provider_validation_review.py','django_runtime/dp_snapshot_review.py'}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def verify(root=HERE):
 for name,pin in [('SOURCE-CANDIDATE.json',SOURCE),('inputs.json',INPUTS),('smoke-manifest.json',MANIFEST)]:
  p=root/name
  if p.is_symlink() or digest(p)!=pin:raise ValueError('pin')
 source=json.loads((root/'SOURCE-CANDIDATE.json').read_bytes());manifest=json.loads((root/'smoke-manifest.json').read_bytes());inputs=json.loads((root/'inputs.json').read_bytes())
 if manifest['format']!='lajur-narrow-smoke-only-v1' or manifest['source_manifest_sha256']!=SOURCE or set(manifest['excluded_paths'])!=EXCLUDED:raise ValueError('scope')
 if inputs['source_manifest_sha256']!=SOURCE or inputs['platform']!='linux/amd64' or inputs['hosted_ready'] is not False or len(inputs['wheels'])!=14:raise ValueError('inputs')
 full={row['path']:row['sha256'] for row in source['files']};rows=manifest['files']
 if len(full)!=len(source['files']) or len(rows)!=304 or any(full.get(row['path'])!=row['sha256'] for row in rows) or set(full)-{row['path'] for row in rows}!=EXCLUDED:raise ValueError('source_binding')
 for name,key in [('requirements-linux.lock','application_lock_sha256'),('server-requirements.review.lock','server_lock_sha256')]:
  if (root/name).is_symlink() or digest(root/name)!=inputs[key]:raise ValueError('lock')
 checked_files(root/'runtime',rows)
 return True
if __name__=='__main__':verify();print('narrow build-only context verified; no runtime authority')
