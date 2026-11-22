"""Candidate draft-only authority on the same real PG transaction."""
from psycopg.pq import TransactionStatus
from hosted_request_binding import RequestBinding

_STATE='SELECT session_user,current_user,pg_catalog.pg_current_xact_id()::text,pg_catalog.pg_backend_pid()'
_FENCE='SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_draft_authority()'


def acquire_draft(connection,binding,role):
    try:
        if type(binding) is not RequestBinding or not isinstance(role,str) or not role:
            raise ValueError
        if connection.info.transaction_status!=TransactionStatus.INTRANS:
            raise ValueError
        before=connection.execute(_STATE).fetchone()
        if (not isinstance(before,tuple) or len(before)!=4 or before[:2]!=(role,role)
            or not isinstance(before[2],str) or not before[2].isdigit()
            or type(before[3]) is not int or before[3]<=0 or before[3]!=connection.info.backend_pid):
            raise ValueError
        rows=connection.execute(_FENCE).fetchall()
        after=connection.execute(_STATE).fetchone()
        if before!=after or len(rows)!=1 or connection.info.transaction_status!=TransactionStatus.INTRANS:
            raise ValueError
        actor,company,actual_role,pid,allowed=rows[0]
        if (str(actor)!=binding.user_id or str(company)!=binding.company_id or actual_role!=role
            or type(pid) is not int or pid!=before[3] or allowed is not True):
            raise ValueError
    except Exception:
        raise ValueError('Draft authority unavailable') from None
