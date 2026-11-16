"""Fixture-only opening overlap evidence; no posting or source-format inference."""

from __future__ import annotations

from datetime import date
from typing import Any


def inspect_overlap(conn: Any, evidence: dict[str, Any]) -> dict[str, Any]:
    """Check one explicitly linked account-level example in a read-only PG snapshot.

    The caller chooses and authorizes the company connection. IDs and links are
    supplied fixture evidence, not a verified source identity or Kledo schema.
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
    required = {
        "kind",
        "account_id",
        "cutoff",
        "opening_minor",
        "transaction_entry",
        "opening_entry",
        "adjustment_entry",
    }
    if set(evidence) != required or evidence.get("kind") != "account_opening_overlap":
        report["issues"].append("unsupported_or_incomplete_evidence")
        return report
    ids = [evidence[x] for x in ("transaction_entry", "opening_entry", "adjustment_entry")]
    if any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != 3:
        report["issues"].append("entry_identity_ambiguous")
        return report
    if not isinstance(evidence["opening_minor"], int) or isinstance(evidence["opening_minor"], bool):
        report["issues"].append("opening_amount_invalid")
        return report
    try:
        if date.fromisoformat(evidence["cutoff"]).isoformat() != evidence["cutoff"]:
            raise ValueError
    except (ValueError, TypeError):
        report["issues"].append("cutoff_invalid")
        return report
    details = []
    for entry_id in ids:
        row = conn.execute(
            "SELECT document_id,effective_date,state FROM journal_entries WHERE id=?", (entry_id,)
        ).fetchone()
        if not row or row[2] != "posted" or row[1] > evidence["cutoff"]:
            report["issues"].append("journal_missing_unposted_or_after_cutoff")
            return report
        if conn.execute(
            "SELECT 1 FROM journal_entries WHERE reversal_of=? AND state='posted'", (entry_id,)
        ).fetchone():
            report["issues"].append("journal_reversal_unsupported")
            return report
        lines = list(
            conn.execute(
                "SELECT account_id,debit_minor,credit_minor FROM journal_lines WHERE entry_id=?", (entry_id,)
            )
        )
        if len(lines) < 2 or sum(int(x[1]) for x in lines) != sum(int(x[2]) for x in lines):
            report["issues"].append("journal_unbalanced")
            return report
        account_lines = [x for x in lines if x[0] == evidence["account_id"]]
        if len(account_lines) != 1:
            report["issues"].append("account_line_missing_or_ambiguous")
            return report
        details.append((row[0], row[1], int(account_lines[0][1]) - int(account_lines[0][2])))
    transaction, opening, adjustment = details
    if transaction[1] >= opening[1] or adjustment[1] != opening[1] or opening[1] != evidence["cutoff"]:
        report["issues"].append("dates_not_supported")
        return report
    # Fixture-only relation vocabulary: do not infer relations from equal sums.
    for source, target, relation in (
        (opening[0], transaction[0], "fixture_opening_includes"),
        (adjustment[0], transaction[0], "fixture_offsets_transaction"),
    ):
        targets = list(
            conn.execute(
                "SELECT target_document_id FROM document_links WHERE source_document_id=? AND relation=?",
                (source, relation),
            )
        )
        sources = list(
            conn.execute(
                "SELECT source_document_id FROM document_links WHERE target_document_id=? AND relation=?",
                (target, relation),
            )
        )
        if len(targets) != 1 or targets[0][0] != target or len(sources) != 1 or sources[0][0] != source:
            report["issues"].append("explicit_relation_missing_or_ambiguous")
            return report
    if transaction[2] == 0 or adjustment[2] != -transaction[2]:
        report["issues"].append("adjustment_not_opposite")
    if opening[2] != evidence["opening_minor"]:
        report["issues"].append("opening_component_mismatch")
    balance = int(
        conn.execute(
            "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l "
            "JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND e.effective_date<=? AND l.account_id=?",
            (evidence["cutoff"], evidence["account_id"]),
        ).fetchone()[0]
    )
    if balance != evidence["opening_minor"]:
        report["issues"].append("ledger_opening_mismatch")
    report.update(
        {"observed_balance_minor": balance, "status": "mismatch" if report["issues"] else "matched_supplied"}
    )
    return report
