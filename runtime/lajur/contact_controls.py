"""Future contact AR/AP mappings and immutable source-used control entries."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from . import configuration as cfg
from .db import audit, now, transaction, uid
from .security import require_role


def _role(side: str) -> str:
    if side not in {"sale", "purchase"}:
        raise ac.ValidationError("Sisi kontrol kontak tidak dikenal.")
    return "receivable" if side == "sale" else "payable"


def control_ids(conn: sqlite3.Connection, side: str | None = None) -> set[str]:
    roles = {_role(side)} if side else {"receivable", "payable"}
    return {
        str(row[0])
        for row in conn.execute(
            "SELECT account_id FROM contact_control_accounts WHERE (? IS NULL OR side=?)", (side, side)
        )
    } | {
        str(row["id"])
        for row in conn.execute("SELECT id,system_role FROM accounts")
        if row["system_role"] in roles
    }


def get_mapping(conn: sqlite3.Connection, contact_id: str) -> dict[str, Any]:
    contact = cfg.get_master(conn, "contacts", contact_id)
    row = conn.execute("SELECT * FROM contact_control_mappings WHERE contact_id=?", (contact_id,)).fetchone()
    return {
        "contact_id": contact_id,
        "contact_name": contact["name"],
        "revision": row["revision"] if row else 0,
        "receivable_account_id": row["receivable_account_id"] if row else None,
        "payable_account_id": row["payable_account_id"] if row else None,
    }


def _validate_account(conn: sqlite3.Connection, identity: str, side: str) -> None:
    role = _role(side)
    account = ac.account(conn, identity, "asset" if side == "sale" else "liability")
    registered = conn.execute(
        "SELECT side FROM contact_control_accounts WHERE account_id=?", (identity,)
    ).fetchone()
    if registered:
        if registered[0] != side:
            raise ac.ValidationError("Akun kontrol sudah dipakai pada sisi lain.")
        return
    if account["system_role"] == role:
        return
    if (
        account["system_role"]
        or identity in ac.subledger_control_accounts(conn)
        or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (identity,)).fetchone()
    ):
        raise ac.ValidationError("Akun AR/AP khusus harus terpisah dari bank dan kontrol modul lain.")
    if conn.execute("SELECT 1 FROM journal_lines WHERE account_id=? LIMIT 1", (identity,)).fetchone():
        raise ac.ValidationError(
            "Akun tujuan sudah memiliki histori tanpa kontrol kontak ini; pilih akun khusus kosong. Saldo tidak dipindahkan otomatis."
        )


def set_mapping(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    if set(data) - {"contact_id", "receivable_account_id", "payable_account_id", "revision"}:
        raise ac.ValidationError("Field mapping kontak tidak dikenal; tenant ditentukan sesi.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "contact.control_mapping", key, data):
            return previous
        contact_id = str(data.get("contact_id", ""))
        cfg.assert_master_active(conn, "contacts", contact_id)
        contact = cfg.get_master(conn, "contacts", contact_id)
        old = get_mapping(conn, contact_id)
        if str(data.get("revision")) != str(old["revision"]):
            raise ac.ValidationError("Mapping kontak telah berubah; muat ulang revisi terbaru.")
        values = {
            field: str(data.get(field) or "") or None
            for field in ["receivable_account_id", "payable_account_id"]
        }
        for side, field, expected in [
            ("sale", "receivable_account_id", "customer"),
            ("purchase", "payable_account_id", "vendor"),
        ]:
            identity = values[field]
            if identity:
                if contact["kind"] != expected:
                    raise ac.ValidationError(
                        "Mapping piutang hanya untuk pelanggan dan utang hanya untuk vendor."
                    )
                _validate_account(conn, identity, side)
                if identity != ac.system_account(conn, _role(side)):
                    conn.execute(
                        "INSERT OR IGNORE INTO contact_control_accounts VALUES(?,?,?,?)",
                        (identity, side, actor["id"], now()),
                    )
                    conn.execute(
                        "UPDATE accounts SET system_role=? WHERE id=? AND system_role IS NULL",
                        ("contact_" + _role(side) + ":" + identity, identity),
                    )
        revision, version = old["revision"] + 1, uid()
        conn.execute(
            "INSERT INTO contact_control_mappings VALUES(?,?,?,?,?,?) ON CONFLICT(contact_id) DO UPDATE SET revision=excluded.revision,receivable_account_id=excluded.receivable_account_id,payable_account_id=excluded.payable_account_id,updated_by=excluded.updated_by,updated_at=excluded.updated_at",
            (
                contact_id,
                revision,
                values["receivable_account_id"],
                values["payable_account_id"],
                actor["id"],
                now(),
            ),
        )
        conn.execute(
            "INSERT INTO contact_control_versions VALUES(?,?,?,?,?,?,?)",
            (
                version,
                contact_id,
                revision,
                values["receivable_account_id"],
                values["payable_account_id"],
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "contact.control_mapping.updated",
            "contact",
            contact_id,
            {"revision": revision, **values, "future_documents_only": True},
        )
        ac.remember(conn, actor, "contact.control_mapping", key, data, version)
        return version


def selection(conn: sqlite3.Connection, contact_id: str, side: str) -> dict[str, Any]:
    role = _role(side)
    mapping = get_mapping(conn, contact_id)
    identity = mapping[role + "_account_id"] or ac.system_account(conn, role)
    _validate_account(conn, identity, side)
    return {
        "account_id": identity,
        "role": role,
        "mapping_revision": mapping["revision"],
        "contact_id": contact_id,
    }


def save_entry(
    conn: sqlite3.Connection,
    document_id: str,
    account_id: str,
    role: str,
    signed_minor: int,
    source_id: str | None = None,
    revision: int = 0,
) -> None:
    if not conn.in_transaction or type(signed_minor) is not int or not signed_minor:
        raise ac.ValidationError(
            "Snapshot kontrol harus disimpan dalam transaksi posting dengan nominal integer bukan nol."
        )
    ac.account(conn, account_id)
    conn.execute(
        "INSERT INTO trade_control_entries VALUES(?,?,?,?,?,?,?,?)",
        (uid(), document_id, account_id, role, signed_minor, source_id, revision, now()),
    )


def document_control(conn: sqlite3.Connection, document_id: str, role: str | None = None) -> str:
    doc = conn.execute("SELECT * FROM trade_documents WHERE id=?", (document_id,)).fetchone()
    if not doc:
        raise ac.ValidationError("Dokumen kontrol tidak ditemukan pada perusahaan aktif.")
    role = role or _role(doc["side"])
    entries = conn.execute(
        "SELECT DISTINCT account_id FROM trade_control_entries WHERE trade_document_id=? AND role=?",
        (document_id, role),
    ).fetchall()
    if len(entries) == 1:
        return str(entries[0][0])
    if entries:
        raise ac.ValidationError(
            "Dokumen memiliki beberapa akun kontrol; gunakan alokasi sumber masing-masing."
        )
    # Legacy records remain untouched. Infer only a role-consistent account that
    # is actually present in the original posted journal, never today's contact map.
    candidates = (
        control_ids(conn, doc["side"])
        if role in {"receivable", "payable"}
        else {ac.system_account(conn, role)}
    )
    found = {
        str(row[0])
        for row in conn.execute(
            "SELECT DISTINCT l.account_id FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=? AND e.state='posted'",
            (doc["ledger_document_id"],),
        )
        if row[0] in candidates
    }
    if len(found) != 1:
        raise ac.ValidationError("Akun kontrol historis tidak dapat ditentukan secara unik dari jurnal asal.")
    return next(iter(found))


def reverse_entries(conn: sqlite3.Connection, original_id: str, reversal_id: str) -> None:
    for row in conn.execute(
        "SELECT * FROM trade_control_entries WHERE trade_document_id=?", (original_id,)
    ).fetchall():
        save_entry(
            conn,
            reversal_id,
            row["account_id"],
            row["role"],
            -row["signed_minor"],
            original_id,
            row["mapping_revision"],
        )


def entries(conn: sqlite3.Connection, document_id: str) -> list[dict[str, Any]]:
    if not conn.execute("SELECT 1 FROM trade_documents WHERE id=?", (document_id,)).fetchone():
        raise ac.ValidationError("Dokumen tidak ditemukan pada perusahaan aktif.")
    return [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM trade_control_entries WHERE trade_document_id=? ORDER BY id", (document_id,)
        )
    ]
