"""Facts observed at successful commit; never reconstruct a pre-capture timeline.

A report's financial period and an observation's UTC recording time are separate.
Prior plan revisions still compare against current data on the existing route;
these records preserve the plan/actual/PO facts as they were actually observed.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from typing import Any

from . import accounting as ac
from . import budgets, document_snapshots, history
from .db import now, uid

MARKS = (
    "budget_versions",
    "trade_documents",
    "trade_lines",
    "trade_revisions",
    "trade_line_links",
    "journal_entries",
    "journal_lines",
)


def before(conn: sqlite3.Connection) -> tuple[int, ...] | None:
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='budget_observations'"
    ).fetchone():
        return None
    # Fixed schema-only identifiers; user data never selects a table/expression.
    query = "SELECT (SELECT COALESCE(MAX(rowid),0) FROM budget_versions),(SELECT COALESCE(MAX(rowid),0) FROM trade_documents),(SELECT COALESCE(MAX(rowid),0) FROM trade_lines),(SELECT COALESCE(MAX(rowid),0) FROM trade_revisions),(SELECT COALESCE(MAX(rowid),0) FROM trade_line_links),(SELECT COALESCE(MAX(rowid),0) FROM journal_entries),(SELECT COALESCE(MAX(rowid),0) FROM journal_lines)"
    return tuple(conn.execute(query).fetchone())


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def capture(conn: sqlite3.Connection, prior: tuple[int, ...] | None) -> None:
    if prior is None or prior == (marks := before(conn)):
        return
    if not conn.in_transaction:
        raise ac.ValidationError("Histori anggaran wajib atomik dengan transaksi sumber.")
    # Call only AFTER both root guards; no transaction wrapper/recursive capture.
    for row in conn.execute("SELECT DISTINCT period FROM budget_versions ORDER BY period"):
        period = row[0]
        report = budgets.report(conn, period)
        assert report["version"] is not None
        snapshot = {
            "report": report,
            "commitments": [
                line
                for line in budgets.commitment_details(conn, report["start"], report["end"])
                if line["account_id"] in {item["id"] for item in report["lines"] if item["kind"] == "expense"}
            ],
            "company": document_snapshots.current_company(conn),
            "capture_policy": "observed_at_successful_commit_v1",
        }
        encoded = _json(snapshot)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        previous = conn.execute(
            "SELECT id,sequence,snapshot_sha256 FROM budget_observations WHERE period=? ORDER BY sequence DESC LIMIT 1",
            (period,),
        ).fetchone()
        if previous and previous["snapshot_sha256"] == digest:
            continue
        conn.execute(
            "INSERT INTO budget_observations VALUES(?,?,?,?,?,?,?,?,?)",
            (
                uid(),
                period,
                report["version"]["id"],
                previous["sequence"] + 1 if previous else 1,
                now(),
                previous["id"] if previous else None,
                encoded,
                digest,
                _json(dict(zip(MARKS, marks or (), strict=True))),
            ),
        )


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM budget_observations WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Observasi anggaran tidak ditemukan pada perusahaan aktif.")
    item = dict(row)
    if hashlib.sha256(item["snapshot_json"].encode()).hexdigest() != item["snapshot_sha256"]:
        raise ac.ValidationError("Snapshot histori anggaran gagal validasi hash.")
    item["snapshot"] = json.loads(item["snapshot_json"])
    return item


def records(conn: sqlite3.Connection, period: str, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    budgets.period_dates(period)
    # Stable sequence distinguishes multiple commits in the same recorded second.
    where, values = history._criteria(params, "snapshot_json", "substr(recorded_at,1,10)")
    query = "SELECT id FROM budget_observations WHERE period=? AND " + where + " ORDER BY sequence DESC"  # noqa: S608 — validated structural helper, bound values.
    for row in conn.execute(query, [period, *values]):
        yield get(conn, row[0])
