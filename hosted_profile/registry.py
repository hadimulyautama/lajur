"""Read the release-pinned registry once and revalidate it on each use."""
from threading import Lock

_lock = Lock()
_registry = None


def current_registry():
    from django.conf import settings
    if getattr(settings,'LAJUR_DISPOSABLE_PROFILE',False) is True:
        from .disposable_registry import current_registry as disposable_registry
        return disposable_registry()
    global _registry
    with _lock:
        try:
            from manual_pilot_trusted_source import load_server_registry
            from pilot_registry_installation import verify_operational_proofs
            from standalone_target_registry import _validate as validate_target
            from verified_standalone import _validate
            if _registry is None:
                candidate = load_server_registry()
                _validate(candidate)
                validate_target(candidate.target)
                if verify_operational_proofs(candidate) is not True:
                    raise ValueError
                _registry = candidate
            _validate(_registry)
            validate_target(_registry.target)
            if verify_operational_proofs(_registry) is not True:
                raise ValueError
            return _registry
        except Exception:
            raise RuntimeError('Hosted registry unavailable') from None
