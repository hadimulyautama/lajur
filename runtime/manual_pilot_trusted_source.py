"""QA-specific server-owned startup binding; no listener or database writes.
The external signed registry and operational proof gates remain mandatory.
"""

_QA_HOST='lajur-postgres-qa.railway.internal'
_QA_PORT=5432
_QA_CA_SHA256='52bb5eaf8e93072d342681a4502f06d8af36bc929b69c6f87d264ddc584febb9'
_QA_IDENTITY_ROLE='lajur_identity_web'

def _assert_qa_registry(registry):
 from verified_standalone import _validate
 from standalone_target_registry import _validate as validate_target
 _validate(registry)
 target=registry.target
 if (target.host!=_QA_HOST or target.port!=_QA_PORT or target.ca_sha256!=_QA_CA_SHA256
     or registry.identity_role!=_QA_IDENTITY_ROLE):
  raise ValueError('QA target unavailable')
 validate_target(target)


def load_server_registry():
 try:
  from pilot_registry_installation import load_registry
  from verified_standalone import _validate
  from standalone_target_registry import _validate as validate_target
  registry=load_registry()
  _validate(registry);validate_target(registry.target);_assert_qa_registry(registry)
  return registry
 except Exception:
  raise RuntimeError('Standalone trusted runtime unavailable') from None

def identity_database_options(registry,database):
 """Bind Django to the server target and a host-verified CA; no DB writes."""
 try:
  from verified_standalone import _validate
  from standalone_target_registry import _validate as validate_target
  _validate(registry);_assert_qa_registry(registry);target=registry.target;validate_target(target)
  if (not isinstance(database,dict) or database.get('ENGINE')!='django.db.backends.postgresql'
      or database.get('HOST')!=target.host or str(database.get('PORT'))!=str(target.port)
      or database.get('NAME')!=target.database or database.get('USER')!=registry.identity_role
      or database.get('OPTIONS') not in (None,{})):
   raise ValueError
  return {'sslmode':'verify-full','sslrootcert':str(target.ca_path),
          'connect_timeout':5,'options':'-c search_path=lajur_identity,pg_catalog'}
 except Exception:
  raise RuntimeError('Standalone trusted runtime unavailable') from None

def load_standalone_runtime(registry):
 try:
  from verified_standalone import prepare_verified
  _assert_qa_registry(registry)
  return prepare_verified(registry=registry)
 except Exception:
  raise RuntimeError('Standalone trusted runtime unavailable') from None
