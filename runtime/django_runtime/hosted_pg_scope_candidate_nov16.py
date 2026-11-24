"""Read-only, structural ledger scope inspection; not a readiness gate.

Requires a dedicated, already tenant-bound psycopg connection. This checks a
small fixed table set only; policy expression semantics, all tables, trusted
tenant resolution, TLS and concurrent revocation are NOT verified. No caller
may turn this result alone into a green hosted readiness response.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from psycopg.pq import TransactionStatus


TABLES = frozenset({'documents', 'journal_entries', 'journal_lines', 'tenant_metadata'})


@dataclass(frozen=True)
class StructuralScopeEvidence:
    company_id: str
    tables_checked: frozenset[str]
    policy_semantics_verified: bool = False


def inspect_scope(raw, expected_company: str) -> StructuralScopeEvidence | None:
    """Return limited evidence from SQL, or None on any mismatch or failure.

    expected_company must come from a trusted server-side membership binding.
    The connection must be dedicated, autocommit and idle; this function
    starts and rolls back its own read-only transaction and never commits.
    """
    try:
        tenant = str(UUID(expected_company))
        if tenant != expected_company or raw.autocommit is not True:
            return None
        if raw.info.transaction_status != TransactionStatus.IDLE:
            return None
    except (ValueError, TypeError, AttributeError):
        return None

    evidence = None
    began = False
    try:
        raw.execute('BEGIN TRANSACTION READ ONLY')
        began = True
        context = raw.execute("SELECT current_user, ledger.current_company()::text, current_setting('transaction_read_only'), current_setting('row_security')").fetchone()
        if context != ('lajur_ledger_app', tenant, 'on', 'on'):
            return None
        risky = raw.execute('''WITH RECURSIVE reachable(oid) AS (
            SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user
            UNION SELECT m.roleid FROM pg_catalog.pg_auth_members m JOIN reachable r ON m.member=r.oid
        ) SELECT COUNT(*), COALESCE(bool_or(r.rolsuper OR r.rolbypassrls), true)
          FROM reachable x JOIN pg_catalog.pg_roles r ON r.oid=x.oid''').fetchone()
        if not risky or risky[0] < 1 or risky[1] is not False:
            return None
        rows = raw.execute('''SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
            pg_has_role(current_user, c.relowner, 'MEMBER'),
            (SELECT count(*) FROM pg_catalog.pg_policy p WHERE p.polrelid=c.oid),
            (SELECT count(*) FROM pg_catalog.pg_policy p WHERE p.polrelid=c.oid
               AND p.polname='company_scope' AND p.polcmd='*' AND p.polpermissive
               AND p.polqual IS NOT NULL AND p.polwithcheck IS NOT NULL
               AND p.polroles=ARRAY[(SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)]::oid[])
          FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='ledger' AND c.relname=ANY(%s)''', (list(TABLES),)).fetchall()
        if len(rows) != len(TABLES) or {r[0] for r in rows} != TABLES:
            return None
        if any(r[1:] != (True, True, False, 1, 1) for r in rows):
            return None
        metadata = raw.execute("SELECT value FROM ledger.tenant_metadata WHERE key='company_id'").fetchall()
        if metadata != [(tenant,)]:
            return None
        evidence = StructuralScopeEvidence(tenant, TABLES)
    except Exception:
        evidence = None
    finally:
        if began:
            try:
                raw.execute('ROLLBACK')
            except Exception:
                evidence = None
    return evidence
