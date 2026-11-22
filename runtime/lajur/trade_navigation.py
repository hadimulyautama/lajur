"""Safe, local-only list context for trade document navigation."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import history

FILTERS = frozenset(
    {
        "q",
        "start",
        "end",
        "contact_id",
        "product_id",
        "warehouse_id",
        "amount_min",
        "amount_max",
        "due_start",
        "due_end",
        "status",
        "tag_id",
        "sales",
        "region",
        "paid_status",
        "paid_start",
        "paid_end",
        "page",
        "per_page",
    }
)


def list_context(
    conn: Any, params: dict[str, str], side: str, kind: str, *, prefixed: bool
) -> dict[str, str]:
    """Carry only validated trade-list filters, never an arbitrary destination."""
    from .master_workflows import validate_trade_filters

    values = {
        key: params[name]
        for key in sorted(FILTERS)
        if (name := ("ctx_" + key if prefixed else key)) in params
        and isinstance(params[name], str)
        and len(params[name]) <= 300
    }
    try:
        history.pagination(values)
        # Share the list's bounded validation without scanning trade records.
        validate_trade_filters(conn, {**values, "side": side, "kind": kind})
    except (ac.ValidationError, ValueError, TypeError):
        return {}
    return values


def detail_query(context: dict[str, str]) -> str:
    return "?" + urlencode({"ctx_" + key: value for key, value in context.items()}) if context else ""


def list_url(side: str, kind: str, context: dict[str, str]) -> str:
    return "/trade?" + urlencode({"side": side, "kind": kind, **context})
