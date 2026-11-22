"""Fixed server-owned standalone startup path; default registry denies."""

def load_server_registry():
 try:
  from pilot_registry_installation import load_registry
  from verified_standalone import _validate
  from standalone_target_registry import _validate as validate_target
  registry=load_registry()
  _validate(registry);validate_target(registry.target)
  return registry
 except Exception:
  raise RuntimeError('Standalone trusted runtime unavailable') from None

def identity_database_options(registry,database):
 """Bind Django to the server target and a host-verified CA; no DB writes."""
 try:
  from verified_standalone import _validate
  from standalone_target_registry import _validate as validate_target
  _validate(registry);target=registry.target;validate_target(target)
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
  return prepare_verified(registry=registry)
 except Exception:
  raise RuntimeError('Standalone trusted runtime unavailable') from None
