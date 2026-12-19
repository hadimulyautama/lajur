"""QA-only request/fetch adapter for the existing observer149; never installed in app."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from pathlib import Path
import time
from unittest.mock import patch
from observer import Observer, Cursor, sample_owned, cpu_delta

CURRENT = ContextVar("qa214_request_observer", default=None)

def report_unavailable():
    return {"lease_wait": {"status": "UNAVAILABLE", "reason": "No approved lease caller seam; no auth or pool introspection."},
            "postgresql_cpu": {"status": "UNAVAILABLE", "reason": "No attested owned PID manifest supplied."}}

class ObservedApp:
    def __init__(self, app, trace_get, observer_factory=Observer):
        self.app, self.trace_get, self.observer_factory = app, trace_get, observer_factory

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        observer = self.observer_factory()
        marker = CURRENT.set(observer)
        root = None
        try:
            with observer.span("request") as root:
                return await self.app(scope, receive, send)
        finally:
            CURRENT.reset(marker)
            trace = self.trace_get()
            if trace is not None and root is not None:
                trace["qa214"] = {**observer.report(root), **report_unavailable()}

@contextmanager
def fetch_adapter(native_pages, *, owned_root, expected_sha256):
    """Explicit exact QA-module binding; changes only the QA connection wrapper.

    No app/auth imports; no query, timeout, role or connection parameter changes.
    No code-object/profile hooks and no inspection of identity-pool internals.
    """
    root = Path(owned_root).resolve(strict=True)
    path = Path(native_pages.__file__).resolve(strict=True)
    if path != root / "rebuild/qa/perf119/native_pages.py":
        raise ValueError("Not the exact owned QA module path")
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("QA source mismatch")
    original = native_pages.Connection.execute
    def execute(connection, *args, **kwargs):
        observer = CURRENT.get()
        if observer is None:
            return original(connection, *args, **kwargs)
        with observer.span("sql.execute"):
            result = original(connection, *args, **kwargs)
        return Cursor(result, observer)
    with patch.object(native_pages.Connection, "execute", execute):
        yield

@contextmanager
def phase_cpu(*, owned_manifest=()):
    """Only caller-attested owned PIDs; unavailable is never a zero CPU claim."""
    manifest = tuple(owned_manifest)
    for entry in manifest:
        if entry["role"] not in {"python", "postgresql", "synthetic_child"}:
            raise ValueError("Unsupported owned process role")
    started = time.process_time_ns()
    before = sample_owned(manifest) if manifest else None
    result = {}
    try:
        yield result
    finally:
        result["python_and_colocated_client_cpu_ns"] = time.process_time_ns() - started
        if before is None:
            result["owned_process_cpu"] = {"status": "UNAVAILABLE", "reason": "No attested owned PID manifest supplied."}
        else:
            measured = cpu_delta(before, sample_owned(manifest))
            result["owned_process_cpu"] = {"status": "PARTIAL" if measured["incomplete"] else "MEASURED", **measured}
        result["note"] = "Phase CPU is separate from wall spans; Python includes colocated QA client. Not PostgreSQL CPU unless owned backend coverage is established."


def timed_callable(function, kind):
    """Time only an explicitly selected metadata helper; no argument inspection."""
    from functools import wraps
    @wraps(function)
    def wrapped(*args, **kwargs):
        observer = CURRENT.get()
        if observer is None:
            return function(*args, **kwargs)
        with observer.span(kind):
            return function(*args, **kwargs)
    for name in ("cache_info", "cache_clear", "cache_parameters"):
        if hasattr(function, name):
            setattr(wrapped, name, getattr(function, name))
    return wrapped
