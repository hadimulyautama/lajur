"""Request-local UI capability hints; server mutation authorization remains authoritative."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any
from urllib.parse import parse_qs, urlsplit

Authority = Callable[[str, dict[str, str], dict[str, Any]], bool]
_authority: ContextVar[Authority | None] = ContextVar("lajur_ui_authority", default=None)
_read_authority: ContextVar[Authority | None] = ContextVar("lajur_ui_read_authority", default=None)


@contextmanager
def write_scope(authority: Authority | None) -> Iterator[None]:
    token = _authority.set(authority)
    try:
        yield
    finally:
        _authority.reset(token)


@contextmanager
def read_scope(authority: Authority | None) -> Iterator[None]:
    token = _read_authority.set(authority)
    try:
        yield
    finally:
        _read_authority.reset(token)


def _allowed(target: str, values: dict[str, Any] | None, authority: Authority | None) -> bool:
    """Only local action URLs; never infer authority from base role or payload."""
    try:
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or not parsed.path.startswith("/"):
            return False
        multi = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=30)
    except ValueError:
        return False
    if any(len(items) != 1 for items in multi.values()) or any(
        k in multi for k in {"company_id", "tenant_id", "db_path", "database"}
    ):
        return False
    if authority is None:
        # Local legacy entrypoint retains its existing base-role checks. This
        # function is presentation only, never a substitute for require_role.
        return True
    return bool(authority(parsed.path, {k: v[0] for k, v in multi.items()}, values or {}))


def can_write(target: str, values: dict[str, Any] | None = None) -> bool:
    return _allowed(target, values, _authority.get())


def can_read(target: str) -> bool:
    return _allowed(target, None, _read_authority.get())
