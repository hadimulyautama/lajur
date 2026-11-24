"""Draft-only disposable registry; no backup/restore proofs are accepted here."""
import os
from threading import Lock
from .disposable_receipt import verify

_lock=Lock()
_registry=None

def current_registry():
    global _registry
    with _lock:
        try:
            from manual_pilot_trusted_source import load_server_registry
            from standalone_target_registry import _validate as validate_target
            from verified_standalone import _validate
            import staff_disposable_anchor as anchor
            if _registry is None:
                candidate=load_server_registry()
                _validate(candidate);validate_target(candidate.target)
                verify(os.environ.get('LAJUR_DISPOSABLE_TARGET_RECEIPT_B64'),candidate)
                if candidate.target.ca_sha256!=anchor.CA_SHA256:raise ValueError
                _registry=candidate
            _validate(_registry);validate_target(_registry.target)
            verify(os.environ.get('LAJUR_DISPOSABLE_TARGET_RECEIPT_B64'),_registry)
            if _registry.target.ca_sha256!=anchor.CA_SHA256:raise ValueError
            from .disposable_marker import verify as verify_marker
            verify_marker(_registry)
            return _registry
        except Exception:raise RuntimeError('Disposable registry unavailable') from None
