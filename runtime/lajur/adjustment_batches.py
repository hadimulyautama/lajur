"""Atomic multi-product stock adjustments over immutable, linked child operations."""

from __future__ import annotations

import json
import sqlite3
from math import gcd
from typing import Any

from . import accounting as ac
from . import adjustment_uploads, configuration, document_snapshots, inventory, inventory_metadata
from .db import audit, now, transaction, uid
from .security import require_role

HEADER = {"warehouse_id", "date", "description", "offset_account_id", *inventory_metadata.FIELDS}


def parent(conn: sqlite3.Connection, operation_id: str) -> str | None:
    row = conn.execute(
        "SELECT batch_id FROM inventory_adjustment_batch_lines WHERE operation_id=?", (operation_id,)
    ).fetchone()
    return row[0] if row else None


def _parsed_lines(conn: sqlite3.Connection, raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise ac.ValidationError("Kelompok penyesuaian wajib berisi 1–50 baris produk.")
    output = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict) or set(item) - {
            "product_id",
            "quantity",
            "unit_name",
            "direction",
            "value",
        }:
            raise ac.ValidationError("Field baris penyesuaian tidak valid.")
        product_id = ac.text(item.get("product_id", ""), "Produk", 100)
        if product_id in seen:
            raise ac.ValidationError("Produk harus unik dalam satu kelompok penyesuaian.")
        seen.add(product_id)
        unit = ac.text(item.get("unit_name") or "", "Satuan", 40, False)
        amount = inventory.parse_quantity(item.get("quantity"))
        base = inventory.quantity_in_base(conn, product_id, item.get("quantity"), unit)
        direction = item.get("direction")
        if not isinstance(direction, str) or direction not in {"in", "out"}:
            raise ac.ValidationError("Pilih arah masuk/keluar pada setiap baris.")
        value = item.get("value")
        if direction == "in":
            ac.money(value)
        elif value is not None and value != "":
            raise ac.ValidationError("Nilai keluar dihitung server; kosongkan nilai input baris keluar.")
        product = conn.execute("SELECT unit FROM products WHERE id=?", (product_id,)).fetchone()
        inventory.inventory_account(conn, product_id)
        divisor = gcd(base, amount)
        output.append(
            {
                "product_id": product_id,
                "base_milli": base,
                "input_quantity": str(item["quantity"]).strip(),
                "input_unit": unit or product[0],
                "direction": direction,
                "value": value,
                "conversion": {"numerator": base // divisor, "denominator": amount // divisor},
            }
        )
    return output


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    if set(data) - HEADER - {"lines", "upload_id"}:
        raise ac.ValidationError("Field kelompok tidak didukung; perusahaan mengikuti sesi.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "inventory.adjustment.batch", key, data):
            return previous
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        warehouse = ac.text(data.get("warehouse_id", ""), "Gudang", 100)
        inventory._warehouse(conn, warehouse)
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        lines = _parsed_lines(conn, data.get("lines"))
        children = []
        for line in lines:
            operation = inventory.adjust_stock(
                conn,
                actor,
                {
                    **{name: data[name] for name in HEADER if name in data},
                    "warehouse_id": warehouse,
                    "date": effective,
                    "description": description,
                    "product_id": line["product_id"],
                    "quantity": decimal(line["base_milli"], 1000),
                    "direction": line["direction"],
                    "value": line["value"],
                },
                uid(),
            )
            children.append((operation, line))
        first = inventory_metadata.get(conn, children[0][0])
        assert first is not None
        common = {
            name: first[name]
            for name in [
                "reference",
                "responsible_user_id",
                "responsible_name",
                "performed_by_user_id",
                "performed_by_name",
                "policy_revision",
                "tags",
                "warehouse_name",
            ]
        }
        number = configuration.next_document_number(conn, "inventory_adjustment_batch", "ADJ")
        while conn.execute(
            "SELECT 1 FROM inventory_adjustment_batches WHERE number=?",
            (number,),
        ).fetchone():
            number = configuration.next_document_number(conn, "inventory_adjustment_batch", "ADJ")
        identity = uid()
        conn.execute(
            "INSERT INTO inventory_adjustment_batches VALUES(?,?,?,?,?,?,?,?,?)",
            (
                identity,
                number,
                warehouse,
                effective,
                description,
                json.dumps(common, ensure_ascii=False, sort_keys=True),
                json.dumps(document_snapshots.current_company(conn), ensure_ascii=False, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for sequence, (operation, line) in enumerate(children, 1):
            conn.execute(
                "INSERT INTO inventory_adjustment_batch_lines VALUES(?,?,?,?,?,?)",
                (
                    operation,
                    identity,
                    sequence,
                    line["input_quantity"],
                    line["input_unit"],
                    json.dumps(line["conversion"], sort_keys=True),
                ),
            )
        if data.get("upload_id"):
            adjustment_uploads.link(conn, actor, data["upload_id"], key, identity)
        audit(
            conn,
            actor["id"],
            "inventory.adjustment.batch",
            "adjustment_batch",
            identity,
            {"number": number, "operations": [x[0] for x in children], "atomic": True},
        )
        ac.remember(conn, actor, "inventory.adjustment.batch", key, data, identity)
        return identity


def decimal(amount: int, scale: int = 100) -> str:
    return f"{amount // scale}.{amount % scale:0{len(str(scale)) - 1}d}"


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM inventory_adjustment_batches WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Kelompok penyesuaian tidak ditemukan pada perusahaan aktif.")
    item = dict(row)
    item["metadata"] = json.loads(item["metadata_json"])
    item["company"] = json.loads(item["company_snapshot_json"])
    lines = []
    for raw in conn.execute(
        "SELECT * FROM inventory_adjustment_batch_lines WHERE batch_id=? ORDER BY sequence", (identity,)
    ):
        line = dict(raw)
        operation = inventory.operation_detail(conn, line["operation_id"])
        if operation["kind"] != "adjustment" or len(operation["movements"]) != 1:
            raise ac.ValidationError("Relasi mutasi kelompok penyesuaian tidak konsisten.")
        movement = operation["movements"][0]
        if movement["warehouse_id"] != item["warehouse_id"]:
            raise ac.ValidationError("Gudang mutasi tidak cocok dengan kelompok.")
        meta = operation["metadata"]
        product = (
            json.loads(meta["product_snapshot_json"])
            if meta
            else {"sku": movement["sku"], "name": movement["name"]}
        )
        lines.append(
            {
                **line,
                "operation": operation,
                "movement": movement,
                "product": product,
                "conversion": json.loads(line["conversion_snapshot_json"]),
            }
        )
    item["lines"] = lines
    item["value_in_minor"] = sum(
        x["movement"]["value_minor"] for x in lines if x["movement"]["direction"] == "in"
    )
    item["value_out_minor"] = sum(
        x["movement"]["value_minor"] for x in lines if x["movement"]["direction"] == "out"
    )
    correction = conn.execute(
        "SELECT * FROM inventory_adjustment_batch_corrections WHERE batch_id=?", (identity,)
    ).fetchone()
    item["correction"] = dict(correction) if correction else None
    item["status"] = correction["mode"] if correction else "posted"
    return item


def state(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    item = get(conn, identity)
    balances = []
    for line in item["lines"]:
        product = line["movement"]["product_id"]
        warehouse = item["warehouse_id"]
        latest = conn.execute(
            "SELECT id,operation_id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
            (product, warehouse),
        ).fetchone()
        balance = inventory.balance(conn, product, warehouse)
        balances.append(
            {
                "product_id": product,
                **balance,
                "latest_movement_id": latest["id"] if latest else None,
                "latest_operation_id": latest["operation_id"] if latest else None,
            }
        )
    return {"batch_id": identity, "balances": balances}


def options(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    item = get(conn, identity)
    current = state(conn, identity)
    reasons = []
    stocktake = conn.execute("SELECT id FROM inventory_stocktakes WHERE batch_id=?", (identity,)).fetchone()
    if stocktake:
        reasons.append("Selisih berasal dari count fisik; koreksi dengan count ulang pada keadaan terkini.")
    if item["correction"]:
        reasons.append("Kelompok sudah mempunyai koreksi; gunakan kelompok pengganti yang aktif.")
    lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
    if lock and item["effective_date"] <= lock:
        reasons.append("Periode sumber terkunci; hanya delta baru pada periode terbuka.")
    for line, balance in zip(item["lines"], current["balances"], strict=True):
        operation = line["operation"]
        journal = operation["journal_document_id"]
        if operation["reversal"] or balance["latest_operation_id"] != operation["id"]:
            reasons.append("Ada pembalik/mutasi berikutnya; sejarah biaya tidak direstate.")
        if (
            conn.execute(
                "SELECT 1 FROM documents WHERE id=? AND source_system<>'synthetic'", (journal,)
            ).fetchone()
            or conn.execute(
                "SELECT 1 FROM source_mappings WHERE target_id IN(?,?) AND posting_authority='historical_ledger'",
                (operation["id"], journal),
            ).fetchone()
        ):
            reasons.append("Arsip historis tidak dibalik atau direplay otomatis.")
    return {
        "item": item,
        "state": current,
        "state_hash": ac.canonical(current),
        "can_correct": not item["correction"] and not stocktake,
        "can_replace_void": not reasons,
        "reasons": list(dict.fromkeys(reasons)),
    }


def correct(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    if set(data) - {
        "upload_id",
        "mode",
        "date",
        "reason",
        "description",
        "lines",
        "expected_state_hash",
        "offset_account_id",
        *inventory_metadata.FIELDS,
    }:
        raise ac.ValidationError("Field koreksi kelompok tidak didukung.")
    payload = {"batch_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "inventory.adjustment.batch.correct", key, payload):
            return previous
        current = options(conn, identity)
        item = current["item"]
        mode = data.get("mode")
        if mode == "void" and data.get("upload_id"):
            raise ac.ValidationError(
                "Void mempertahankan bukti sumber; unggahan baru memerlukan kelompok pengganti atau delta."
            )
        if mode not in {"replace", "void", "compensate"}:
            raise ac.ValidationError("Pilih replace, void atau compensate.")
        if not current["can_correct"] or mode != "compensate" and not current["can_replace_void"]:
            raise ac.ValidationError(" ".join(current["reasons"]))
        if data.get("expected_state_hash") != current["state_hash"]:
            raise ac.ValidationError("Saldo sumber berubah; muat ulang form koreksi.")
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < item["effective_date"]:
            raise ac.ValidationError("Tanggal koreksi tidak boleh mendahului sumber.")
        reason = ac.text(data.get("reason", ""), "Alasan koreksi", 500)
        old_directions = {x["movement"]["product_id"]: x["movement"]["direction"] for x in item["lines"]}
        parsed = _parsed_lines(conn, data.get("lines")) if mode != "void" else []
        if mode == "replace":
            for line in parsed:
                if (
                    line.get("product_id") in old_directions
                    and line.get("direction") != old_directions[line["product_id"]]
                ):
                    raise ac.ValidationError(
                        "Perubahan arah produk sumber memerlukan void lalu kelompok baru."
                    )
        reversals = []
        if mode != "compensate":
            for line in reversed(item["lines"]):
                reversals.append(
                    inventory.reverse_operation(
                        conn,
                        actor,
                        {"operation_id": line["operation_id"], "date": effective, "reason": reason},
                        uid(),
                        batch_id=identity,
                    )
                )
        replacement = None
        if mode != "void":
            metadata = item["metadata"]
            base = {name: metadata.get(name, "") for name in inventory_metadata.FIELDS - {"tag_ids"}}
            base["tag_ids"] = [t["tag_id"] for t in metadata["tags"]]
            replacement = create(
                conn,
                actor,
                {
                    "warehouse_id": item["warehouse_id"],
                    "date": effective,
                    "description": data.get("description") or "Koreksi kelompok: " + reason,
                    "lines": data.get("lines"),
                    "offset_account_id": data.get("offset_account_id"),
                    **base,
                    **{name: data[name] for name in inventory_metadata.FIELDS if name in data},
                },
                uid(),
            )
        if data.get("upload_id") and replacement:
            adjustment_uploads.link(conn, actor, data["upload_id"], key, replacement)
        after = state(conn, identity)
        correction_id = uid()
        conn.execute(
            "INSERT INTO inventory_adjustment_batch_corrections VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                correction_id,
                identity,
                mode,
                replacement,
                effective,
                reason,
                json.dumps(current["state"], sort_keys=True),
                json.dumps(after, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for reversal in reversals:
            conn.execute(
                "INSERT INTO inventory_adjustment_batch_reversals VALUES(?,?)", (correction_id, reversal)
            )
        audit(
            conn,
            actor["id"],
            "inventory.adjustment.batch.correct",
            "adjustment_batch",
            identity,
            {
                "correction_id": correction_id,
                "mode": mode,
                "replacement": replacement,
                "reversals": reversals,
                "reason": reason,
            },
        )
        ac.remember(conn, actor, "inventory.adjustment.batch.correct", key, payload, correction_id)
        return correction_id
