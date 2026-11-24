"""Pure preflight of synthetic ledger observations; NOT an adapter or RLS enforcement.

Callers must obtain trustworthy metadata on the same connection in the future;
this module does not query PostgreSQL, validate SQL policies or allow startup.
Pooling is intentionally unsupported by this process-local prototype.
"""
from __future__ import annotations
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class TableObservation:
    rls_enabled: bool
    rls_forced: bool
    using_company: bool
    check_company: bool


@dataclass(frozen=True)
class LedgerObservation:
    backend_pid: int
    backend_start: str
    company_id: str
    role: str
    superuser: bool
    bypass_rls: bool
    owns_ledger_table: bool
    tables: dict[str, TableObservation]


class LedgerObservationGuard:
    """Fail closed for incomplete observations; only fresh non-pooled borrows.

    This checks assertions supplied by its caller, not their provenance. A real
    implementation must obtain authenticated metadata on the live connection.
    """
    def __init__(self, required_tables: frozenset[str]):
        if not required_tables or any(not table for table in required_tables):
            raise ValueError('Required ledger table set missing')
        self.required_tables = required_tables
        self._used: set[tuple[int, str]] = set()

    def _validate(self, company: str, observation: LedgerObservation) -> tuple[int, str]:
        try:
            company = str(UUID(company))
            bound = str(UUID(observation.company_id))
        except (ValueError, TypeError, AttributeError):
            raise ValueError('Company binding incomplete') from None
        if (observation.role != 'lajur_ledger_app' or observation.superuser is not False
                or observation.bypass_rls is not False or observation.owns_ledger_table is not False):
            raise ValueError('Ledger role observation incomplete')
        if company != bound or type(observation.backend_pid) is not int or observation.backend_pid <= 0 or not observation.backend_start:
            raise ValueError('Company binding incomplete')
        if set(observation.tables) != self.required_tables:
            raise ValueError('Ledger table observation incomplete')
        for item in observation.tables.values():
            if any(value is not True for value in (item.rls_enabled, item.rls_forced, item.using_company, item.check_company)):
                raise ValueError('Ledger policy observation incomplete')
        return (observation.backend_pid, observation.backend_start)

    def borrow(self, company: str, observation: LedgerObservation) -> 'ObservedLease':
        identity = self._validate(company, observation)
        if identity in self._used:
            raise ValueError('Pooled or repeated backend is unsupported')
        self._used.add(identity)
        return ObservedLease(self, str(UUID(company)), identity)


class ObservedLease:
    def __init__(self, guard: LedgerObservationGuard, company: str, identity: tuple[int, str]):
        self._guard, self._company, self._identity = guard, company, identity
        self._closed = False

    def before_transaction(self, observation: LedgerObservation) -> None:
        if self._closed:
            raise ValueError('Lease is closed')
        try:
            identity = self._guard._validate(self._company, observation)
            if identity != self._identity:
                raise ValueError('Backend identity changed')
        except Exception:
            self._closed = True
            raise

    def close(self) -> None:
        self._closed = True
