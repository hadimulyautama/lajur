"""Server-owned identity-to-PostgreSQL-role resolver; no credential loading.

The configuration and membership verifier must be supplied by trusted startup
code. This module is not a source of authorization or database credentials.
"""
from dataclasses import dataclass,field
from types import MappingProxyType
from uuid import UUID
import re
from psycopg.pq import TransactionStatus

class ResolverDenied(Exception):
    pass


@dataclass(frozen=True,repr=False)
class ServerRole:
    role: str
    open_connection: object=field(repr=False)


def _id(value):
    try:
        return isinstance(value,str) and str(UUID(value)) == value
    except (TypeError,ValueError,AttributeError):
        return False


_CATALOG_QUERY = """SELECT session_user, current_user,
    lajur_private.current_company()::text, current_setting('search_path'),
    r.rolcanlogin,r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,r.rolreplication,
    EXISTS(SELECT 1 FROM pg_catalog.pg_auth_members m WHERE m.member=r.oid),
    current_setting('default_transaction_isolation'),
    (SELECT count(*) FROM pg_catalog.pg_namespace n
       WHERE n.nspname IN ('lajur_identity','lajur_ledger','lajur_private')),
    EXISTS(SELECT 1 FROM pg_catalog.pg_namespace n
       WHERE n.nspname IN ('lajur_identity','lajur_ledger','lajur_private')
         AND (pg_catalog.pg_has_role(current_user,n.nspowner,'MEMBER')
              OR pg_catalog.has_schema_privilege(current_user,n.oid,'CREATE')))
    FROM pg_catalog.pg_roles r WHERE r.rolname=current_user"""


def _check_connection(raw, role, company):
    if raw.autocommit is not True or raw.info.transaction_status != TransactionStatus.IDLE:
        raise ResolverDenied('Role binding unavailable')
    row=raw.execute(_CATALOG_QUERY).fetchone()
    expected=(role,role,company,'pg_catalog, lajur_ledger, pg_temp',True,
              False,False,False,False,False,False,'read committed',3,False)
    if tuple(row or ())!=expected:
        raise ResolverDenied('Role binding unavailable')


def make_server_role_resolver(entries, membership_active):
    """Copy explicit tuple bindings once; reject duplicates or unknown inputs.

    `entries` is an iterable of (user UUID, company UUID, ServerRole), assembled
    by trusted code only. The callable membership verifier must freshly confirm
    the tuple; it must not use client headers as authority. A verified role is
    opened twice: preflight then, independently, the adapter's real connection.
    """
    if not callable(membership_active):
        raise ResolverDenied('Role configuration unavailable')
    pinned={}
    try:
        for user,company,spec in entries:
            key=(user,company)
            if (not _id(user) or not _id(company) or key in pinned or not isinstance(spec,ServerRole)
                or not isinstance(spec.role,str) or not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}',spec.role)
                or not callable(spec.open_connection)):
                raise ValueError
            pinned[key]=spec
    except Exception:
        raise ResolverDenied('Role configuration unavailable') from None
    if not pinned:
        raise ResolverDenied('Role configuration unavailable')
    pinned=MappingProxyType(pinned)

    def authorized(user,company):
        try:
            if not _id(user) or not _id(company) or membership_active(user,company) is not True:
                raise ValueError
            spec=pinned.get((user,company))
            if spec is None: raise ValueError
            return spec
        except Exception:
            raise ResolverDenied('Role binding unavailable') from None

    def resolve(user,company):
        # BoundRole is only needed by the legacy ledger resolver, not by
        # ServerRole or the signed registry's narrow draft connection opener.
        from django_runtime.shared_ledger_service import BoundRole
        spec=authorized(user,company)
        def open_checked():
            raw=None
            try:
                if authorized(user,company) is not spec: raise ValueError
                raw=spec.open_connection()
                _check_connection(raw,spec.role,company)
                return raw
            except Exception:
                if raw is not None:
                    try: raw.close()
                    except Exception: pass
                raise ResolverDenied('Role binding unavailable') from None
        raw=open_checked()
        try: raw.close()
        except Exception: raise ResolverDenied('Role binding unavailable') from None
        return BoundRole(user,company,spec.role,True,open_checked)
    return resolve
