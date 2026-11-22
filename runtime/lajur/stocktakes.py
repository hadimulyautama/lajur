"""Immutable physical counts and atomically linked difference adjustments."""

from __future__ import annotations

import json
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import accounting as ac
from . import adjustment_batches as batches
from . import adjustment_uploads as uploads
from . import configuration, document_snapshots, inventory, inventory_metadata
from .db import audit, now, transaction, uid
from .security import require_role

HEADER = {"warehouse_id", "date", "description", "offset_account_id", *inventory_metadata.FIELDS}


def state(conn: sqlite3.Connection, warehouse_id: str, products: list[str]) -> dict[str, Any]:
    inventory._warehouse(conn, warehouse_id)
    if (
        not isinstance(products, list)
        or not 1 <= len(products) <= 50
        or any(not isinstance(x, str) for x in products)
        or len(set(products)) != len(products)
    ):
        raise ac.ValidationError("Pilih 1–50 produk inventori unik untuk dihitung.")
    rows = []
    for identity in sorted(products):
        configuration.assert_master_active(conn, "products", identity)
        product = conn.execute("SELECT id,sku,name,unit FROM products WHERE id=?", (identity,)).fetchone()
        if not product:
            raise ac.ValidationError("Produk perhitungan tidak ditemukan.")
        balance = inventory.balance(conn, identity, warehouse_id)
        latest = conn.execute(
            "SELECT id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
            (identity, warehouse_id),
        ).fetchone()
        conversions = [
            dict(x)
            for x in conn.execute(
                "SELECT * FROM inventory_unit_conversions WHERE product_id=? ORDER BY id", (identity,)
            )
        ]
        rows.append(
            {
                "product": dict(product),
                "balance": balance,
                "latest_movement_id": latest[0] if latest else None,
                "conversions": conversions,
            }
        )
    return {"warehouse_id": warehouse_id, "products": rows}


def preview(conn: sqlite3.Connection, warehouse_id: str, products: list[str]) -> dict[str, Any]:
    data = state(conn, warehouse_id, products)
    return {"state": data, "state_hash": ac.canonical(data)}


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    if set(data) - HEADER - {"lines", "expected_state_hash", "previous_stocktake_id", "upload_id"}:
        raise ac.ValidationError("Field perhitungan tidak didukung; perusahaan mengikuti sesi.")
    raw = data.get("lines")
    if (
        not isinstance(raw, list)
        or not 1 <= len(raw) <= 50
        or any(
            not isinstance(x, dict) or set(x) - {"product_id", "actual_quantity", "unit_name", "value"}
            for x in raw
        )
    ):
        raise ac.ValidationError("Baris perhitungan tidak valid; maksimal 50 produk.")
    products = [ac.text(x.get("product_id", ""), "Produk", 100) for x in raw]
    with transaction(conn):
        if old := ac.replay(conn, actor, "inventory.stocktake", key, data):
            return old
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        warehouse = ac.text(data.get("warehouse_id", ""), "Gudang", 100)
        before = preview(conn, warehouse, products)
        if data.get("expected_state_hash") != before["state_hash"]:
            raise ac.ValidationError(
                "Saldo atau mutasi berubah; pratinjau ulang jumlah tercatat sebelum posting."
            )
        previous = data.get("previous_stocktake_id") or None
        if previous:
            original = get(conn, str(previous))
            if original["warehouse_id"] != warehouse or effective < original["effective_date"]:
                raise ac.ValidationError(
                    "Count ulang harus pada gudang sama dan tanggal tidak sebelum sumber."
                )
        states = {x["product"]["id"]: x for x in before["state"]["products"]}
        parsed = []
        differences = []
        for line in raw:
            product = ac.text(line["product_id"], "Produk", 100)
            row = states[product]
            balance = row["balance"]
            if balance["last_effective_date"] and effective < balance["last_effective_date"]:
                raise ac.ValidationError("Perhitungan tidak boleh mendahului mutasi terakhir.")
            unit = ac.text(line.get("unit_name") or "", "Satuan", 40, False)
            amount = inventory.parse_quantity(line.get("actual_quantity"), allow_zero=True)
            actual = inventory.quantity_in_base(
                conn, product, line.get("actual_quantity"), unit, allow_zero=True
            )
            # The ratio is also captured for a zero physical count.
            conversion = next(
                (x for x in row["conversions"] if x["unit_name"].casefold() == unit.casefold()), None
            )
            ratio = (
                {"numerator": conversion["numerator"], "denominator": conversion["denominator"]}
                if unit and unit.casefold() != row["product"]["unit"].casefold() and conversion
                else {"numerator": 1, "denominator": 1}
            )
            delta = actual - balance["quantity_milli"]
            supplied = line.get("value")
            if delta <= 0 and supplied is not None and supplied != "":
                raise ac.ValidationError(
                    "Nilai input hanya untuk selisih masuk; keluar dihitung Averaging server."
                )
            if delta > 0:
                value = (
                    ac.money(supplied)
                    if supplied is not None and supplied != ""
                    else (
                        int(
                            (Decimal(balance["value_minor"]) * delta / balance["quantity_milli"]).quantize(
                                Decimal(1), rounding=ROUND_HALF_UP
                            )
                        )
                        if balance["quantity_milli"]
                        else 0
                    )
                )
                if not value:
                    raise ac.ValidationError(
                        "Isi nilai total selisih masuk yang positif saat rata-rata belum tersedia."
                    )
                incoming = batches.decimal(value)
            else:
                incoming = None
            if delta:
                differences.append(
                    {
                        "product_id": product,
                        "quantity": batches.decimal(abs(delta), 1000),
                        "unit_name": row["product"]["unit"],
                        "direction": "in" if delta > 0 else "out",
                        "value": incoming,
                    }
                )
            parsed.append(
                {
                    "product_id": product,
                    "input_quantity": str(line["actual_quantity"]).strip(),
                    "input_unit": unit or row["product"]["unit"],
                    "actual_quantity_milli": actual,
                    "delta_milli": delta,
                    "ratio": ratio,
                    "state": row,
                    "input_milli": amount,
                }
            )
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        meta = inventory_metadata.prepare(
            conn,
            {
                **{name: data[name] for name in HEADER if name in data},
                "product_id": products[0],
                "warehouse_id": warehouse,
            },
        )
        meta.pop("product_snapshot_json")
        meta["tags"] = [{"tag_id": identity, "name_snapshot": name} for identity, name in meta["tags"]]
        batch = (
            batches.create(
                conn,
                actor,
                {**{name: data[name] for name in HEADER if name in data}, "lines": differences},
                uid(),
            )
            if differences
            else None
        )
        operations = (
            {
                line["movement"]["product_id"]: line["operation_id"]
                for line in batches.get(conn, batch)["lines"]
            }
            if batch
            else {}
        )
        number = configuration.next_document_number(conn, "inventory_stocktake", "COUNT")
        while conn.execute("SELECT 1 FROM inventory_stocktakes WHERE number=?", (number,)).fetchone():
            number = configuration.next_document_number(conn, "inventory_stocktake", "COUNT")
        identity = uid()
        conn.execute(
            "INSERT INTO inventory_stocktakes VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                number,
                warehouse,
                effective,
                description,
                previous,
                batch,
                json.dumps(meta, ensure_ascii=False, sort_keys=True),
                json.dumps(document_snapshots.current_company(conn), ensure_ascii=False, sort_keys=True),
                json.dumps(before["state"], sort_keys=True),
                meta["responsible_user_id"],
                meta["performed_by_user_id"],
                actor["id"],
                now(),
            ),
        )
        for sequence, line in enumerate(parsed, 1):
            after = inventory.balance(conn, line["product_id"], warehouse)
            old = line["state"]["balance"]
            conn.execute(
                "INSERT INTO inventory_stocktake_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    identity,
                    sequence,
                    line["product_id"],
                    old["quantity_milli"],
                    line["actual_quantity_milli"],
                    old["value_minor"],
                    line["delta_milli"],
                    after["value_minor"] - old["value_minor"],
                    line["input_quantity"],
                    line["input_unit"],
                    json.dumps(line["ratio"], sort_keys=True),
                    json.dumps(line["state"]["product"], ensure_ascii=False, sort_keys=True),
                    operations.get(line["product_id"]),
                ),
            )
        if data.get("upload_id"):
            uploads.owned(conn, actor, str(data["upload_id"]), key)
            conn.execute("INSERT INTO stocktake_proofs VALUES(?,?,?)", (data["upload_id"], identity, now()))
        audit(
            conn,
            actor["id"],
            "inventory.stocktake",
            "stocktake",
            identity,
            {
                "number": number,
                "batch_id": batch,
                "no_difference": not differences,
                "previous_stocktake_id": previous,
            },
        )
        ac.remember(conn, actor, "inventory.stocktake", key, data, identity)
        return identity


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM inventory_stocktakes WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Perhitungan stok tidak ditemukan pada perusahaan aktif.")
    item = dict(row)
    item["metadata"] = json.loads(item["metadata_json"])
    item["company"] = json.loads(item["company_snapshot_json"])
    item["lines"] = [
        {
            **dict(x),
            "product": json.loads(x["product_snapshot_json"]),
            "conversion": json.loads(x["conversion_snapshot_json"]),
        }
        for x in conn.execute(
            "SELECT * FROM inventory_stocktake_lines WHERE stocktake_id=? ORDER BY sequence", (identity,)
        )
    ]
    return item
