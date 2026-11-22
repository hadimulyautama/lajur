"""Immutable adjustment corrections, with no historical Averaging reconstruction.

Source edit/delete controls are observed; their destructive/recalculation semantics
are unverified. Local policy uses exact latest-operation reversal + replacement,
or an explicitly new open-period adjustment when downstream history must remain.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import inventory, inventory_metadata
from .db import audit, now, transaction, uid
from .security import require_role


def _original(conn: sqlite3.Connection, operation_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    original = inventory.operation_detail(conn, operation_id)
    if original.get("batch_id"):
        raise ac.ValidationError("Mutasi adalah bagian kelompok; gunakan koreksi seluruh kelompok.")
    if original["kind"] != "adjustment" or len(original["movements"]) != 1:
        raise ac.ValidationError(
            "Koreksi ini hanya untuk penyesuaian stok satu produk/gudang; gunakan modul asal untuk transaksi lain."
        )
    return original, original["movements"][0]


def _archive(conn: sqlite3.Connection, original: dict[str, Any]) -> bool:
    journal = original["journal_document_id"]
    source = conn.execute("SELECT source_system FROM documents WHERE id=?", (journal,)).fetchone()
    mapped = conn.execute(
        "SELECT 1 FROM source_mappings WHERE target_id IN (?,?) AND posting_authority='historical_ledger' LIMIT 1",
        (original["id"], journal),
    ).fetchone()
    return bool(mapped or (source and source[0] != "synthetic"))


def correction_options(conn: sqlite3.Connection, operation_id: str) -> dict[str, Any]:
    original, movement = _original(conn, operation_id)
    current = inventory.balance(conn, movement["product_id"], movement["warehouse_id"])
    latest = conn.execute(
        "SELECT operation_id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
        (movement["product_id"], movement["warehouse_id"]),
    ).fetchone()
    existing = conn.execute(
        "SELECT id FROM inventory_corrections WHERE original_operation_id=?", (operation_id,)
    ).fetchone()
    lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
    archived = _archive(conn, original)
    reasons = []
    if existing or original["reversal"]:
        reasons.append("Operasi ini telah dikoreksi/dibalik; koreksi operasi pengganti yang masih aktif.")
    if archived:
        reasons.append(
            "Posting berasal dari arsip historis; jurnal/biaya asli tidak direplay atau dibalik otomatis."
        )
    if lock and original["effective_date"] <= lock:
        reasons.append("Periode sumber terkunci; gunakan koreksi periode terbuka tanpa mengubah sejarah.")
    if not latest or latest[0] != operation_id:
        reasons.append("Ada mutasi berikutnya; perhitungan ulang biaya historis tidak dilakukan.")
    offset = None
    if original["journal_document_id"]:
        row = conn.execute(
            "SELECT l.account_id FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=? AND l.account_id<>? LIMIT 1",
            (original["journal_document_id"], inventory.inventory_account(conn, movement["product_id"])),
        ).fetchone()
        offset = row[0] if row else None
    return {
        "original": original,
        "movement": movement,
        "current": current,
        "can_replace_or_void": not reasons,
        "can_compensate": not existing and not original["reversal"],
        "reasons": reasons,
        "existing_id": existing[0] if existing else None,
        "archived": archived,
        "offset_account_id": offset,
    }


def _expected(data: dict[str, Any], current: dict[str, Any]) -> None:
    for request, field in [
        ("expected_quantity_milli", "quantity_milli"),
        ("expected_value_minor", "value_minor"),
    ]:
        value = str(data.get(request, ""))
        if not value.isascii() or not value.isdigit() or len(value) > 18 or int(value) != current[field]:
            raise ac.ValidationError(
                "Saldo stok berubah atau snapshot form tidak valid. Muat ulang koreksi sebelum menyimpan."
            )


def _snapshot(conn: sqlite3.Connection, original: dict[str, Any]) -> dict[str, Any]:
    snapshot = {key: value for key, value in original.items() if key != "reversal"}
    document = conn.execute(
        "SELECT * FROM documents WHERE id=?", (original["journal_document_id"],)
    ).fetchone()
    snapshot["document"] = dict(document) if document else None
    journal = conn.execute(
        "SELECT * FROM journal_entries WHERE document_id=?", (original["journal_document_id"],)
    ).fetchone()
    snapshot["journal"] = dict(journal) if journal else None
    snapshot["journal_lines"] = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM journal_lines WHERE entry_id=? ORDER BY id", (journal["id"] if journal else None,)
        )
    ]
    snapshot["source_mappings"] = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM source_mappings WHERE target_id IN (?,?)",
            (original["id"], original["journal_document_id"]),
        )
    ]
    return snapshot


def correct_adjustment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    allowed = {
        "operation_id",
        "mode",
        "date",
        "reason",
        "description",
        "quantity",
        "value",
        "direction",
        "offset_account_id",
        "expected_quantity_milli",
        "expected_value_minor",
        *inventory_metadata.FIELDS,
    }
    if set(data) - allowed:
        raise ac.ValidationError(
            "Field koreksi tidak didukung; perusahaan dan produk berasal dari operasi yang diotorisasi."
        )
    with transaction(conn):
        if previous := ac.replay(conn, actor, "inventory.correction", key, data):
            return previous
        operation_id = str(data.get("operation_id", ""))
        options = correction_options(conn, operation_id)
        original, movement = options["original"], options["movement"]
        if not options["can_compensate"]:
            raise ac.ValidationError(options["reasons"][0])
        mode = str(data.get("mode", ""))
        if mode not in {"replace", "void", "compensate"}:
            raise ac.ValidationError("Pilih penggantian, pembatalan, atau koreksi periode terbuka.")
        if mode != "compensate" and not options["can_replace_or_void"]:
            raise ac.ValidationError(" ".join(options["reasons"]))
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < original["effective_date"]:
            raise ac.ValidationError("Koreksi tidak boleh mendahului operasi asal.")
        reason = ac.text(data.get("reason", ""), "Alasan koreksi", 500)
        description = ac.text(data.get("description") or "Koreksi stok: " + reason, "Keterangan", 500)
        _expected(data, options["current"])
        raw = _snapshot(conn, original)
        reversal_id, replacement_id = None, None
        if mode != "compensate":
            reversal_id = inventory.reverse_operation(
                conn, actor, {"operation_id": operation_id, "date": effective, "reason": reason}, uid()
            )
        if mode != "void":
            direction = str(data.get("direction", movement["direction"]))
            if mode == "replace" and direction != movement["direction"]:
                raise ac.ValidationError(
                    "Arah pengganti harus sama dengan operasi asal; gunakan pembatalan lalu penyesuaian baru untuk perubahan arah."
                )
            replacement_id = inventory.adjust_stock(
                conn,
                actor,
                {
                    "product_id": movement["product_id"],
                    "warehouse_id": movement["warehouse_id"],
                    "date": effective,
                    "direction": direction,
                    "quantity": data.get("quantity"),
                    "value": data.get("value"),
                    "offset_account_id": data.get("offset_account_id") or options["offset_account_id"],
                    "description": description,
                    **inventory_metadata.correction_values(conn, operation_id, data),
                },
                uid(),
            )
        after = inventory.balance(conn, movement["product_id"], movement["warehouse_id"])
        identity = uid()
        policy = "current_period_no_restatement" if mode == "compensate" else "latest_exact_reverse_replace"
        conn.execute(
            "INSERT INTO inventory_corrections VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                operation_id,
                mode,
                effective,
                reason,
                reversal_id,
                replacement_id,
                json.dumps(raw, ensure_ascii=False, sort_keys=True),
                json.dumps(options["current"], ensure_ascii=False, sort_keys=True),
                json.dumps(after, ensure_ascii=False, sort_keys=True),
                policy,
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "inventory.corrected",
            "inventory_operation",
            operation_id,
            {
                "correction_id": identity,
                "mode": mode,
                "policy": policy,
                "reversal_id": reversal_id,
                "replacement_id": replacement_id,
                "raw_history_preserved": True,
                "historical_cost_recalculated": False,
            },
        )
        ac.remember(conn, actor, "inventory.correction", key, data, identity)
        return identity


def get_correction(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM inventory_corrections WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Koreksi tidak ditemukan pada perusahaan ini.")
    result = dict(row)
    for field in ["original_snapshot", "before_snapshot", "after_snapshot"]:
        result[field] = json.loads(result.pop(field + "_json"))
    return result


def list_corrections(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        get_correction(conn, row[0])
        for row in conn.execute("SELECT id FROM inventory_corrections ORDER BY created_at DESC,id")
    ]
