"""Unregistered review-only fence for the single manual journal action.

The authority function is not installed by this module.  Never treat this
class or an HTTP value as evidence that its database contract is present.
"""
from psycopg.pq import TransactionStatus
from hosted_request_binding import RequestBinding
from lajur.authority_fence import AuthorityFence,FenceReceipt
from lajur.shared_ledger_scoped import SharedLedgerDenied

_XACT='SELECT pg_catalog.pg_current_xact_id()::text, pg_catalog.pg_backend_pid()'
_MANUAL='SELECT actor_id, company_id, ledger_role, backend_pid, allowed FROM lajur_identity.lock_manual_post()'

class StandaloneManualFence(AuthorityFence):
 def acquire(self,connection,binding,expected_role,backend_pid):
  try:
   if (type(binding) is not RequestBinding or not isinstance(expected_role,str) or not expected_role
       or type(backend_pid) is not int or backend_pid<=0
       or connection.info.backend_pid!=backend_pid
       or connection.info.transaction_status!=TransactionStatus.INTRANS):raise ValueError
   before=connection.execute(_XACT).fetchone()
   if not isinstance(before,tuple) or len(before)!=2 or not isinstance(before[0],str) or not before[0].isdigit() or before[1]!=backend_pid:raise ValueError
   # Bound lock wait before attempting the authority lock; transaction holds it.
   connection.execute("SET LOCAL lock_timeout = '3s'")
   rows=connection.execute(_MANUAL).fetchall()
   after=connection.execute(_XACT).fetchone()
   if after!=before or connection.info.backend_pid!=backend_pid or connection.info.transaction_status!=TransactionStatus.INTRANS or len(rows)!=1:raise ValueError
   actor,company,role,pid,allowed=rows[0]
   if (str(actor)!=binding.user_id or str(company)!=binding.company_id or role!=expected_role
       or type(pid) is not int or pid!=backend_pid or allowed is not True):raise ValueError
   return FenceReceipt(binding.user_id,binding.company_id,role,pid,True)
  except Exception:
   raise SharedLedgerDenied('Manual authority unavailable') from None
