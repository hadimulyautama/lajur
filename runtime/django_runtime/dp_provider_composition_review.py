"""Unwired server-only DP provider; no production authority is installed.

Trusted bootstrap must supply concrete authority, registry, target attestor and
Flow client. An open transaction is checked, but the authority owner must prove
its implementation actually holds the correct row lock throughout the lease.
"""
from abc import ABC,abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass,field
from pathlib import Path
from types import MappingProxyType
import json,re
from uuid import UUID
from psycopg.pq import TransactionStatus
from flow_permission_transport import PermissionClient
from hosted_request_binding import RequestBinding,require_binding
from lajur import document_snapshots
from lajur.authority_fence import AuthorityFence
from lajur.security import AccessDenied
from lajur.shared_ledger_scoped import open_shared_ledger
from server_role_resolver import ServerRole,make_server_role_resolver
from .console_mapping_repository import MappingRepository
from .dp_get_readonly_review import DPGetPermit
from .dp_provider_validation_review import ValidatedDPPlan,validate_current_binding
from .dp_readonly_route import DPReadOnlyProvider
from .dp_snapshot_review import TrustedProfileEvidence

_ROLE=re.compile(r'[a-z][a-z0-9_]{0,62}\Z')

def _uuid(x):
    try:return type(x) is str and str(UUID(x))==x
    except (ValueError,TypeError,AttributeError):return False

@dataclass(frozen=True,repr=False)
class ProfileLease:
    actor_id: str=field(repr=False)
    company_id: str=field(repr=False)
    identity_role: str=field(repr=False)
    connection: object=field(repr=False)
    evidence: TrustedProfileEvidence=field(repr=False)

class ProfileAuthority(ABC):
    @abstractmethod
    def acquire(self,binding):
        """Context yields ProfileLease while authority-owned row lock is held."""

@contextmanager
def _nonsuppressing(context):
    # A provider must not turn a renderer/guard exception into success.
    failure=None
    with context as value:
        try:yield value
        except BaseException as exc:
            failure=exc
            raise
    if failure is not None:raise failure

class TargetAttestor(ABC):
    @abstractmethod
    def verify_pair(self,identity_raw,reader_raw,target_ref):
        """Verify both actual connections against one server-approved target.

        A database name, peer-provided value or copied marker alone is not an
        authoritative production attestation. No implementation is supplied.
        """

@dataclass(frozen=True,repr=False)
class ReaderEntry:
    credential_ref: str=field(repr=False)
    target_ref: str=field(repr=False)
    role: str=field(repr=False)
    open_connection: object=field(repr=False)

class ReaderRegistry:
    """Explicit server-built UUID handle registry; no writer or DSN interface."""
    def __init__(self,entries):
        if type(entries) is not tuple or not entries:raise ValueError('Registry unavailable')
        values={}
        for x in entries:
            if (type(x) is not ReaderEntry or not _uuid(x.credential_ref) or not _uuid(x.target_ref)
                or type(x.role) is not str or not _ROLE.fullmatch(x.role) or x.role.startswith('pg_')
                or not callable(x.open_connection) or x.credential_ref in values):raise ValueError('Registry unavailable')
            values[x.credential_ref]=x
        self._entries=MappingProxyType(values)
    def resolve(self,binding):
        try:
            x=self._entries[binding.reader_credential_ref]
            if x.role!=binding.reader_role or x.target_ref!=binding.target_ref:raise ValueError()
            return ServerRole(x.role,x.open_connection)
        except Exception:raise AccessDenied('Akses perusahaan tidak tersedia.') from None

# These are metadata-only checks against the actual dedicated PG connection.
_WRITE_SQL="""SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_ledger' AND c.relkind IN ('r','p','v','m','f')
 AND (pg_catalog.has_any_column_privilege(current_user,c.oid,'INSERT') OR pg_catalog.has_any_column_privilege(current_user,c.oid,'UPDATE')
 OR pg_catalog.has_table_privilege(current_user,c.oid,'DELETE') OR pg_catalog.has_table_privilege(current_user,c.oid,'TRUNCATE'))"""
_SEQUENCE_SQL="""SELECT count(*) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname='lajur_ledger' AND c.relkind='S' AND (pg_catalog.has_sequence_privilege(current_user,c.oid,'USAGE') OR pg_catalog.has_sequence_privilege(current_user,c.oid,'UPDATE'))"""
_ROUTINE_SQL="""SELECT count(*) FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur_ledger' AND pg_catalog.has_function_privilege(current_user,p.oid,'EXECUTE')"""
_IDENTITY_SQL="""SELECT session_user,current_user,pg_catalog.pg_backend_pid(),pg_catalog.txid_current(),
 r.rolcanlogin,r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,r.rolreplication,
 EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid)
 FROM pg_catalog.pg_roles r WHERE r.rolname=current_user"""


def _identity_stamp(lease,approved_roles):
    if (type(lease) is not ProfileLease or type(lease.identity_role) is not str
        or lease.identity_role not in approved_roles or not _uuid(lease.actor_id) or not _uuid(lease.company_id)
        or type(lease.evidence) is not TrustedProfileEvidence or lease.evidence.company_id!=lease.company_id):raise ValueError()
    raw=lease.connection
    if raw.info.transaction_status != TransactionStatus.INTRANS:raise ValueError()
    row=raw.execute(_IDENTITY_SQL).fetchone()
    if (not row or len(row)!=11 or tuple(row[:2])!=(lease.identity_role,lease.identity_role)
        or tuple(row[4:])!=(True,False,False,False,False,False,False)
        or row[2]!=raw.info.backend_pid):raise ValueError()
    return (row[2],row[3])


def _projection(conn,company):
    """Compare actual ledger projection in a short read-only snapshot."""
    raw=conn._connection
    if conn.in_transaction:raise ValueError()
    conn._verify_binding();started=False
    try:
        raw.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');started=True
        if raw.execute("SELECT current_setting('transaction_read_only')").fetchone()!=('on',):raise ValueError()
        row=conn.execute('SELECT p.revision,p.version_sha256,v.profile_json FROM ledger_company_profile_projection p JOIN ledger_company_profile_versions v ON v.payload_sha256=p.version_sha256 WHERE p.singleton=1').fetchone()
        if row is None:raise ValueError()
        revision,digest,encoded=row;profile=json.loads(encoded)
        if type(profile) is not dict:raise ValueError()
        _,actual=document_snapshots._encoded(profile)
        if actual!=digest or profile.get('company_id')!=company or profile.get('revision')!=revision:raise ValueError()
        return TrustedProfileEvidence(company,revision,digest)
    finally:
        if started:raw.execute('ROLLBACK')

class DPServerProvider(DPReadOnlyProvider):
    """Context composition candidate; it is never installed by this module."""
    def __init__(self,*,plan,repository,flow_client,profiles,identity_roles,readers,target_attestor,storage_root,specs,fence):
        if (type(plan) is not ValidatedDPPlan or type(repository) is not MappingRepository
            or not isinstance(flow_client,PermissionClient) or not isinstance(profiles,ProfileAuthority)
            or type(identity_roles) is not frozenset or not identity_roles
            or any(type(x) is not str or not _ROLE.fullmatch(x) or x.startswith('pg_') for x in identity_roles)
            or type(readers) is not ReaderRegistry or not isinstance(target_attestor,TargetAttestor)
            or not isinstance(storage_root,Path) or not storage_root.is_absolute() or type(specs) is not dict
            or not isinstance(fence,AuthorityFence)):raise ValueError('Provider unavailable')
        self._plan=plan;self._repo=repository;self._flow=flow_client;self._profiles=profiles
        self._identity_roles=identity_roles;self._readers=readers;self._target=target_attestor
        self._root=storage_root;self._specs=specs;self._fence=fence

    def _fresh(self,binding):
        local=self._repo.snapshot(binding.company_id,binding.user_id)
        if local is None:raise ValueError()
        grant=self._repo.entitlement(binding.company_id,binding.user_id,self._flow.sync_reader())
        if grant is None or self._repo.snapshot(binding.company_id,binding.user_id)!=local:raise ValueError()
        return local,grant

    @contextmanager
    def open_scoped(self,permit):
        conn=None
        try:
            if type(permit) is not DPGetPermit:raise ValueError()
            binding=RequestBinding(permit.actor_id,permit.company_id)
            if require_binding(binding.company_id)!=binding:raise ValueError()
            local,grant=self._fresh(binding)
            with _nonsuppressing(self._profiles.acquire(binding)) as lease:
                if (type(lease) is not ProfileLease or (lease.actor_id,lease.company_id)!=(binding.user_id,binding.company_id)):raise ValueError()
                stamp=_identity_stamp(lease,self._identity_roles)
                # Lookup is purely from the sealed plan; validation before yield
                # rechecks actual local/grant/profile against the same tuple.
                configured=self._plan._bindings.get((binding.user_id,binding.company_id))
                if configured is None:raise ValueError()
                spec=self._readers.resolve(configured)
                resolver=make_server_role_resolver(((binding.user_id,binding.company_id,spec),),self._repo.membership_active)
                bound=resolver(binding.user_id,binding.company_id)
                conn=open_shared_ledger(binding.company_id,bound.role,bound.open_dedicated,self._root,self._specs,fence=self._fence)
                raw=conn._connection
                if self._target.verify_pair(lease.connection,raw,configured.target_ref) is not True:raise ValueError()
                for query in (_WRITE_SQL,_SEQUENCE_SQL,_ROUTINE_SQL):
                    if raw.execute(query).fetchone()!=(0,):raise ValueError()
                projected=_projection(conn,binding.company_id)
                validate_current_binding(self._plan,binding,local,grant,lease.evidence,projected)
                if _identity_stamp(lease,self._identity_roles)!=stamp:raise ValueError()
                try:
                    yield conn,lease.evidence
                    # Re-evaluate after renderer; no result is released if the
                    # transaction ended or access was already revoked.
                    if _identity_stamp(lease,self._identity_roles)!=stamp:raise ValueError()
                    if self._target.verify_pair(lease.connection,raw,configured.target_ref) is not True:raise ValueError()
                    current,current_grant=self._fresh(binding)
                    if current!=local:raise ValueError()
                    validate_current_binding(self._plan,binding,current,current_grant,lease.evidence,projected)
                finally:
                    if conn is not None:conn.close();conn=None
        except Exception:
            raise AccessDenied('Formulir belum tersedia.') from None
        finally:
            if conn is not None:
                try:conn.close()
                except Exception:pass
