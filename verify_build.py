"""Review verifier; absence of proven runtime semantics blocks every build."""
import hashlib,json
from pathlib import Path
from verify_context import checked_files
HERE=Path(__file__).resolve().parent
SOURCE_PIN='ad56d0d1c643596c9d3f17d4eed8dd994835d0665d79e12879905387e019d8a7'
MANIFEST_PIN='31061721b5535c236479494f87b65f875ea4da99021b7074a48adc4ad76d752f'
INPUTS_PIN='216303ead49d12562ea702480e0f116a0aca14e51f8759fd9697e3b7addb14e5'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_files(root=HERE):
 for name,pin in (('SOURCE-CANDIDATE.json',SOURCE_PIN),('build-allowlist.json',MANIFEST_PIN),('inputs.json',INPUTS_PIN)):
  p=root/name
  if p.is_symlink() or sha(p)!=pin:raise ValueError('build_pin')
 plan=json.loads((root/'build-allowlist.json').read_bytes());source=json.loads((root/'SOURCE-CANDIDATE.json').read_bytes());inputs=json.loads((root/'inputs.json').read_bytes())
 if plan['source_manifest_sha256']!=SOURCE_PIN or plan['runtime_semantics_proved'] is not False or plan['hosted_ready'] is not False or inputs['source_manifest_sha256']!=SOURCE_PIN or inputs['hosted_ready'] is not False:raise ValueError('build_scope')
 mapping={r['path']:r['sha256'] for r in source['files']};rows=plan['files']
 if len(mapping)!=len(source['files']) or len(rows)!=318 or any(mapping.get(r['path'])!=r['sha256'] for r in rows):raise ValueError('source_binding')
 checked_files(root/'runtime',rows)
 for name,key in (('requirements-linux.lock','application_lock_sha256'),('server-requirements.review.lock','server_lock_sha256')):
  if (root/name).is_symlink() or sha(root/name)!=inputs[key]:raise ValueError('lock_hash')
 return True
def verify(root=HERE):
 verify_files(root)
 raise RuntimeError('runtime_semantics_unproved')
if __name__=='__main__':verify()
