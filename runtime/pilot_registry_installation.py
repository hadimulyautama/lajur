"""Fixed Railway variables, operator-signed registry, release-owned pins."""
import atexit,os
from threading import Lock
from deployment_trust_anchor import CONFIG_KEY_SHA256,RECOVERY_KEY_SHA256,OPENSSL_SHA256,MIGRATION_SHA256
from operator_registry import load_signed_registry
from deployment_evidence import verify_bundle
from railway_runtime_materializer import materialize

_APP='/app';_APP_OWNER=0
_LOCK=Lock();_STATE=None

def load_registry():
 global _STATE
 with _LOCK:
  state=None
  try:
   if _STATE is not None:raise ValueError
   state=materialize(os.environ)
   registry=load_signed_registry(config_root=state.config,secrets_root=state.secrets,owner_uid=state.owner,service_group=state.group,
                                 config_key_sha256=CONFIG_KEY_SHA256,openssl_sha256=OPENSSL_SHA256)
   _STATE=state;atexit.register(state.cleanup)
   return registry
  except Exception:
   if state is not None:state.cleanup()
   raise RuntimeError('Standalone registry unavailable') from None

def _evidence(registry,ingress):
 try:
  state=_STATE
  if state is None:raise ValueError
  return verify_bundle(registry=registry,proof_root=state.approval,app_root=_APP,owner_uid=state.owner,app_owner_uid=_APP_OWNER,
                       public_key_sha256=RECOVERY_KEY_SHA256,openssl_sha256=OPENSSL_SHA256,
                       migration_sha256=MIGRATION_SHA256,require_ingress=ingress)
 except Exception:raise RuntimeError('Operational proofs unavailable') from None

def verify_recovery_proofs(registry):return _evidence(registry,False)
def verify_operational_proofs(registry):return _evidence(registry,True)
