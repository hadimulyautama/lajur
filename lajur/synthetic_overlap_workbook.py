"""Synthetic-only read-only workbook/ledger overlap evidence; not an importer."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any

from .synthetic_history_reconcile import _amount
from .synthetic_opening_overlap import inspect_overlap
from .synthetic_xlsx_bridge import BridgeError, _inspect


def check_overlap_workbook(
    conn: Any, raw: bytes, manifest: dict[str, Any], sidecar: dict[str, Any]
) -> dict[str, Any]:
    """Compare explicitly bound synthetic evidence, without writing or authorizing.

    Caller supplies an already authorized company connection in a PG repeatable-read
    read-only transaction. Sidecar claims and workbook hash do not prove origin.
    """
    out: dict[str, Any] = {
        "status": "incomplete",
        "issues": [],
        "posting_performed": False,
        "history_completeness": "unknown",
        "source_binding_verified": False,
    }
    # Enforce read-only even on rejected inputs, and before querying tenant metadata.
    if (
        not conn.in_transaction
        or conn._connection.execute("SHOW transaction_read_only").fetchone()[0] != "on"
        or conn._connection.execute("SHOW transaction_isolation").fetchone()[0]
        not in ("repeatable read", "serializable")
    ):
        raise ValueError("Transaksi PostgreSQL REPEATABLE READ READ ONLY wajib aktif.")

    def fail(code: str) -> dict[str, Any]:
        out["issues"].append(code)
        return out

    try:
        result = _inspect(raw, manifest, include_fixture=True)
    except BridgeError as exc:
        return fail("workbook_" + exc.code)
    if result["status"] != "matched_supplied":
        return fail("workbook_controls_unmatched")
    fixture = result.pop("_fixture")
    required = {
        "format",
        "workbook_sha256",
        "source_company",
        "company_id",
        "account",
        "account_map",
        "journals",
    }
    if (
        not isinstance(sidecar, dict)
        or set(sidecar) != required
        or sidecar.get("format") != "lajur-synthetic-overlap-sidecar-v1"
    ):
        return fail("sidecar_incomplete")
    if (
        sidecar["workbook_sha256"] != result["workbook_sha256"]
        or sidecar["source_company"] != fixture["source_company"]
    ):
        return fail("workbook_binding_mismatch")
    tenant = conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
    if (
        not tenant
        or not isinstance(sidecar["company_id"], str)
        or not sidecar["company_id"]
        or tenant[0] != sidecar["company_id"]
    ):
        return fail("company_mismatch")
    account = sidecar["account"]
    amap, journals = sidecar["account_map"], sidecar["journals"]
    if (
        not isinstance(account, str)
        or not isinstance(amap, dict)
        or not isinstance(journals, dict)
        or set(journals) != {"transaction", "opening", "adjustment"}
    ):
        return fail("mapping_incomplete")
    if (
        not amap
        or any(not isinstance(k, str) or not k or not isinstance(v, str) or not v for k, v in amap.items())
        or len(set(amap.values())) != len(amap)
    ):
        return fail("account_mapping_ambiguous")
    if account not in amap:
        return fail("account_mapping_incomplete")
    if any(
        not isinstance(v, dict)
        or set(v) != {"source_id", "entry_id"}
        or not all(isinstance(v[k], str) and v[k] for k in v)
        for v in journals.values()
    ):
        return fail("journal_mapping_incomplete")
    if (
        len({v["source_id"] for v in journals.values()}) != 3
        or len({v["entry_id"] for v in journals.values()}) != 3
    ):
        return fail("journal_mapping_ambiguous")
    openings = [(i + 2, x) for i, x in enumerate(fixture["opening"]) if x["account"] == account]
    if len(openings) != 1:
        return fail("opening_row_missing_or_ambiguous")
    selected: dict[str, Any] = {}
    coords: dict[str, Any] = {
        "opening_control": {"sheet": "opening", "row": openings[0][0], "account": account}
    }
    for role, mapping in journals.items():
        matches = [
            (i + 2, j) for i, j in enumerate(fixture["journals"]) if j["source_id"] == mapping["source_id"]
        ]
        if len(matches) != 1:
            return fail("journal_row_missing_or_ambiguous")
        row, journal = matches[0]
        if journal.get("scope") != "pre_opening_evidence":
            return fail("journal_scope_unsupported")
        expected: Counter[tuple[str, int, int]] = Counter()
        for line in journal["lines"]:
            if line["account"] not in amap:
                return fail("account_mapping_incomplete")
            expected[(amap[line["account"]], _amount(line["debit"]), _amount(line["credit"]))] += 1
        entry = conn.execute(
            "SELECT effective_date,state FROM journal_entries WHERE id=?", (mapping["entry_id"],)
        ).fetchone()
        if not entry or entry[1] != "posted":
            return fail("local_journal_missing_or_unposted")
        actual = Counter(
            (x[0], int(x[1]), int(x[2]))
            for x in conn.execute(
                "SELECT account_id,debit_minor,credit_minor FROM journal_lines WHERE entry_id=?",
                (mapping["entry_id"],),
            )
        )
        if entry[0] != journal["date"] or actual != expected:
            out["status"] = "mismatch"
            return fail("workbook_local_journal_mismatch")
        selected[role] = mapping["entry_id"]
        coords[role] = {"sheet": "journals", "row": row, "source_id": journal["source_id"]}
    evidence = {
        "kind": "account_opening_overlap",
        "account_id": amap[account],
        "cutoff": fixture["opening_date"],
        "opening_minor": _amount(openings[0][1]["debit_minus_credit"], signed=True),
        "transaction_entry": selected["transaction"],
        "opening_entry": selected["opening"],
        "adjustment_entry": selected["adjustment"],
    }
    checked = inspect_overlap(conn, evidence)
    out.update(
        status=checked["status"],
        issues=checked["issues"],
        observed_balance_minor=checked.get("observed_balance_minor"),
        workbook_sha256=result["workbook_sha256"],
        source_company=fixture["source_company"],
        company_id=tenant[0],
        workbook_rows=coords,
        sidecar_sha256=hashlib.sha256(
            json.dumps(sidecar, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest(),
    )
    return out
