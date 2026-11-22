"""Server-owned component composition. No request or environment supplies code."""
from threading import Lock
from lajur.security import AccessDenied

_lock=Lock()
_installed=False
_provider=None
_ledger=None


def configure(provider, ledger):
    """Install reviewed callables once. Hosted entrypoint remains hard-closed."""
    global _installed,_provider,_ledger
    with _lock:
        if _installed or not callable(provider) or not callable(ledger):
            raise AccessDenied('Komponen layanan tidak tersedia.')
        _provider,_ledger=provider,ledger
        _installed=True


def entitlement(company_id,user_id):
    try:
        if not _installed: return None
        return _provider(company_id,user_id)
    except Exception:
        return None


def open_bound(company):
    if not _installed: raise AccessDenied('Penyimpanan tidak tersedia.')
    try:
        from hosted_request_binding import require_binding
        require_binding(company.id)
        connection=_ledger(company)
        if connection is None: raise ValueError('missing connection')
        return connection
    except Exception as exc:
        raise AccessDenied('Penyimpanan tidak tersedia.') from exc
