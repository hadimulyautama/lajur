"""Server-composed request context for the isolated manual pilot only.

No HTTP field, cookie or WSGI environment value creates this context. The
caller must have verified native membership and opened the bound transaction.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from types import MappingProxyType
from .security import AccessDenied

@dataclass(frozen=True,repr=False)
class _State:
 connection: object
 user_id: str
 company_id: str
 actor: object
 csrf: str

_current=ContextVar('standalone_manual_bridge',default=None)

@contextmanager
def server_scope(connection,actor,company_id,csrf):
 from hosted_request_binding import require_binding
 from .shared_ledger_scoped import AuthorityFencedConnection
 from django_runtime.standalone_manual_fence_review import StandaloneManualFence
 if (_current.get() is not None or type(connection) is not AuthorityFencedConnection
     or type(connection._authority_fence) is not StandaloneManualFence
     or not connection.in_transaction or type(actor) is not dict or set(actor)!={'id','email','name','role','active'}
     or actor['role'] not in ('owner','accountant') or actor['active']!=1
     or not isinstance(csrf,str) or not csrf):raise AccessDenied('Akses perusahaan tidak tersedia.')
 binding=require_binding(company_id)
 if (binding.user_id,binding.company_id)!=(actor['id'],company_id) or connection.company_id!=company_id:
  raise AccessDenied('Akses perusahaan tidak tersedia.')
 connection._verify_binding()
 state=_State(connection,actor['id'],company_id,MappingProxyType(actor.copy()),csrf)
 token=_current.set(state)
 try:yield
 finally:_current.reset(token)

def current(connection):
 state=_current.get()
 if state is None:return None
 from hosted_request_binding import require_binding
 if state.connection is not connection or not connection.in_transaction:
  raise AccessDenied('Akses perusahaan tidak tersedia.')
 binding=require_binding(state.company_id)
 if (binding.user_id,binding.company_id)!=(state.user_id,state.company_id):
  raise AccessDenied('Akses perusahaan tidak tersedia.')
 connection._verify_binding()
 return {'user_id':state.user_id,'csrf':state.csrf},state.actor
