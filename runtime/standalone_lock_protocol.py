"""Unregistered PG transaction-lock protocol. Does not open or commit a DB.

Server-owned binding and dedicated target validation are prerequisites. This
module is review-only and does not replace the existing legacy transaction.
"""
from uuid import UUID
from psycopg.pq import TransactionStatus
from hosted_request_binding import RequestBinding

# A dedicated DB-wide key, reserved for coordination; ownership review must
# confirm no collision with other advisory locks. Both modes use this exact key.
GLOBAL_LOCK=72340172838076673
_STATE='SELECT session_user,current_user,pg_catalog.pg_current_xact_id()::text,pg_catalog.pg_backend_pid()'
_GLOBAL_SHARED='SELECT pg_catalog.pg_advisory_xact_lock_shared(%s)'
_TENANT_EXCLUSIVE='SELECT pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(%s,727))'
_AUTH='SELECT actor_id, company_id, ledger_role, backend_pid, allowed FROM lajur_identity.lock_manual_post()'


def _deny(connection,message):
 try:
  if connection.info.transaction_status!=TransactionStatus.IDLE:connection.execute('ROLLBACK')
 except Exception:
  try:connection.close()
  except Exception:pass
 raise ValueError(message) from None


def acquire_manual(connection,binding,role):
 """Acquire global-shared -> tenant-advisory -> Company authority until caller COMMIT.

 Must be invoked immediately after BEGIN on the same connection, before any
 ledger/identity row locks or business statements. It never retries or commits.
 """
 try:
  if type(binding) is not RequestBinding or type(role) is not str or not role:
   raise ValueError
  if str(UUID(binding.company_id))!=binding.company_id or str(UUID(binding.user_id))!=binding.user_id:
   raise ValueError
  if connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  before=connection.execute(_STATE).fetchone()
  if (not isinstance(before,tuple) or len(before)!=4 or before[:2]!=(role,role)
      or not isinstance(before[2],str) or not before[2].isdigit()
      or type(before[3]) is not int or before[3]<=0 or before[3]!=connection.info.backend_pid):raise ValueError
  connection.execute("SET LOCAL lock_timeout = '3s'")
  connection.execute(_GLOBAL_SHARED,(GLOBAL_LOCK,))
  connection.execute(_TENANT_EXCLUSIVE,(binding.company_id,))
  rows=connection.execute(_AUTH).fetchall()
  after=connection.execute(_STATE).fetchone()
  if after!=before or connection.info.backend_pid!=before[3] or connection.info.transaction_status!=TransactionStatus.INTRANS or len(rows)!=1:raise ValueError
  actor,company,actual_role,pid,allowed=rows[0]
  if (str(actor)!=binding.user_id or str(company)!=binding.company_id or actual_role!=role
      or type(pid) is not int or pid!=before[3] or allowed is not True):raise ValueError
  return True
 except Exception:
  _deny(connection,'Authority lock unavailable')


def acquire_migrator(connection,role):
 """Acquire exclusive global lock in the caller's transaction; no migration."""
 try:
  if type(role) is not str or not role or connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  before=connection.execute(_STATE).fetchone()
  if (not isinstance(before,tuple) or len(before)!=4 or before[:2]!=(role,role)
      or not isinstance(before[2],str) or not before[2].isdigit()
      or type(before[3]) is not int or before[3]<=0 or before[3]!=connection.info.backend_pid):raise ValueError
  connection.execute("SET LOCAL lock_timeout = '3s'")
  connection.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)',(GLOBAL_LOCK,))
  if connection.execute(_STATE).fetchone()!=before or connection.info.backend_pid!=before[3] or connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  return True
 except Exception:
  _deny(connection,'Migration lock unavailable')


_WRITERS={
 'admission_revoke':'SELECT company_id,backend_pid,changed FROM lajur_identity.revoke_local_admission()',
 'admission_grant':'SELECT company_id,backend_pid,changed FROM lajur_identity.provision_local_admission()',
 'permission_revoke':'SELECT company_id,backend_pid,changed FROM lajur_identity.revoke_manual_permission()',
 'permission_restore':'SELECT company_id,backend_pid,changed FROM lajur_identity.restore_manual_permission()',
}

def acquire_writer(connection,role,company,action):
 """Acquire same locks and invoke only one fixed owner-controlled writer.

 Caller supplies binding from trusted server registry, never a web request.
 Writer function must itself lock the bound Company row and recheck authority.
 """
 try:
  if type(role) is not str or not role or type(company) is not str or str(UUID(company))!=company or action not in _WRITERS or connection.info.transaction_status!=TransactionStatus.INTRANS:raise ValueError
  before=connection.execute(_STATE).fetchone()
  if (not isinstance(before,tuple) or len(before)!=4 or before[:2]!=(role,role)
      or not isinstance(before[2],str) or not before[2].isdigit()
      or type(before[3]) is not int or before[3]<=0 or before[3]!=connection.info.backend_pid):raise ValueError
  connection.execute("SET LOCAL lock_timeout = '3s'")
  connection.execute(_GLOBAL_SHARED,(GLOBAL_LOCK,))
  connection.execute(_TENANT_EXCLUSIVE,(company,))
  rows=connection.execute(_WRITERS[action]).fetchall()
  if connection.execute(_STATE).fetchone()!=before or connection.info.backend_pid!=before[3] or connection.info.transaction_status!=TransactionStatus.INTRANS or len(rows)!=1:raise ValueError
  result_company,pid,changed=rows[0]
  if str(result_company)!=company or type(pid) is not int or pid!=before[3] or changed is not True:raise ValueError
  return True
 except Exception:
  _deny(connection,'Authority writer unavailable')
