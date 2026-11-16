"""Read-only synthetic workbook comparison. Not a migration or an upload API."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from .fixed_assets import asset_summary
from .synthetic_xlsx_bridge import BridgeError, _inspect


def _minor(value: str) -> int:
    return int(Decimal(value) * 100)


def compare_workbook(
    conn: Any, raw: bytes, manifest: dict[str, Any], mapping: dict[str, dict[str, str]]
) -> dict[str, Any]:
    """Compare verified fixture bytes, only on a caller-owned PG read-only transaction.

    Account, journal and asset IDs must all be explicit and one-to-one; do not
    infer tenant selection here. The caller must supply its authorized company
    connection and start REPEATABLE READ READ ONLY before calling.
    """
    if (
        not conn.in_transaction
        or conn._connection.execute("SHOW transaction_read_only").fetchone()[0] != "on"
        or conn._connection.execute("SHOW transaction_isolation").fetchone()[0]
        not in ("repeatable read", "serializable")
    ):
        raise ValueError("Transaksi PostgreSQL REPEATABLE READ READ ONLY wajib aktif.")
    report: dict[str, Any] = {
        "status": "incomplete",
        "issues": [],
        "posting_performed": False,
        "history_completeness": "unknown",
        "source_binding_verified": False,
    }
    try:
        inspected = _inspect(raw, manifest, include_fixture=True)
    except BridgeError as exc:
        report["issues"].append({"code": exc.code, "message": str(exc)})
        return report
    fixture = inspected.pop("_fixture")
    report["workbook_sha256"] = inspected["workbook_sha256"]
    if inspected["status"] != "matched_supplied":
        report["issues"].append({"code": "workbook_controls_not_matched", "status": inspected["status"]})
        return report
    if (
        not fixture["periods"]
        or not fixture["journals"]
        or not fixture["asset_evidence"]["assets"]
        or not fixture["asset_evidence"]["comparisons"]
    ):
        report["issues"].append({"code": "required_evidence_incomplete"})
        return report
    if {x["source_id"] for x in fixture["asset_evidence"]["assets"]} != {
        x["asset_id"] for x in fixture["asset_evidence"]["comparisons"]
    }:
        report["issues"].append({"code": "asset_comparisons_incomplete"})
        return report
    if set(mapping) != {"accounts", "journals", "assets"}:
        report["issues"].append({"code": "mapping_sections_missing"})
        return report
    needed = {
        "accounts": {x["account"] for x in fixture["opening"]}
        | {line["account"] for j in fixture["journals"] for line in j["lines"]},
        "journals": {x["source_id"] for x in fixture["journals"]},
        "assets": {x["source_id"] for x in fixture["asset_evidence"]["assets"]},
    }
    for section in needed:
        values = mapping[section]
        if (
            not isinstance(values, dict)
            or set(values) != needed[section]
            or not all(isinstance(v, str) and v for v in values.values())
            or len(set(values.values())) != len(values)
        ):
            report["issues"].append({"code": "mapping_incomplete_or_ambiguous", "section": section})
    if report["issues"]:
        return report
    balances = conn.execute(
        "SELECT l.account_id,SUM(l.debit_minor-l.credit_minor) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND e.effective_date<=? GROUP BY l.account_id HAVING SUM(l.debit_minor-l.credit_minor)<>0",
        (fixture["opening_date"],),
    )
    if any(row[0] not in mapping["accounts"].values() for row in balances):
        report["issues"].append({"code": "opening_accounts_incomplete"})
    for kind, table in [("accounts", "accounts"), ("journals", "journal_entries"), ("assets", "assets")]:
        for source, local in mapping[kind].items():
            if not conn.execute(f"SELECT id FROM {table} WHERE id=?", (local,)).fetchone():  # noqa: S608 -- fixed table names
                report["issues"].append(
                    {"code": "mapped_record_missing", "section": kind, "source_id": source}
                )
    if report["issues"]:
        return report
    for row in fixture["opening"]:
        amount = int(
            conn.execute(
                "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND e.effective_date<=? AND l.account_id=?",
                (fixture["opening_date"], mapping["accounts"][row["account"]]),
            ).fetchone()[0]
        )
        if amount != _minor(row["debit_minus_credit"]):
            report["issues"].append(
                {
                    "code": "opening_balance_mismatch",
                    "account": row["account"],
                    "expected_minor": _minor(row["debit_minus_credit"]),
                    "actual_minor": amount,
                }
            )
    # Strictly require the supplied journal set to cover every posted entry in
    # its stated periods; no assumption that a missing entry is zero.
    for period in fixture["periods"]:
        local_ids = {
            r[0]
            for r in conn.execute(
                "SELECT id FROM journal_entries WHERE state='posted' AND effective_date>=? AND effective_date<=?",
                (period["start"], period["end"]),
            )
        }
        expected_ids = {
            mapping["journals"][j["source_id"]]
            for j in fixture["journals"]
            if period["start"] <= j["date"] <= period["end"] and j.get("scope") != "pre_opening_evidence"
        }
        if local_ids != expected_ids:
            report["issues"].append({"code": "journal_coverage_incomplete", "period_id": period["source_id"]})
    for j in fixture["journals"]:
        local = mapping["journals"][j["source_id"]]
        entry = conn.execute(
            "SELECT effective_date,state FROM journal_entries WHERE id=?", (local,)
        ).fetchone()
        actual: Any = Counter(
            (r[0], int(r[1]), int(r[2]))
            for r in conn.execute(
                "SELECT account_id,debit_minor,credit_minor FROM journal_lines WHERE entry_id=?", (local,)
            )
        )
        expected = Counter(
            (mapping["accounts"][x["account"]], _minor(x["debit"]), _minor(x["credit"])) for x in j["lines"]
        )
        if entry[0] != j["date"] or entry[1] != "posted" or actual != expected:
            report["issues"].append({"code": "journal_mismatch", "journal_id": j["source_id"]})
    for period in inspected["periods"]:
        for account in period["accounts"]:
            local = mapping["accounts"][account["account"]]
            actual = int(
                conn.execute(
                    "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND e.effective_date<=? AND l.account_id=?",
                    (period["end"], local),
                ).fetchone()[0]
            )
            if actual != account["actual_minor"]:
                report["issues"].append(
                    {
                        "code": "account_balance_mismatch",
                        "period_id": period["period_id"],
                        "account": account["account"],
                        "expected_minor": account["actual_minor"],
                        "actual_minor": actual,
                    }
                )
    last_cutoff = max(x["date"] for x in fixture["asset_evidence"]["comparisons"])
    registered = {
        r[0] for r in conn.execute("SELECT id FROM assets WHERE acquisition_date<=?", (last_cutoff,))
    }
    if registered != set(mapping["assets"].values()):
        report["issues"].append({"code": "asset_register_coverage_incomplete"})
    for comparison in inspected["asset_evidence"]["comparisons"]:
        local = mapping["assets"][comparison["asset_id"]]
        events = list(
            conn.execute(
                "SELECT effective_date,event_type,amount_minor,document_id FROM asset_events WHERE asset_id=?",
                (local,),
            )
        )
        corrections = list(
            conn.execute("SELECT effective_date FROM asset_corrections WHERE asset_id=?", (local,))
        )
        if not conn.execute("SELECT asset_id FROM asset_profiles WHERE asset_id=?", (local,)).fetchone():
            report["issues"].append({"code": "asset_profile_incomplete", "asset_id": comparison["asset_id"]})
            continue
        summary = asset_summary(conn, local)
        if (
            summary["status"] != "active"
            or summary["prior_accumulated_minor"] != 0
            or corrections
            or sum(1 for e in events if e[1] == "acquisition") != 1
            or any(e[1] not in ("acquisition", "depreciation") or e[2] <= 0 or not e[3] for e in events)
            or summary["acquisition_date"] > comparison["date"]
            or any(
                e[1] == "acquisition"
                and (e[0] != summary["acquisition_date"] or e[2] != summary["original_cost_minor"])
                for e in events
            )
        ):
            report["issues"].append(
                {
                    "code": "asset_historical_evidence_incomplete",
                    "asset_id": comparison["asset_id"],
                    "date": comparison["date"],
                }
            )
            continue
        # Link every event (including future events) to exactly one posted,
        # non-reversed journal. Neither event replay nor depreciation calculation.
        source_events = [
            x for x in fixture["asset_evidence"]["events"] if x["asset_id"] == comparison["asset_id"]
        ]
        local_linked = {}
        bad_link = False
        for date, kind, amount, doc in events:
            entries = list(
                conn.execute(
                    "SELECT id,effective_date,reversal_of FROM journal_entries WHERE document_id=? AND state='posted'",
                    (doc,),
                )
            )
            if len(entries) != 1 or entries[0][1] != date or entries[0][2] is not None:
                bad_link = True
                break
            journal = entries[0][0]
            if conn.execute(
                "SELECT 1 FROM journal_entries WHERE reversal_of=? AND state='posted'", (journal,)
            ).fetchone():
                bad_link = True
                break
            local_linked[journal] = (date, kind, int(amount))
        source_linked = {mapping["journals"].get(x["journal_id"]): x for x in source_events}
        if (
            bad_link
            or len(local_linked) != len(events)
            or None in source_linked
            or len(source_linked) != len(source_events)
            or set(source_linked) != set(local_linked)
        ):
            report["issues"].append(
                {"code": "asset_event_link_incomplete", "asset_id": comparison["asset_id"]}
            )
            continue
        for journal, source in source_linked.items():
            date, kind, amount = local_linked[journal]
            expected_amount = _minor(
                source["gross_delta"] if kind == "acquisition" else source["accumulated_delta"]
            )
            if source["kind"] != kind or source["date"] != date or expected_amount != amount:
                report["issues"].append(
                    {
                        "code": "asset_event_mismatch",
                        "asset_id": comparison["asset_id"],
                        "event_id": source["source_id"],
                    }
                )
        gross = sum(int(e[2]) for e in events if e[1] == "acquisition" and e[0] <= comparison["date"])
        accumulated = sum(int(e[2]) for e in events if e[1] == "depreciation" and e[0] <= comparison["date"])
        actual = {"gross_minor": gross, "accumulated_minor": accumulated, "net_minor": gross - accumulated}
        if actual != comparison["recorded_events"]:
            report["issues"].append(
                {
                    "code": "asset_register_mismatch",
                    "asset_id": comparison["asset_id"],
                    "date": comparison["date"],
                    "expected": comparison["recorded_events"],
                    "actual": actual,
                }
            )
    codes = {x["code"] for x in report["issues"]}
    report["status"] = (
        "incomplete"
        if any("incomplete" in x for x in codes)
        else ("mismatch" if codes else "matched_supplied")
    )
    return report
