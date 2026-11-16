"""Owner-controlled opening, nonposting comparatives, year close and audited reopen."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import require_role


def _settings_version(
    conn: sqlite3.Connection, actor: sqlite3.Row, action: str, payload: dict[str, Any]
) -> None:
    conn.execute(
        "INSERT INTO settings_versions VALUES(?,?,?,?)",
        (uid(), actor["id"], json.dumps({"action": action, **payload}, sort_keys=True), now()),
    )


def _balances(
    conn: sqlite3.Connection, data: Any, *, zero_allowed: bool = False
) -> list[tuple[str, int, int, str]]:
    if not isinstance(data, list) or not 1 <= len(data) <= 500:
        raise ac.ValidationError("Saldo memerlukan 1–500 baris akun.")
    seen: set[str] = set()
    lines = []
    for row in data:
        if not isinstance(row, dict):
            raise ac.ValidationError("Baris saldo tidak valid.")
        account_id = str(row.get("account_id", ""))
        account = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
        if not account or account_id in seen:
            raise ac.ValidationError("Akun saldo harus tersedia pada perusahaan ini dan tidak duplikat.")
        debit = ac.money(row.get("debit", "0"), positive=False)
        credit = ac.money(row.get("credit", "0"), positive=False)
        if debit and credit or (not zero_allowed and debit == credit == 0):
            raise ac.ValidationError("Setiap baris saldo hanya boleh mengisi satu sisi positif.")
        seen.add(account_id)
        lines.append((account_id, debit, credit, account["name"]))
    if max(sum(x[1] for x in lines), sum(x[2] for x in lines)) > ac.MAX_MINOR:
        raise ac.ValidationError("Total saldo melebihi batas aplikasi lokal.")
    return lines


def opening_balances(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "period.opening", key, data):
            return previous
        if data.get("authority", "opening_balances") != "opening_balances":
            raise ac.ValidationError("Saldo awal tidak boleh digabung dengan otoritas ledger historis.")
        if conn.execute("SELECT 1 FROM journal_entries WHERE state='posted' LIMIT 1").fetchone():
            raise ac.ValidationError(
                "Ledger sudah terisi. Saldo awal baru akan menggandakan pembukuan; gunakan pembanding non-posting atau staging yang tervalidasi."
            )
        if conn.execute("SELECT 1 FROM period_openings").fetchone():
            raise ac.ValidationError("Saldo pembukaan sudah pernah dicatat.")
        balance_date = date.fromisoformat(ac.iso_date(data.get("date")))
        conversion = date.fromisoformat(
            ac.iso_date(data.get("conversion_date") or (balance_date + timedelta(days=1)).isoformat())
        )
        if conversion.day != 1 or conversion != balance_date + timedelta(days=1):
            raise ac.ValidationError(
                "Konversi harus tanggal 1 tepat setelah tanggal saldo akhir bulan sebelumnya."
            )
        if balance_date > date.today():
            raise ac.ValidationError("Tanggal saldo pembukaan tidak boleh di masa depan.")
        lines = _balances(conn, data.get("line_balances", data.get("lines")))
        if len(lines) < 2 or sum(x[1] for x in lines) != sum(x[2] for x in lines):
            raise ac.ValidationError("Saldo awal wajib seimbang tanpa penyeimbang ekuitas tersembunyi.")
        for account_id, _, _, _ in lines:
            ac.account(conn, account_id)
        description = ac.text(data.get("description") or "Saldo pembukaan sintetis", "Keterangan", 500)
        document_id = ac.create_document(
            conn, actor, "opening", balance_date.isoformat(), description, sum(x[1] for x in lines)
        )
        ac.post(conn, document_id, lines)
        opening_id = uid()
        conn.execute(
            "INSERT INTO period_openings VALUES(?,?,?,?,'opening_balances',?,?)",
            (opening_id, balance_date.isoformat(), conversion.isoformat(), document_id, actor["id"], now()),
        )
        conn.execute("UPDATE company SET conversion_date=? WHERE id=1", (conversion.isoformat(),))
        _settings_version(
            conn,
            actor,
            "period.opening",
            {"conversion_date": conversion.isoformat(), "opening_id": opening_id},
        )
        audit(
            conn,
            actor["id"],
            "period.opening.posted",
            "period_opening",
            opening_id,
            {
                "document_id": document_id,
                "authority": "opening_balances",
                "conversion_date": conversion.isoformat(),
            },
        )
        ac.remember(conn, actor, "period.opening", key, data, opening_id)
        return opening_id


def save_comparatives(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "period.comparative", key, data):
            return previous
        period_end = ac.iso_date(data.get("period_end"))
        if period_end > date.today().isoformat():
            raise ac.ValidationError("Periode pembanding tidak boleh di masa depan.")
        # The legacy table is also an imported-evidence target. Replacing its
        # source-linked rows would orphan immutable source_mappings and erase
        # the reconciled balance. Local revisions must not re-author that archive.
        if conn.execute(
            "SELECT 1 FROM historical_comparatives "
            "WHERE period_end=? AND source_record_id IS NOT NULL LIMIT 1",
            (period_end,),
        ).fetchone():
            raise ac.ValidationError(
                "Periode ini memiliki pembanding bertaut arsip sumber; "
                "revisi manual tidak boleh menimpa bukti impor."
            )
        complete_value = data.get("complete", True)
        if not isinstance(complete_value, (bool, str, int)) or complete_value not in {
            True,
            False,
            "true",
            "false",
            "1",
            "0",
        }:
            raise ac.ValidationError("Status kelengkapan pembanding tidak valid.")
        complete = complete_value in {True, "true", "1"}
        lines = _balances(conn, data.get("lines"), zero_allowed=True)
        if complete and sum(x[1] for x in lines) != sum(x[2] for x in lines):
            raise ac.ValidationError(
                "Pembanding lengkap harus seimbang; pilih parsial bila arsip belum lengkap."
            )
        revision = conn.execute(
            "SELECT COALESCE(MAX(revision),0)+1 FROM period_comparative_sets WHERE period_end=?",
            (period_end,),
        ).fetchone()[0]
        snapshot_id = uid()
        description = ac.text(data.get("description") or "Pembanding sintetis non-posting", "Keterangan", 500)
        conn.execute(
            "INSERT INTO period_comparative_sets VALUES(?,?,?,?,?,?,?)",
            (snapshot_id, period_end, revision, int(complete), description, actor["id"], now()),
        )
        conn.execute("DELETE FROM historical_comparatives WHERE period_end=?", (period_end,))
        for account_id, debit, credit, _ in lines:
            conn.execute(
                "INSERT INTO period_comparative_lines VALUES(?,?,?,?)",
                (snapshot_id, account_id, debit, credit),
            )
            conn.execute(
                "INSERT INTO historical_comparatives(id,account_id,period_end,balance_minor,source_record_id) VALUES(?,?,?,?,NULL) ON CONFLICT(account_id,period_end) DO UPDATE SET balance_minor=excluded.balance_minor",
                (uid(), account_id, period_end, debit - credit),
            )
        # Superseded rows remain in immutable version sets; the legacy table is the current snapshot cache.
        audit(
            conn,
            actor["id"],
            "period.comparative.saved",
            "comparative",
            snapshot_id,
            {"period_end": period_end, "revision": revision, "complete": complete, "posting": False},
        )
        ac.remember(conn, actor, "period.comparative", key, data, snapshot_id)
        return snapshot_id


def comparative_balances(conn: sqlite3.Connection, period_end: str) -> dict[str, Any] | None:
    ac.iso_date(period_end)
    row = conn.execute(
        "SELECT * FROM period_comparative_sets WHERE period_end=? ORDER BY revision DESC LIMIT 1",
        (period_end,),
    ).fetchone()
    if not row:
        return None
    return {
        **dict(row),
        "lines": [
            dict(x)
            for x in conn.execute(
                "SELECT l.*,a.code,a.name,a.kind FROM period_comparative_lines l JOIN accounts a ON a.id=l.account_id WHERE l.snapshot_id=? ORDER BY a.code",
                (row["id"],),
            )
        ],
    }


def close_period(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "period.close", key, data):
            return previous
        effective = date.fromisoformat(ac.iso_date(data.get("date")))
        if (effective.month, effective.day) != (12, 31) or effective > date.today():
            raise ac.ValidationError("Tutup tahun memakai 31 Desember yang sudah berlalu.")
        if conn.execute(
            "SELECT 1 FROM period_closings WHERE status='closed' AND period_end>=?", (effective.isoformat(),)
        ).fetchone():
            raise ac.ValidationError(
                "Tahun ini atau tahun sesudahnya sudah ditutup. Buka kembali tahun terakhir lebih dulu."
            )
        retained = ac.account(conn, str(data.get("retained_account_id", "")), "equity")
        ac.assert_open(conn, effective.isoformat())
        before_lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
        balances = ac.trial_balance(conn, "0001-01-01", effective.isoformat())
        performance = [x for x in balances if x["kind"] in {"revenue", "expense"} and x["closing"]]
        lines = [
            (x["id"], max(-x["closing"], 0), max(x["closing"], 0), "Penutupan " + x["name"])
            for x in performance
        ]
        net_balance = sum(x["closing"] for x in performance)
        if net_balance:
            lines.append(
                (
                    retained["id"],
                    max(net_balance, 0),
                    max(-net_balance, 0),
                    "Laba/rugi ditutup ke ekuitas eksplisit",
                )
            )
        description = ac.text(data.get("description") or f"Tutup tahun {effective.year}", "Keterangan", 500)
        closing_id, document_id = uid(), None
        if lines:
            document_id = ac.create_document(
                conn, actor, "manual", effective.isoformat(), description, sum(x[1] for x in lines)
            )
            ac.post(conn, document_id, lines)
        conn.execute(
            "INSERT INTO period_closings VALUES(?,?,?,?,?,?,?,?,?,?,'closed',?,?)",
            (
                closing_id,
                f"{effective.year}-01-01",
                effective.isoformat(),
                retained["id"],
                -net_balance,
                document_id,
                before_lock,
                effective.isoformat(),
                json.dumps(balances, sort_keys=True),
                description,
                actor["id"],
                now(),
            ),
        )
        conn.execute("UPDATE company SET lock_date=? WHERE id=1", (effective.isoformat(),))
        _settings_version(
            conn,
            actor,
            "period.close",
            {"closing_id": closing_id, "previous_lock_date": before_lock, "lock_date": effective.isoformat()},
        )
        audit(
            conn,
            actor["id"],
            "period.closed",
            "period_close",
            closing_id,
            {
                "document_id": document_id,
                "profit_minor": -net_balance,
                "period_end": effective.isoformat(),
                "retained_account_id": retained["id"],
            },
        )
        ac.remember(conn, actor, "period.close", key, data, closing_id)
        return closing_id


def reopen_period(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "period.reopen", key, data):
            return previous
        closing_id = str(data.get("closing_id", ""))
        closing = conn.execute(
            "SELECT * FROM period_closings WHERE id=? AND status='closed'", (closing_id,)
        ).fetchone()
        if not closing:
            raise ac.ValidationError("Tutup buku aktif tidak ditemukan pada perusahaan ini.")
        latest = conn.execute(
            "SELECT id FROM period_closings WHERE status='closed' ORDER BY period_end DESC LIMIT 1"
        ).fetchone()
        if latest[0] != closing_id:
            raise ac.ValidationError("Buka kembali tahun tertutup paling akhir lebih dulu.")
        current_lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
        if current_lock != closing["effective_lock_date"]:
            raise ac.ValidationError(
                "Kunci periode berubah setelah tutup buku; pembukaan otomatis ditolak agar tidak menghapus kebijakan kunci lain."
            )
        if data.get("date") and ac.iso_date(data["date"]) != closing["period_end"]:
            raise ac.ValidationError("Kebijakan buka kembali memakai tanggal efektif tutup tahun yang sama.")
        reason = ac.text(data.get("reason", ""), "Alasan buka kembali", 500)
        before_lock = closing["previous_lock_date"]
        # This is the explicit, audited owner-only exception: restore only the lock saved by this close.
        conn.execute("UPDATE company SET lock_date=? WHERE id=1", (before_lock,))
        reversal_id = None
        if closing["closing_document_id"]:
            original = conn.execute(
                "SELECT * FROM journal_entries WHERE document_id=? AND state='posted'",
                (closing["closing_document_id"],),
            ).fetchone()
            if not original:
                raise ac.ValidationError("Jurnal tutup buku tidak ditemukan.")
            lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (original["id"],)).fetchall()
            reversal_id = ac.create_document(
                conn,
                actor,
                "reversal",
                closing["period_end"],
                "Buka kembali tahun: " + reason,
                sum(x["credit_minor"] for x in lines),
            )
            ac.post(
                conn,
                reversal_id,
                [(x["account_id"], x["credit_minor"], x["debit_minor"], reason) for x in lines],
                original["id"],
            )
            conn.execute(
                "UPDATE documents SET status='void',reversed_by=? WHERE id=?",
                (reversal_id, closing["closing_document_id"]),
            )
            conn.execute(
                "INSERT INTO document_links VALUES(?,?,'reversal',?)",
                (reversal_id, closing["closing_document_id"], sum(x["debit_minor"] for x in lines)),
            )
        reopening_id = uid()
        conn.execute(
            "INSERT INTO period_reopenings VALUES(?,?,?,?,?,?,?,?)",
            (
                reopening_id,
                closing_id,
                reversal_id,
                closing["period_end"],
                reason,
                before_lock,
                actor["id"],
                now(),
            ),
        )
        conn.execute("UPDATE period_closings SET status='reopened' WHERE id=?", (closing_id,))
        _settings_version(
            conn,
            actor,
            "period.reopen",
            {
                "closing_id": closing_id,
                "reopening_id": reopening_id,
                "previous_lock_date": current_lock,
                "lock_date": before_lock,
                "reason": reason,
            },
        )
        audit(
            conn,
            actor["id"],
            "period.reopened",
            "period_reopening",
            reopening_id,
            {
                "closing_id": closing_id,
                "reversal_id": reversal_id,
                "effective_date": closing["period_end"],
                "reason": reason,
                "restored_lock_date": before_lock,
            },
        )
        ac.remember(conn, actor, "period.reopen", key, data, reopening_id)
        return reopening_id


def closed_doc_ids(conn: sqlite3.Connection) -> set[str]:
    return {
        str(x[0])
        for x in conn.execute(
            "SELECT closing_document_id FROM period_closings WHERE closing_document_id IS NOT NULL UNION SELECT document_id FROM period_reopenings WHERE document_id IS NOT NULL"
        )
    }


def performance_trial_balance(conn: sqlite3.Connection, start: str, end: str) -> list[dict[str, Any]]:
    """Performance excludes close/reopen bookkeeping; position reports must use normal trial_balance."""
    ac.iso_date(start)
    ac.iso_date(end)
    if start > end:
        raise ac.ValidationError("Awal periode harus sebelum akhir periode.")
    excluded = sorted(closed_doc_ids(conn))
    if not excluded:
        return ac.trial_balance(conn, start, end)
    rows = conn.execute(
        """WITH movements AS (
      SELECT l.*,e.effective_date FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id
      WHERE e.state='posted' AND e.effective_date<=? AND e.document_id NOT IN (SELECT value FROM json_each(?))
    ) SELECT a.id,a.code,a.name,a.kind,
      COALESCE(SUM(CASE WHEN m.effective_date<? THEN m.debit_minor-m.credit_minor ELSE 0 END),0) opening,
      COALESCE(SUM(CASE WHEN m.effective_date>=? THEN m.debit_minor ELSE 0 END),0) debit,
      COALESCE(SUM(CASE WHEN m.effective_date>=? THEN m.credit_minor ELSE 0 END),0) credit
      FROM accounts a LEFT JOIN movements m ON m.account_id=a.id GROUP BY a.id ORDER BY a.code""",
        (end, json.dumps(excluded), start, start, start),
    ).fetchall()
    result = [dict(row) for row in rows]
    for row in result:
        row["closing"] = row["opening"] + row["debit"] - row["credit"]
    return result


def list_closings(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(x)
        for x in conn.execute(
            "SELECT c.*,d.number document_number FROM period_closings c LEFT JOIN documents d ON d.id=c.closing_document_id ORDER BY c.period_end DESC,c.created_at DESC"
        )
    ]
