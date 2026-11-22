"""Versioned user-owned reconciliation selections. No new financial posting policy."""

# ruff: noqa: S608 — SQL fragments use fixed side allowlists; IDs/values are bound.
from __future__ import annotations

import hashlib
import re
import sqlite3
from collections.abc import Iterator
from typing import Any

from . import accounting as ac
from . import banking, history
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

SIDES = {
    "statement": ("bank_selection_statements", "statement_line_id"),
    "journal": ("bank_selection_journals", "journal_line_id"),
}
LIMIT = 200


def _fields(data: dict[str, Any], allowed: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Field tindakan pilihan tidak didukung; perusahaan mengikuti sesi.")


def read_account(conn: sqlite3.Connection, account_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT a.* FROM accounts a WHERE a.id=? AND (a.system_role='bank' OR EXISTS(SELECT 1 FROM bank_accounts b WHERE b.account_id=a.id))",
        (account_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Rekening tidak ditemukan pada perusahaan ini.")
    return dict(row)


def _ids(value: Any, *, maximum: int = LIMIT) -> list[str]:
    if (
        not isinstance(value, list)
        or len(value) > maximum
        or any(not isinstance(x, str) or not x or len(x) > 100 for x in value)
        or len(set(value)) != len(value)
    ):
        raise ac.ValidationError(f"Pilihan harus daftar unik dengan maksimum {maximum} baris.")
    return sorted(value)


def _tolerance(value: Any) -> int:
    raw = str(value)
    if not re.fullmatch(r"\d{1,2}", raw) or int(raw) > 31:
        raise ac.ValidationError("Toleransi tanggal harus 0–31 hari.")
    return int(raw)


def get(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    identity: str,
    account_id: str | None = None,
    revision: str | None = None,
) -> dict[str, Any]:
    if not actor["active"]:
        raise AccessDenied("Pengguna tidak aktif.")
    criteria = ""
    values: list[Any] = [identity, actor["id"]]
    if revision is not None:
        if not re.fullmatch(r"[1-9][0-9]{0,8}", revision):
            raise ac.ValidationError("Nomor revisi histori tidak valid.")
        criteria = " AND v.revision=?"
        values.append(int(revision))
    row = conn.execute(
        "SELECT d.account_id,d.user_id,d.created_at draft_created_at,v.* FROM bank_selection_drafts d JOIN bank_selection_versions v ON v.draft_id=d.id JOIN bank_selection_seals s ON s.version_id=v.id WHERE d.id=? AND d.user_id=?"
        + criteria
        + " ORDER BY v.revision DESC LIMIT 1",
        values,
    ).fetchone()
    if not row or account_id is not None and row["account_id"] != account_id:
        raise ac.ValidationError("Draft pilihan tidak ditemukan pada pengguna/rekening ini.")
    result = dict(row)
    result["selections"] = {
        side: [
            x[0]
            for x in conn.execute(
                "SELECT " + column + " FROM " + table + " WHERE version_id=? ORDER BY " + column, (row["id"],)
            )
        ]
        for side, (table, column) in SIDES.items()
    }
    return result


def _open(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any]) -> dict[str, Any]:
    item = get(conn, actor, str(data.get("draft_id") or ""))
    if item["state"] != "open":
        raise ac.ValidationError("Draft sudah ditutup; pilihan tidak dapat diubah.")
    if str(item["revision"]) != str(data.get("expected_revision")):
        raise ac.ValidationError("Pilihan berubah di halaman lain. Muat ulang dan periksa sebelum menyimpan.")
    banking._bank(conn, item["account_id"])
    return item


def rows(conn: sqlite3.Connection, side: str, identities: list[str]) -> list[dict[str, Any]]:
    if side not in SIDES:
        raise ac.ValidationError("Sisi pilihan tidak valid.")
    if not identities:
        return []
    identities = _ids(identities)
    marks = ",".join("?" for _ in identities)
    if side == "statement":
        query = (
            "SELECT s.id,s.account_id,s.effective_date,s.reference label,s.amount_minor,'posted' status,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='statement' AND c.target_id=s.id) matched FROM bank_statement_lines s WHERE s.id IN ("
            + marks
            + ")"
        )
    else:
        query = (
            "SELECT l.id,l.account_id,e.effective_date,d.number label,l.debit_minor-l.credit_minor amount_minor,d.status,EXISTS(SELECT 1 FROM bank_reconciliation_claims c WHERE c.target_kind='journal' AND c.target_id=l.id) matched FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id AND e.state='posted' JOIN documents d ON d.id=e.document_id WHERE l.id IN ("
            + marks
            + ")"
        )
    return [dict(x) for x in conn.execute(query, identities)]


def _eligible(conn: sqlite3.Connection, account_id: str, side: str, identities: list[str]) -> None:
    found = rows(conn, side, identities)
    if len(found) != len(identities) or any(
        x["account_id"] != account_id or x["matched"] or x["status"] != "posted" for x in found
    ):
        raise ac.ValidationError(
            "Ada baris tidak tersedia, berbeda rekening, telah dibalik, atau sudah dicocokkan. Muat ulang kandidat."
        )


def _version(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    draft_id: str,
    revision: int,
    selections: dict[str, list[str]],
    *,
    action: str,
    tolerance: int,
    state: str = "open",
    match_id: str | None = None,
    reason: str = "",
) -> str:
    identity = uid()
    for value in selections.values():
        _ids(value)
    conn.execute(
        "INSERT INTO bank_selection_versions VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (
            identity,
            draft_id,
            revision,
            state,
            action,
            tolerance,
            match_id,
            reason,
            actor["id"],
            actor["name"],
            now(),
        ),
    )
    for side, (table, column) in SIDES.items():
        for item in selections[side]:
            conn.execute("INSERT INTO " + table + "(version_id," + column + ") VALUES(?,?)", (identity, item))
    conn.execute("INSERT INTO bank_selection_seals VALUES(?)", (identity,))
    audit(
        conn,
        actor["id"],
        "bank.selection." + action,
        "bank_selection",
        draft_id,
        {
            "revision": revision,
            "statement_count": len(selections["statement"]),
            "journal_count": len(selections["journal"]),
            "match_id": match_id,
        },
    )
    return draft_id


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(data, {"account_id", "date_tolerance_days"})
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.selection.create", key, data):
            return result
        account_id = str(data.get("account_id") or "")
        banking._bank(conn, account_id)
        tolerance = _tolerance(data.get("date_tolerance_days", "3"))
        identity = uid()
        conn.execute(
            "INSERT INTO bank_selection_drafts VALUES(?,?,?,?)", (identity, account_id, actor["id"], now())
        )
        _version(
            conn, actor, identity, 1, {"statement": [], "journal": []}, action="created", tolerance=tolerance
        )
        ac.remember(conn, actor, "bank.selection.create", key, data, identity)
        return identity


def update(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(
        data,
        {
            "draft_id",
            "expected_revision",
            "action",
            "side",
            "visible_ids",
            "selected_ids",
            "target_id",
            "date_tolerance_days",
            "reason",
        },
    )
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.selection.update", key, data):
            return result
        item = _open(conn, actor, data)
        action = data.get("action")
        selected = item["selections"]
        tolerance = item["date_tolerance_days"]
        state = "open"
        reason = ""
        if action == "selection":
            side = data.get("side")
            if not isinstance(side, str) or side not in SIDES:
                raise ac.ValidationError("Sisi pilihan tidak valid.")
            visible = _ids(data.get("visible_ids"), maximum=100)
            picks = _ids(data.get("selected_ids"), maximum=100)
            if not set(picks) <= set(visible):
                raise ac.ValidationError("Pilihan harus berasal dari halaman yang dikirim.")
            _eligible(conn, item["account_id"], side, visible)
            selected[side] = sorted((set(selected[side]) - set(visible)) | set(picks))
            _ids(selected[side])
        elif action == "removed":
            side = data.get("side")
            if not isinstance(side, str) or side not in SIDES or data.get("target_id") not in selected[side]:
                raise ac.ValidationError("Baris terpilih tidak ditemukan.")
            selected[side] = [x for x in selected[side] if x != data["target_id"]]
        elif action == "cleared":
            selected = {"statement": [], "journal": []}
        elif action == "settings":
            tolerance = _tolerance(data.get("date_tolerance_days"))
        elif action == "cancelled":
            state = "cancelled"
            reason = ac.text(data.get("reason", ""), "Alasan pembatalan", 500)
        else:
            raise ac.ValidationError("Tindakan draft tidak valid.")
        result = _version(
            conn,
            actor,
            item["draft_id"],
            item["revision"] + 1,
            selected,
            action=action,
            tolerance=tolerance,
            state=state,
            reason=reason,
        )
        ac.remember(conn, actor, "bank.selection.update", key, data, result)
        return result


def finalize(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(data, {"draft_id", "expected_revision"})
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.selection.finalize", key, data):
            return result
        item = _open(conn, actor, data)
        match = banking.reconcile(
            conn,
            actor,
            {
                "statement_ids": item["selections"]["statement"],
                "journal_line_ids": item["selections"]["journal"],
                "date_tolerance_days": str(item["date_tolerance_days"]),
            },
            hashlib.sha256(("selection-finalize:" + key).encode()).hexdigest(),
        )
        _version(
            conn,
            actor,
            item["draft_id"],
            item["revision"] + 1,
            item["selections"],
            action="finalized",
            tolerance=item["date_tolerance_days"],
            state="finalized",
            match_id=match,
        )
        ac.remember(conn, actor, "bank.selection.finalize", key, data, match)
        return match


def draft_records(conn: sqlite3.Connection, actor: sqlite3.Row, account_id: str) -> Iterator[dict[str, Any]]:
    read_account(conn, account_id)
    query = "SELECT d.id,d.created_at,v.state,v.revision,v.match_id FROM bank_selection_drafts d JOIN bank_selection_versions v ON v.draft_id=d.id JOIN bank_selection_seals s ON s.version_id=v.id WHERE d.account_id=? AND d.user_id=? AND v.revision=(SELECT MAX(x.revision) FROM bank_selection_versions x JOIN bank_selection_seals z ON z.version_id=x.id WHERE x.draft_id=d.id)"
    yield from history.iter_sql(conn, query, [account_id, actor["id"]], "d.created_at DESC,d.id")


def version_records(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> Iterator[dict[str, Any]]:
    get(conn, actor, identity)
    query = "SELECT v.*, (SELECT COUNT(*) FROM bank_selection_statements s WHERE s.version_id=v.id) statement_count,(SELECT COUNT(*) FROM bank_selection_journals j WHERE j.version_id=v.id) journal_count FROM bank_selection_versions v JOIN bank_selection_seals z ON z.version_id=v.id WHERE v.draft_id=?"
    yield from history.iter_sql(conn, query, [identity], "v.revision DESC")
