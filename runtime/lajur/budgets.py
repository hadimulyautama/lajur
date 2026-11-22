"""Versioned monthly expense caps/revenue targets, committed under the ledger lock.

Commitments are outstanding nonstock purchase-order net expense lines, attributed
to their order month. Invoiced quantities release them (also via delivery); tax,
shipping and inventory-asset orders are not fabricated expense commitments.
Actuals use ledger effective dates. PO and invoice dates are bounded by the
selected period, while PO/delivery cancellation status is current at read time.
This mixed time basis is not a reconstructed historical cancellation ledger.
"""

from __future__ import annotations

import calendar
import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration, trade
from .db import audit, now, transaction, uid
from .security import require_role


def period_dates(value: Any) -> tuple[str, str, str]:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}", value):
        raise ac.ValidationError("Periode anggaran harus YYYY-MM.")
    try:
        year, month = map(int, value.split("-"))
        return (
            value,
            date(year, month, 1).isoformat(),
            date(year, month, calendar.monthrange(year, month)[1]).isoformat(),
        )
    except ValueError:
        raise ac.ValidationError("Periode anggaran tidak valid.") from None


def _version(conn: sqlite3.Connection, period: str, revision: int | None = None) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM budget_versions WHERE period=? AND (? IS NULL OR revision=?) ORDER BY revision DESC LIMIT 1",
        (period, revision, revision),
    ).fetchone()
    return dict(row) if row else None


def save_budget(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    if not isinstance(data, dict) or set(data) != {"period", "expected_revision", "mode", "reason", "lines"}:
        raise ac.ValidationError("Field anggaran tidak didukung; perusahaan mengikuti sesi.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "budget.revise", key, data):
            return previous
        period, _, end = period_dates(data["period"])
        ac.assert_open(conn, end)
        current = _version(conn, period)
        revision = int(current["revision"]) if current else 0
        if str(data["expected_revision"]) != str(revision):
            raise ac.ValidationError("Anggaran telah direvisi; muat ulang sebelum menyimpan.")
        mode = data["mode"]
        lines = data["lines"]
        if mode not in {"warning", "block"} or not isinstance(lines, list) or not 1 <= len(lines) <= 1000:
            raise ac.ValidationError("Pilih mode warning/block dan 1–1000 akun anggaran.")
        parsed, seen = [], set()
        for item in lines:
            if (
                not isinstance(item, dict)
                or set(item) != {"account_id", "amount"}
                or item["account_id"] in seen
            ):
                raise ac.ValidationError("Akun anggaran harus unik, nominal presisi dan field yang dikenal.")
            account = ac.account(conn, item["account_id"])
            if account["kind"] not in {"expense", "revenue"}:
                raise ac.ValidationError(
                    "Anggaran operasional memakai akun beban atau target pendapatan. Akun neraca belum dicakup kebijakan ini."
                )
            configuration.assert_master_active(conn, "accounts", account["id"])
            seen.add(account["id"])
            parsed.append((account["id"], ac.money(item["amount"], positive=False)))
        identity = uid()
        conn.execute(
            "INSERT INTO budget_versions VALUES(?,?,?,?,?,?,?,?)",
            (
                identity,
                period,
                revision + 1,
                mode,
                ac.text(data["reason"], "Alasan revisi", 500),
                len(parsed),
                actor["id"],
                now(),
            ),
        )
        for account_id, amount in parsed:
            conn.execute("INSERT INTO budget_lines VALUES(?,?,?)", (identity, account_id, amount))
        audit(
            conn,
            actor["id"],
            "budget.revised",
            "budget",
            identity,
            {
                "period": period,
                "revision": revision + 1,
                "mode": mode,
                "previous_id": current["id"] if current else None,
                "posting": False,
            },
        )
        ac.remember(conn, actor, "budget.revise", key, data, identity)
        return identity


def _effective(row: dict[str, Any], end: str, current_document: str | None = None) -> bool:
    if row["effective_date"] > end:
        return False
    if current_document and row["ledger_document_id"] == current_document:
        return True
    if row["status"] == "posted":
        return True
    return row["status"] == "void" and bool(row["reversal_date"] and row["reversal_date"] > end)


def commitment_details(
    conn: sqlite3.Connection, start: str, end: str, current_document: str | None = None
) -> list[dict[str, Any]]:
    # One query each for all relevant headers/lines/links avoids per-PO N+1.
    headers = {
        row["id"]: dict(row)
        for row in conn.execute(
            "SELECT d.id,d.number,d.description,d.kind,d.status,d.effective_date,d.ledger_document_id,r.effective_date reversal_date FROM trade_documents d LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE d.side='purchase' AND d.kind IN ('order','delivery','invoice') AND d.effective_date<=?",
            (end,),
        )
    }
    lines = {
        row["id"]: dict(row)
        for row in conn.execute(
            "SELECT l.* FROM trade_lines l JOIN trade_documents d ON d.id=l.trade_document_id WHERE d.side='purchase' AND d.kind IN ('order','delivery','invoice') AND d.effective_date<=?",
            (end,),
        )
    }
    links: dict[str, list[dict[str, Any]]] = {}
    for row in conn.execute(
        "SELECT x.* FROM trade_line_links x JOIN trade_lines l ON l.id=x.target_line_id JOIN trade_documents d ON d.id=l.trade_document_id WHERE x.relation='conversion' AND d.side='purchase' AND d.effective_date<=?",
        (end,),
    ):
        links.setdefault(row["source_line_id"], []).append(dict(row))
    result: list[dict[str, Any]] = []
    kinds = {row["id"]: row["kind"] for row in conn.execute("SELECT id,kind FROM accounts")}
    for identity, line in lines.items():
        header = headers.get(line["trade_document_id"])
        if (
            not header
            or header["kind"] != "order"
            or not start <= header["effective_date"] <= end
            or header["status"] not in {"open", "accepted"}
        ):
            continue
        if kinds.get(line["account_id"]) != "expense":
            continue
        consumed = 0
        invoices: set[str] = set()
        pending, seen = [identity], set()
        while pending:
            parent = pending.pop()
            if parent in seen:
                raise ac.ValidationError("Relasi konversi pesanan tidak boleh berulang/siklik.")
            seen.add(parent)
            for link in links.get(parent, []):
                target = lines.get(link["target_line_id"])
                child = headers.get(target["trade_document_id"]) if target else None
                if not child:
                    continue
                if child["kind"] == "invoice" and _effective(child, end, current_document):
                    consumed += link["quantity_milli"]
                    invoices.add(child["id"])
                elif child["kind"] == "delivery" and child["status"] not in {"cancelled", "rejected"}:
                    pending.append(link["target_line_id"])
        if consumed > line["quantity_milli"]:
            raise ac.ValidationError("Kuantitas realisasi pesanan melebihi sumber anggaran.")
        remaining = line["net_minor"] - trade._round(line["net_minor"] * consumed, line["quantity_milli"])
        result.append(
            {
                "order_id": header["id"],
                "number": header["number"],
                "description": header["description"],
                "date": header["effective_date"],
                "status": header["status"],
                "line_id": identity,
                "product_id": line["product_id"],
                "account_id": line["account_id"],
                "quantity_milli": line["quantity_milli"],
                "consumed_quantity_milli": consumed,
                "remaining_quantity_milli": line["quantity_milli"] - consumed,
                "net_minor": line["net_minor"],
                "remaining_minor": remaining,
                "invoice_ids": sorted(invoices),
            }
        )
    return sorted(result, key=lambda x: (x["order_id"], x["line_id"]))


def commitments(
    conn: sqlite3.Connection, start: str, end: str, current_document: str | None = None
) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in commitment_details(conn, start, end, current_document):
        result[line["account_id"]] = result.get(line["account_id"], 0) + line["remaining_minor"]
    return result


def report(
    conn: sqlite3.Connection, period: str, revision: int | None = None, current_document: str | None = None
) -> dict[str, Any]:
    period, start, end = period_dates(period)
    version = _version(conn, period, revision)
    if not version:
        return {"period": period, "version": None, "lines": [], "start": start, "end": end}
    from .periods import performance_trial_balance

    # Operational usage follows the same close/reopen classification as P&L.
    # Position reports and the original journals retain their normal balances.
    actuals = {row["id"]: row["debit"] - row["credit"] for row in performance_trial_balance(conn, start, end)}
    committed = commitments(conn, start, end, current_document)
    rows = []
    for raw in conn.execute(
        "SELECT a.id,a.code,a.name,a.kind,b.amount_minor FROM budget_lines b JOIN accounts a ON a.id=b.account_id WHERE b.version_id=? ORDER BY a.code,a.id",
        (version["id"],),
    ):
        row = dict(raw)
        row["actual_minor"] = int(actuals.get(row["id"], 0)) * (-1 if row["kind"] == "revenue" else 1)
        row["commitment_minor"] = int(committed.get(row["id"], 0)) if row["kind"] == "expense" else 0
        row["used_minor"] = row["actual_minor"] + row["commitment_minor"]
        row["remaining_minor"] = row["amount_minor"] - row["used_minor"]
        row["over_budget"] = row["kind"] == "expense" and row["remaining_minor"] < 0
        rows.append(row)
    return {"period": period, "version": version, "lines": rows, "start": start, "end": end}


def check_order(conn: sqlite3.Connection, identity: str, actor: sqlite3.Row) -> None:
    doc = conn.execute(
        "SELECT effective_date FROM trade_documents WHERE id=? AND side='purchase' AND kind='order'",
        (identity,),
    ).fetchone()
    if not doc:
        return
    result = report(conn, doc[0][:7])
    selected = {
        row[0]
        for row in conn.execute("SELECT account_id FROM trade_lines WHERE trade_document_id=?", (identity,))
    }
    for row in result["lines"]:
        if row["over_budget"] and row["id"] in selected:
            if result["version"]["mode"] == "block":
                raise ac.ValidationError(
                    "Anggaran blok: komitmen pesanan akun " + row["code"] + " melebihi sisa anggaran."
                )
            audit(
                conn,
                actor["id"],
                "budget.commitment_warning",
                "trade_document",
                identity,
                {
                    "budget_version": result["version"]["id"],
                    "account_id": row["id"],
                    "projected_minor": row["used_minor"],
                },
            )


def warning_notice(conn: sqlite3.Connection, document_id: str | None) -> str:
    if (
        not document_id
        or not conn.execute(
            "SELECT 1 FROM audit_events WHERE action='budget.warning' AND entity_id=? LIMIT 1", (document_id,)
        ).fetchone()
    ):
        return ""
    return '<p class="alert info" role="note">Peringatan anggaran saat posting: transaksi ini melampaui rencana versi saat itu. Kebijakan perusahaan mengizinkan posting dengan jejak audit. Laporan anggaran menjelaskan batas tanggal realisasi dan basis status komitmen periode.</p>'


def commitment_warning_notice(conn: sqlite3.Connection, trade_document_id: str) -> str:
    """Show this company's immutable PO warning, without exposing budget figures.

    This is the original creation event, not a recomputation of today's cap or
    usage. The document boundary authorizes reading the PO itself; a warning
    does not grant access to plan/report/configuration data.
    """
    warned = conn.execute(
        """SELECT 1 FROM audit_events a JOIN trade_documents d ON d.id=a.entity_id
        WHERE a.action='budget.commitment_warning' AND a.entity_type='trade_document'
        AND d.id=? AND d.side='purchase' AND d.kind='order' LIMIT 1""",
        (trade_document_id,),
    ).fetchone()
    if not warned:
        return ""
    return '<p class="alert info" role="note">Peringatan anggaran saat pesanan dibuat: komitmen pesanan ini melampaui rencana versi saat itu. Kebijakan perusahaan saat itu mengizinkan penyimpanan dengan jejak audit. Ini catatan historis, bukan status sisa anggaran saat ini.</p>'


def guard_commit(conn: sqlite3.Connection, after_rowid: int) -> None:
    """Check the complete financial command before its outer savepoint commits.

    This catches every posting service and grouped multi-posting command without
    counting a temporary intermediate expense twice. Caller holds company writer
    lock; imported/raw historical data never gets silently rewritten.
    """
    if not conn.execute("SELECT 1 FROM budget_versions LIMIT 1").fetchone():
        return
    from .periods import closed_doc_ids

    administrative = closed_doc_ids(conn)
    entries = [
        row
        for row in conn.execute(
            "SELECT e.id,e.document_id,e.effective_date,d.created_by FROM journal_entries e JOIN documents d ON d.id=e.document_id WHERE e.rowid>? AND e.state='posted'",
            (after_rowid,),
        )
        if row["document_id"] not in administrative
    ]
    periods = {row["effective_date"][:7] for row in entries}
    for period in periods:
        result = report(conn, period)
        if not result["version"]:
            continue
        delta: dict[str, int] = {}
        for entry in entries:
            if entry["effective_date"][:7] == period:
                for line in conn.execute(
                    "SELECT account_id,debit_minor,credit_minor FROM journal_lines WHERE entry_id=?",
                    (entry["id"],),
                ):
                    delta[line["account_id"]] = (
                        delta.get(line["account_id"], 0) + line["debit_minor"] - line["credit_minor"]
                    )
        for row in result["lines"]:
            if not row["over_budget"] or delta.get(row["id"], 0) <= 0:
                continue
            if result["version"]["mode"] == "block":
                raise ac.ValidationError(
                    "Anggaran blok: akun "
                    + row["code"]
                    + " periode "
                    + period
                    + " melampaui batas. Seluruh transaksi dibatalkan atomik; revisi anggaran memerlukan owner."
                )
            for entry in entries:
                if entry["effective_date"][:7] != period:
                    continue
                if conn.execute(
                    "SELECT 1 FROM journal_lines WHERE entry_id=? AND account_id=? AND debit_minor>credit_minor LIMIT 1",
                    (entry["id"], row["id"]),
                ).fetchone():
                    audit(
                        conn,
                        entry["created_by"],
                        "budget.warning",
                        "document",
                        entry["document_id"],
                        {
                            "budget_version": result["version"]["id"],
                            "account_id": row["id"],
                            "projected_minor": row["used_minor"],
                            "budget_minor": row["amount_minor"],
                        },
                    )
