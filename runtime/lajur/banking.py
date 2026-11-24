from __future__ import annotations

import csv
import hashlib
import io
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration, history
from .db import audit, now, transaction, uid
from .security import require_role

_cash_reversal: ContextVar[tuple[sqlite3.Connection, str] | None] = ContextVar(
    "bank_cash_reversal", default=None
)


@contextmanager
def _cash_reverse_scope(conn: sqlite3.Connection, document_id: str) -> Iterator[None]:
    """Narrow internal capability; JSON/header fields never establish this scope."""
    token = _cash_reversal.set((conn, document_id))
    try:
        yield
    finally:
        _cash_reversal.reset(token)


def _cash_reverse_authorized(conn: sqlite3.Connection, document_id: str) -> bool:
    proof = _cash_reversal.get()
    return proof is not None and proof[0] is conn and proof[1] == document_id


def _bank(conn: sqlite3.Connection, account_id: str) -> sqlite3.Row:
    item = ac.account(conn, account_id, "asset")
    if (
        item["system_role"] != "bank"
        and not conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (account_id,)).fetchone()
    ):
        raise ac.ValidationError("Pilih akun kas/bank yang terdaftar.")
    return item


def _signed(value: Any) -> int:
    raw = str(value).strip()
    return -ac.money(raw[1:]) if raw.startswith("-") else ac.money(raw)


def create_bank_account(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.account", key, data):
            return result
        account_id = uid()
        code, name = ac.text(data.get("code", ""), "Kode", 40), ac.text(data.get("name", ""), "Nama akun")
        conn.execute(
            "INSERT INTO accounts(id,code,name,kind,created_at) VALUES(?,?,?,'asset',?)",
            (account_id, code, name, now()),
        )
        conn.execute(
            "INSERT INTO bank_accounts VALUES(?,?,?,?)",
            (account_id, ac.text(data.get("bank_name", ""), "Nama bank", 200, False), actor["id"], now()),
        )
        audit(conn, actor["id"], "bank.account.created", "account", account_id, {"code": code, "name": name})
        ac.remember(conn, actor, "bank.account", key, data, account_id)
        return account_id


def record_cash(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.cash", key, data):
            return result
        direction = data.get("direction")
        if direction not in {"receive", "spend", "transfer"}:
            raise ac.ValidationError("Arah transaksi bank tidak valid.")
        from .trade import _settlement_bank

        bank = _settlement_bank(conn, {"bank_account_id": data.get("account_id", "")})
        counter_id = str(data.get("counter_account_id", ""))
        counter = (
            _settlement_bank(conn, {"bank_account_id": counter_id})
            if direction == "transfer"
            else dict(ac.account(conn, counter_id))
        )
        configuration.assert_master_active(conn, "accounts", counter_id)
        if bank["id"] == counter["id"]:
            raise ac.ValidationError("Akun asal dan lawan harus berbeda.")
        if counter["id"] in ac.subledger_control_accounts(conn):
            raise ac.ValidationError(
                "Akun kontrol piutang/utang/uang muka/stok/aset/klaim/komisi/provider harus diposting lewat modul asal agar subledger tetap cocok."
            )
        amount, effective = ac.money(data.get("amount")), ac.iso_date(data.get("date"))
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        contact_id = data.get("contact_id") or None
        if contact_id and not conn.execute("SELECT 1 FROM contacts WHERE id=?", (contact_id,)).fetchone():
            raise ac.ValidationError("Kontak tidak ditemukan.")
        if contact_id:
            configuration.assert_master_active(conn, "contacts", str(contact_id))
        document_id = ac.create_document(conn, actor, "manual", effective, description, amount, contact_id)
        debit, credit = (bank["id"], counter["id"]) if direction == "receive" else (counter["id"], bank["id"])
        ac.post(conn, document_id, [(debit, amount, 0, description), (credit, 0, amount, description)])
        operation_id = uid()
        conn.execute(
            "INSERT INTO bank_operations VALUES(?,?,?,?,?,?,?)",
            (operation_id, document_id, direction, bank["id"], counter["id"], amount, now()),
        )
        audit(
            conn,
            actor["id"],
            "bank.cash.posted",
            "document",
            document_id,
            {"direction": direction, "operation_id": operation_id, "amount_minor": amount},
        )
        ac.remember(conn, actor, "bank.cash", key, data, operation_id)
        return operation_id


def reverse_cash(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.reverse", key, data):
            return result
        operation = conn.execute(
            "SELECT * FROM bank_operations WHERE id=?", (data.get("operation_id"),)
        ).fetchone()
        if not operation:
            raise ac.ValidationError("Transaksi bank tidak ditemukan.")
        matched = conn.execute(
            """SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON c.target_kind='journal' AND c.target_id=l.id JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=? LIMIT 1""",
            (operation["document_id"],),
        ).fetchone()
        if matched:
            raise ac.ValidationError("Batalkan pencocokan rekonsiliasi terlebih dahulu.")
        with _cash_reverse_scope(conn, operation["document_id"]):
            result = ac.reverse_document(
                conn,
                actor,
                {
                    "document_id": operation["document_id"],
                    "date": data.get("date"),
                    "reason": data.get("reason"),
                },
                hashlib.sha256(("bank-reverse:" + key).encode()).hexdigest(),
            )
        ac.remember(conn, actor, "bank.reverse", key, data, result)
        return result


def _insert_statement(
    conn: sqlite3.Connection, actor: sqlite3.Row, account_id: str, item: dict[str, Any]
) -> str:
    effective, amount = ac.iso_date(item.get("date")), _signed(item.get("amount"))
    reference = ac.text(item.get("reference", ""), "Referensi", 500)
    source_id = ac.text(item.get("source_id") or uid(), "ID statement", 100)
    previous = conn.execute(
        "SELECT s.* FROM bank_statement_sources x JOIN bank_statement_lines s ON s.id=x.statement_line_id WHERE x.account_id=? AND x.source_id=?",
        (account_id, source_id),
    ).fetchone()
    if previous:
        if (previous["effective_date"], previous["amount_minor"], previous["reference"]) != (
            effective,
            amount,
            reference,
        ):
            raise ac.ValidationError("ID statement telah dipakai dengan isi berbeda.")
        return str(previous["id"])
    # Exact source replay is read-only; only new statement rows require an open period.
    ac.assert_open(conn, effective)
    statement_id = uid()
    conn.execute(
        "INSERT INTO bank_statement_lines VALUES(?,?,?,?,?,NULL)",
        (statement_id, account_id, effective, amount, reference),
    )
    conn.execute(
        "INSERT INTO bank_statement_sources VALUES(?,?,?,?,?)",
        (statement_id, account_id, source_id, actor["id"], now()),
    )
    audit(
        conn,
        actor["id"],
        "bank.statement.created",
        "statement",
        statement_id,
        {"account_id": account_id, "source_id": source_id, "amount_minor": amount},
    )
    return statement_id


def add_statement(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.statement", key, data):
            return result
        bank = _bank(conn, str(data.get("account_id", "")))
        result = _insert_statement(conn, actor, bank["id"], data)
        ac.remember(conn, actor, "bank.statement", key, data, result)
        return result


def import_statement_csv(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    content = str(data.get("content", ""))
    try:
        encoded = content.encode()
    except UnicodeError:
        raise ac.ValidationError("CSV statement harus UTF-8 valid.") from None
    if not content or "\x00" in content or len(encoded) > 1_048_576:
        raise ac.ValidationError("CSV statement wajib diisi, maksimal 1 MiB.")
    reader = csv.DictReader(io.StringIO(content.removeprefix("\ufeff")), strict=True)
    try:
        fieldnames = reader.fieldnames
    except csv.Error:
        raise ac.ValidationError("Header CSV statement tidak valid.") from None
    if fieldnames != ["source_id", "date", "amount", "reference"]:
        raise ac.ValidationError("Header CSV: source_id,date,amount,reference.")
    try:
        items = list(reader)
    except csv.Error:
        raise ac.ValidationError("CSV statement tidak valid.") from None
    if not 1 <= len(items) <= 1000 or any(
        None in row or any(value is None for value in row.values()) or not row.get("source_id")
        for row in items
    ):
        raise ac.ValidationError("CSV memerlukan 1–1000 baris dengan ID sumber unik dan kolom lengkap.")
    if len({ac.text(row["source_id"], "ID statement", 100) for row in items}) != len(items):
        raise ac.ValidationError("ID sumber CSV tidak boleh berulang.")
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.statement.csv", key, data):
            return result
        bank = _bank(conn, str(data.get("account_id", "")))
        result = ""
        for item in items:
            result = _insert_statement(conn, actor, bank["id"], item)
        ac.remember(conn, actor, "bank.statement.csv", key, data, result)
        return result


def _ids(value: Any, label: str) -> list[str]:
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= 200
        or any(not isinstance(x, str) for x in value)
        or len(set(value)) != len(value)
    ):
        raise ac.ValidationError(f"{label}: pilih 1–200 ID unik.")
    return value


def reconcile(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.reconcile", key, data):
            return result
        statements, journals = (
            _ids(data.get("statement_ids"), "Statement"),
            _ids(data.get("journal_line_ids"), "Jurnal"),
        )
        raw_tolerance = str(data.get("date_tolerance_days", "3"))
        if not re.fullmatch(r"\d{1,2}", raw_tolerance) or int(raw_tolerance) > 31:
            raise ac.ValidationError("Toleransi tanggal harus 0–31 hari.")
        tolerance = int(raw_tolerance)
        stmt_rows = [
            conn.execute("SELECT * FROM bank_statement_lines WHERE id=?", (item,)).fetchone()
            for item in statements
        ]
        jrn_rows = [
            conn.execute(
                """SELECT l.*,e.effective_date,d.status FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id WHERE l.id=? AND e.state='posted'""",
                (item,),
            ).fetchone()
            for item in journals
        ]
        if any(row is None for row in stmt_rows + jrn_rows):
            raise ac.ValidationError("Statement atau baris jurnal tidak ditemukan.")
        account_id = stmt_rows[0]["account_id"]
        _bank(conn, account_id)
        if any(row["account_id"] != account_id for row in stmt_rows + jrn_rows):
            raise ac.ValidationError("Semua baris harus berasal dari rekening bank yang sama.")
        if any(row["status"] != "posted" for row in jrn_rows):
            raise ac.ValidationError("Dokumen jurnal telah dibatalkan.")
        dates = [date.fromisoformat(row["effective_date"]) for row in stmt_rows + jrn_rows]
        if (max(dates) - min(dates)).days > tolerance:
            raise ac.ValidationError("Selisih tanggal melampaui toleransi pencocokan.")
        for effective in dates:
            ac.assert_open(conn, effective.isoformat())
        stmt_amounts = [row["amount_minor"] for row in stmt_rows]
        jrn_amounts = [row["debit_minor"] - row["credit_minor"] for row in jrn_rows]
        amounts = stmt_amounts + jrn_amounts
        if sum(stmt_amounts) != sum(jrn_amounts) or any((x > 0) != (amounts[0] > 0) for x in amounts):
            raise ac.ValidationError("Nominal bersih dan arah statement harus sama persis dengan jurnal.")
        for target_kind, targets in [("statement", statements), ("journal", journals)]:
            for target in targets:
                if conn.execute(
                    "SELECT 1 FROM bank_reconciliation_claims WHERE target_kind=? AND target_id=?",
                    (target_kind, target),
                ).fetchone():
                    raise ac.ValidationError("Baris sudah dicocokkan pada rekonsiliasi aktif.")
        match_id = uid()
        conn.execute(
            "INSERT INTO bank_reconciliation_groups VALUES(?,?,?,?,?,?)",
            (match_id, account_id, sum(stmt_amounts), actor["id"], tolerance, now()),
        )
        for target_kind, targets, table, column in [
            ("statement", statements, "bank_reconciliation_statements", "statement_line_id"),
            ("journal", journals, "bank_reconciliation_journals", "journal_line_id"),
        ]:
            for target in targets:
                conn.execute(f"INSERT INTO {table}(match_id,{column}) VALUES(?,?)", (match_id, target))  # noqa: S608 — fixed local table/column tuple.
                conn.execute(
                    "INSERT INTO bank_reconciliation_claims VALUES(?,?,?)", (target_kind, target, match_id)
                )
        audit(
            conn,
            actor["id"],
            "bank.reconciled",
            "reconciliation",
            match_id,
            {"statement_ids": statements, "journal_line_ids": journals, "amount_minor": sum(stmt_amounts)},
        )
        ac.remember(conn, actor, "bank.reconcile", key, data, match_id)
        return match_id


def unreconcile(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.unreconcile", key, data):
            return result
        group = conn.execute(
            "SELECT * FROM bank_reconciliation_groups WHERE id=?", (data.get("match_id"),)
        ).fetchone()
        if (
            not group
            or conn.execute(
                "SELECT 1 FROM bank_reconciliation_reversals WHERE match_id=?", (group["id"],)
            ).fetchone()
        ):
            raise ac.ValidationError("Rekonsiliasi aktif tidak ditemukan.")
        if "account_id" in data and data["account_id"] != group["account_id"]:
            raise ac.ValidationError("Rekonsiliasi tidak berasal dari rekening yang dipilih.")
        rows = conn.execute(
            "SELECT s.effective_date FROM bank_statement_lines s JOIN bank_reconciliation_statements r ON r.statement_line_id=s.id WHERE r.match_id=?",
            (group["id"],),
        ).fetchall()
        for row in rows:
            ac.assert_open(conn, row["effective_date"])
        journal_dates = conn.execute(
            "SELECT e.effective_date FROM journal_entries e JOIN journal_lines l ON l.entry_id=e.id JOIN bank_reconciliation_journals r ON r.journal_line_id=l.id WHERE r.match_id=?",
            (group["id"],),
        ).fetchall()
        for row in journal_dates:
            ac.assert_open(conn, row["effective_date"])
        reason = ac.text(data.get("reason", ""), "Alasan pembatalan", 500)
        conn.execute(
            "INSERT INTO bank_reconciliation_reversals VALUES(?,?,?,?)",
            (group["id"], actor["id"], reason, now()),
        )
        conn.execute("DELETE FROM bank_reconciliation_claims WHERE match_id=?", (group["id"],))
        audit(conn, actor["id"], "bank.unreconciled", "reconciliation", group["id"], {"reason": reason})
        ac.remember(conn, actor, "bank.unreconcile", key, data, group["id"])
        return str(group["id"])


def account_records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    as_of = ac.iso_date(params.get("as_of") or date.today().isoformat())
    where, values = history._criteria(
        {**params, "start": "", "end": ""},
        "a.code||' '||a.name||' '||COALESCE(b.bank_name,'')",
        "SUBSTR(a.created_at,1,10)",
    )
    query = (
        "SELECT a.*,b.bank_name,(SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE l.account_id=a.id AND e.state='posted' AND e.effective_date<=?) balance_minor FROM accounts a LEFT JOIN bank_accounts b ON b.account_id=a.id WHERE a.active=1 AND (a.system_role='bank' OR b.account_id IS NOT NULL) AND "  # noqa: S608 — fixed predicate builder, bound values only.
        + where
    )  # noqa: S608 — fixed predicate, bound values only.
    for row in history.iter_sql(conn, query, [as_of, *values], "a.code,a.id"):
        yield {**row, "as_of": as_of}


def accounts(conn: sqlite3.Connection, as_of: str | None = None) -> list[dict[str, Any]]:
    """Current (or explicit as-of) ledger balances; future journals are excluded."""
    return list(account_records(conn, {"as_of": as_of}))


BANK_HISTORY_COLUMNS = {
    "statement": [
        (x, x) for x in ("id", "source_id", "effective_date", "reference", "amount_minor", "matched")
    ],
    "journal": [
        (x, x)
        for x in (
            "id",
            "effective_date",
            "document_id",
            "number",
            "description",
            "amount_minor",
            "status",
            "matched",
        )
    ],
    "match": [
        (x, x) for x in ("id", "created_at", "amount_minor", "date_tolerance_days", "active", "reason")
    ],
    "operation": [
        (x, x)
        for x in (
            "id",
            "effective_date",
            "document_id",
            "number",
            "direction",
            "account_id",
            "counter_account_id",
            "operation_family",
            "amount_minor",
            "status",
            "description",
        )
    ],
}


def history_records(
    conn: sqlite3.Connection, account_id: str, kind: str, params: dict[str, Any]
) -> Iterator[dict[str, Any]]:
    _bank(conn, account_id)
    choices = {
        "statement": (
            "SELECT s.*,x.source_id,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='statement' AND c.target_id=s.id) matched FROM bank_statement_lines s LEFT JOIN bank_statement_sources x ON x.statement_line_id=s.id WHERE s.account_id=?",
            [account_id],
            "reference||' '||COALESCE(source_id,'')",
            "effective_date",
            "effective_date,id",
        ),
        "journal": (
            "SELECT l.id,l.debit_minor-l.credit_minor amount_minor,l.description,e.effective_date,e.document_id,d.number,d.status,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='journal' AND c.target_id=l.id) matched FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id WHERE l.account_id=? AND e.state='posted'",
            [account_id],
            "number||' '||description",
            "effective_date",
            "effective_date,id",
        ),
        "match": (
            "SELECT g.*,r.reason,CASE WHEN r.match_id IS NULL THEN 1 ELSE 0 END active FROM bank_reconciliation_groups g LEFT JOIN bank_reconciliation_reversals r ON r.match_id=g.id WHERE g.account_id=?",
            [account_id],
            "id||' '||COALESCE(reason,'')",
            "SUBSTR(created_at,1,10)",
            "created_at DESC,id DESC",
        ),
        "operation": (
            "SELECT b.id,b.document_id,b.direction,b.account_id,b.counter_account_id,b.amount_minor,b.created_at,d.number,d.effective_date,d.status,d.description,'single' operation_family FROM bank_operations b JOIN documents d ON d.id=b.document_id WHERE b.account_id=? OR b.counter_account_id=? UNION ALL SELECT c.id,c.document_id,c.direction,c.account_id,NULL counter_account_id,c.total_minor amount_minor,c.created_at,c.number,d.effective_date,d.status,d.description,'multiline' operation_family FROM bank_cash_documents c JOIN documents d ON d.id=c.document_id WHERE c.account_id=?",
            [account_id, account_id, account_id],
            "number||' '||description",
            "effective_date",
            "effective_date DESC,id DESC",
        ),
    }
    if kind not in choices:
        raise ac.ValidationError("Jenis histori bank tidak tersedia.")
    source, values, text, dates, order = choices[kind]
    criteria, filters = history._criteria(params, text, dates)
    if kind in {"statement", "journal"}:
        state = params.get("match_state", "all")
        if state not in {"all", "matched", "unmatched"}:
            raise ac.ValidationError("Status pencocokan tidak valid.")
        if state != "all":
            criteria += " AND matched=?"
            # EXISTS yields a native boolean on PostgreSQL; sqlite accepts
            # the same boolean binding as 0/1. Do not bind a smallint here.
            filters.append(state == "matched")
    if kind == "match":
        state = params.get("reconcile_state", "all")
        if state not in {"all", "active", "cancelled"}:
            raise ac.ValidationError("Status riwayat rekonsiliasi tidak valid.")
        if state != "all":
            criteria += " AND active=?"
            filters.append(int(state == "active"))
    if kind == "operation":
        state = params.get("operation_state", "all")
        if state not in {"all", "posted", "void"}:
            raise ac.ValidationError("Status operasi bank tidak valid.")
        if state != "all":
            criteria += " AND status=?"
            filters.append(state)
    yield from history.iter_sql(
        conn,
        "SELECT * FROM (" + source + ") bank_history WHERE " + criteria,  # noqa: S608 — fixed kind allowlist, bound values only.
        [*values, *filters],
        order,
    )


def statement_lines(conn: sqlite3.Connection, account_id: str) -> list[dict[str, Any]]:
    _bank(conn, account_id)
    return [
        dict(row)
        for row in conn.execute(
            "SELECT s.*,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='statement' AND c.target_id=s.id) matched FROM bank_statement_lines s WHERE s.account_id=? ORDER BY effective_date,id",
            (account_id,),
        )
    ]


def journal_candidates(conn: sqlite3.Connection, account_id: str) -> list[dict[str, Any]]:
    _bank(conn, account_id)
    return [
        dict(row)
        for row in conn.execute(
            """SELECT l.id,l.debit_minor-l.credit_minor amount_minor,l.description,e.effective_date,e.document_id,d.number,d.status,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='journal' AND c.target_id=l.id) matched FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id WHERE l.account_id=? AND e.state='posted' ORDER BY e.effective_date,l.id""",
            (account_id,),
        )
    ]


def matches(conn: sqlite3.Connection, account_id: str) -> list[dict[str, Any]]:
    _bank(conn, account_id)
    return [
        dict(row)
        for row in conn.execute(
            "SELECT g.*,r.reason,CASE WHEN r.match_id IS NULL THEN 1 ELSE 0 END active FROM bank_reconciliation_groups g LEFT JOIN bank_reconciliation_reversals r ON r.match_id=g.id WHERE g.account_id=? ORDER BY g.created_at DESC,g.id",
            (account_id,),
        )
    ]
