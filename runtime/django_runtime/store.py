"""Server-bound storage only. No SQLite or legacy PostgreSQL fallback."""
from .runtime_services import open_bound

def open_ledger(company):
    return open_bound(company)
