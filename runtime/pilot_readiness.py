"""Runtime dependency checks; no request/header selects trust or readiness.

Necessary database checks are not a release, ingress or recovery attestation.
The fixed server-owned operational-proof source must also accept the release.
"""
from threading import Lock
_lock=Lock()
_registry=None

def install(registry):
 global _registry
 from verified_standalone import _validate
 _validate(registry)
 with _lock:
  if _registry is not None:raise RuntimeError('Readiness already configured')
  _registry=registry

def _dependencies_ready():
 registry=_registry
 if registry is None:return False
 try:
  from verified_standalone import _validate,_identity_connection,_identity_marker,_ledger_marker
  from standalone_target_registry import server_role
  from pilot_catalog_guard import check_necessary_catalog
  from django_runtime.local_membership_standalone import eligible
  _validate(registry);_identity_marker(_identity_connection(),registry)
  admitted=False
  for binding in registry.bindings:
   conn=None
   try:
    conn=server_role(registry.target,binding.role,binding.secret).open_connection()
    _ledger_marker(conn,registry)
    evidence=check_necessary_catalog(conn,binding.role,binding.company,binding.actor)
    if evidence.necessary_checks_passed is not True or evidence.readiness is not False:raise ValueError
   finally:
    if conn is not None:conn.close()
   if eligible(binding.company,binding.actor) is True:admitted=True
  return admitted
 except Exception:
  return False

def ready():
 if not _dependencies_ready():return False
 try:
  from pilot_registry_installation import verify_recovery_proofs
  return verify_recovery_proofs(_registry) is True
 except Exception:return False

def business_ready():
 # The operational verifier validates the entire recovery bundle as well as
 # ingress; don't hash the whole package and invoke OpenSSL twice per request.
 if not _dependencies_ready():return False
 try:
  from pilot_registry_installation import verify_operational_proofs
  return verify_operational_proofs(_registry) is True
 except Exception:return False
