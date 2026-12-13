"""Private combined source planning only. No registry number, seal, DB or deployment."""
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parents[2]
BASE='1308f6f714f8dc7afa482610ac80d4ef99113ece'
ORDER=('asset_domain','worker_bridge','source37_bridge','period_control','asset_readiness_bridge','cash_projection')
class NotReady(ValueError):pass

def prepare_private(manifest):
 if manifest.get('base_sha')!=BASE or manifest.get('status')!='REVIEWED_PRIVATE_INPUTS':raise NotReady('Reviewed complete source inputs required; marker-only acceptance is forbidden')
 parts=manifest.get('fragments',{})
 if set(parts)!=set(ORDER):raise NotReady('All asset/worker/source37/readiness fragments required; no partial package')
 texts=[];bindings=[]
 for key in ORDER:
  item=parts[key];name=item.get('path','');relative=Path(name)
  if relative.is_absolute()or '..'in relative.parts or not name.startswith('backend/migrations/pending_')or relative.suffix!='.sql':raise NotReady('Only reviewed private successor fragments accepted')
  path=ROOT/relative
  if path.is_symlink()or not path.is_file():raise NotReady('Missing native fragment: '+key)
  data=path.read_bytes();digest=hashlib.sha256(data).hexdigest()
  if item.get('sha256')!=digest:raise NotReady('Stale native fragment: '+key)
  texts.append(data.decode());bindings.append(dict(component=key,path=name,sha256=digest))
 return dict(status='PRIVATE_SOURCE_ONLY_NOT_INSTALLABLE',sql='\n'.join(texts),fragments=bindings,registry=None,activation=False,
  remaining=['Native asset/hooks proof','Final closed metadata/marker and compatible startup/rollback','Combined canonical readiness/API/worker/browser gates','Required host review'])

def assembled(*,purpose,manifest):
 if purpose!='private':raise NotReady('No Beta/fixture installer or registry is emitted before one combined seal is reviewed')
 return prepare_private(manifest)
