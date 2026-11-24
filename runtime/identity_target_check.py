"""Read-only necessary identity target check for review; never grants readiness.

A server-owned DedicatedTarget must already be authenticated by an independent
owner-controlled registry. Matching host, DB and TLS is not that attestation.
No request, DSN or caller-supplied SQL may determine the target or role.
"""
from dataclasses import dataclass
from pathlib import Path
from standalone_target_registry import DedicatedTarget,_validate,_NAME

_QUERY="SELECT current_database(), session_user, current_user, (SELECT ssl FROM pg_catalog.pg_stat_ssl WHERE pid=pg_catalog.pg_backend_pid())"

@dataclass(frozen=True)
class IdentityTargetEvidence:
 necessary_checks_passed: bool
 readiness: bool=False

def check_identity_target(connection,target,expected_role):
 """Check actual Django PG connection; no DDL, data read or secrets returned."""
 try:
  if type(target) is not DedicatedTarget or not isinstance(expected_role,str) or not _NAME.fullmatch(expected_role):raise ValueError
  _validate(target)
  settings=connection.settings_dict
  if not isinstance(settings,dict) or settings.get('ENGINE')!='django.db.backends.postgresql':raise ValueError
  if (settings.get('HOST')!=target.host or str(settings.get('PORT'))!=str(target.port)
      or settings.get('NAME')!=target.database or settings.get('USER')!=expected_role):raise ValueError
  options=settings.get('OPTIONS')
  if not isinstance(options,dict) or set(options)-{'sslmode','sslrootcert','options','connect_timeout'}:raise ValueError
  if options.get('sslmode')!='verify-full' or options.get('sslrootcert')!=str(target.ca_path):raise ValueError
  if not connection.get_autocommit():raise ValueError
  connection.ensure_connection();info=connection.connection.info
  if (info.host!=target.host or str(info.port)!=str(target.port) or info.dbname!=target.database
      or info.user!=expected_role):raise ValueError
  with connection.cursor() as cursor:
   cursor.execute(_QUERY)
   if tuple(cursor.fetchone() or ())!=(target.database,expected_role,expected_role,True):raise ValueError
  # Detect CA replacement during connection/check. Deployment must also ensure
  # the mounted CA is owner-controlled, immutable and remains stable thereafter.
  _validate(target)
  return IdentityTargetEvidence(True)
 except Exception:
  try:connection.close()
  except Exception:pass
  raise ValueError('Identity target unavailable') from None
