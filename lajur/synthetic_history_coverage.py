"""Fixture-only history coverage report. No database or posting operations."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .synthetic_xlsx_bridge import inspect_workbook


def coverage_report(
    raw: bytes, manifest: dict[str, Any], required_start: str, required_end: str
) -> dict[str, Any]:
    """Report supplied periods against an explicitly requested synthetic interval.

    Coverage means only that interval labels exist, not that the underlying source
    is complete. The workbook contract does not encode an opening adjustment link,
    so this report remains held even when supplied totals happen to match.
    """
    start, end = date.fromisoformat(required_start), date.fromisoformat(required_end)
    if start > end or start.isoformat() != required_start or end.isoformat() != required_end:
        raise ValueError("Rentang tanggal wajib valid dan berurutan.")
    inspected = inspect_workbook(raw, manifest)
    output: dict[str, Any] = {
        "status": "held",
        "posting_performed": False,
        "source_binding_verified": False,
        "history_completeness": "unknown",
        "required_start": required_start,
        "required_end": required_end,
        "periods": [],
        "missing_ranges": [],
        "blockers": [
            "source_authority_and_completeness_unverified",
            "opening_adjustment_relation_not_bound_to_workbook",
        ],
        "workbook_status": inspected["status"],
        "issues": inspected.get("issues", []),
    }
    if inspected["status"] != "matched_supplied":
        output["blockers"].append("workbook_controls_not_matched")
        return output
    periods = inspected["periods"]
    output["workbook_sha256"] = inspected["workbook_sha256"]
    output["periods"] = [
        {
            key: period[key]
            for key in ("period_id", "start", "end", "journal_count", "debit_minor", "credit_minor")
        }
        for period in periods
    ]
    cursor = start
    for period in sorted(periods, key=lambda item: item["start"]):
        first, last = date.fromisoformat(period["start"]), date.fromisoformat(period["end"])
        if last < start or first > end:
            continue
        if first > cursor:
            output["missing_ranges"].append(
                {"start": cursor.isoformat(), "end": min(first - timedelta(days=1), end).isoformat()}
            )
        cursor = max(cursor, last + timedelta(days=1))
        if cursor > end:
            break
    if cursor <= end:
        output["missing_ranges"].append({"start": cursor.isoformat(), "end": end.isoformat()})
    if output["missing_ranges"]:
        output["blockers"].append("required_period_gap")
    return output
