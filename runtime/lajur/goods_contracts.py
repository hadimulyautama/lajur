"""Nonposting goods plans with immutable original bases and prospective caps."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import configuration, document_snapshots, goods_agreements, inventory, trade
from .db import audit, now, transaction, uid
from .goods_allocation import _cumulative
from .security import require_role


def _fields(data: dict[str, Any], allowed: set[str]) -> None:
    if not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Field kontrak barang tidak didukung; perusahaan mengikuti sesi.")
    for name, value in data.items():
        if value is not None and (
            type(value) not in {str, int} if name == "amount" else not isinstance(value, str)
        ):
            raise ac.ValidationError("Field kontrak barang harus teks; nominal boleh integer presisi.")


def order_eligible(conn: sqlite3.Connection, identity: str) -> bool:
    """Read-only navigation hint; create() remains the authoritative guard."""
    try:
        source = trade.get_document(conn, identity)
        if (
            source["side"] != "sale"
            or source["kind"] != "order"
            or source["status"] not in {"open", "accepted"}
            or not source["lines"]
            or source["shipping_minor"]
            or source["withholding_minor"]
            or sum(line["net_minor"] for line in source["lines"]) <= 0
        ):
            return False
        if conn.execute("SELECT 1 FROM goods_contracts WHERE order_id=?", (identity,)).fetchone():
            return False
        if (
            conn.execute(
                "SELECT 1 FROM trade_documents WHERE source_id=? AND status NOT IN('cancelled','void','rejected')",
                (identity,),
            ).fetchone()
            or conn.execute(
                "SELECT 1 FROM trade_line_links k JOIN trade_lines a ON a.id=k.source_line_id JOIN trade_lines b ON b.id=k.target_line_id JOIN trade_documents d ON d.id=b.trade_document_id WHERE a.trade_document_id=? AND d.status NOT IN('cancelled','void','rejected')",
                (identity,),
            ).fetchone()
        ):
            return False
        trade._contact(conn, source["contact_id"], "sale")
        return all(
            configuration.master_is_active(conn, "products", line["product_id"])
            and inventory.is_stock(conn, line["product_id"])
            and not inventory.is_bundle(conn, line["product_id"])
            for line in source["lines"]
        )
    except ac.ValidationError:
        return False


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM goods_contracts WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Kontrak barang tidak ditemukan pada perusahaan aktif.")
    item = dict(row)
    item["company"] = json.loads(item["company_snapshot_json"])
    item["source"] = json.loads(item["source_snapshot_json"])
    item["lines"] = [
        {**dict(x), "snapshot": json.loads(x["snapshot_json"])}
        for x in conn.execute(
            "SELECT * FROM goods_contract_lines WHERE contract_id=? ORDER BY sequence", (identity,)
        )
    ]
    for line in item["lines"]:
        line["fulfillment_cap_milli"] = goods_agreements.cap(conn, line)
        line["effective_net_minor"] = _cumulative(
            line["net_minor"], line["fulfillment_cap_milli"], line["quantity_milli"]
        )
        line["effective_tax_minor"] = _cumulative(
            line["tax_minor"], line["fulfillment_cap_milli"], line["quantity_milli"]
        )
    item["original_net_minor"] = sum(x["net_minor"] for x in item["lines"])
    item["net_minor"] = sum(x["effective_net_minor"] for x in item["lines"])
    item["tax_minor"] = sum(x["effective_tax_minor"] for x in item["lines"])
    item["agreement_root_id"] = goods_agreements.root(conn, identity)
    item["agreement_status"] = goods_agreements.status(conn, identity)
    successor = conn.execute(
        "SELECT * FROM goods_amendments WHERE parent_contract_id=?", (identity,)
    ).fetchone()
    item["amendment"] = dict(successor) if successor else None
    item["gross_minor"] = item["net_minor"] + item["tax_minor"]
    item["stages"] = [
        dict(x)
        for x in conn.execute(
            "SELECT s.*,c.effective_date cancelled_date,c.reason cancel_reason FROM goods_stages s LEFT JOIN goods_stage_cancellations c ON c.stage_id=s.id WHERE s.contract_id=? ORDER BY s.sequence",
            (identity,),
        )
    ]
    item["remaining_plan_minor"] = item["net_minor"] - sum(
        x["amount_minor"] for x in item["stages"] if x["kind"] != "dp" and not x["cancelled_date"]
    )
    return item


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    _fields(data, {"order_id", "date", "description"})
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.contract", key, data):
            return old
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        source = trade.get_document(conn, str(data.get("order_id", "")))
        if (
            source["side"] != "sale"
            or source["kind"] != "order"
            or source["status"] not in {"open", "accepted"}
            or effective < source["effective_date"]
        ):
            raise ac.ValidationError("Pilih order penjualan aktif; tanggal kontrak tidak sebelum order.")
        if conn.execute("SELECT 1 FROM goods_contracts WHERE order_id=?", (source["id"],)).fetchone():
            raise ac.ValidationError("Order sudah terikat kontrak barang.")
        if (
            conn.execute(
                "SELECT 1 FROM trade_documents WHERE source_id=? AND status NOT IN('cancelled','void','rejected')",
                (source["id"],),
            ).fetchone()
            or conn.execute(
                "SELECT 1 FROM trade_line_links k JOIN trade_lines a ON a.id=k.source_line_id JOIN trade_lines b ON b.id=k.target_line_id JOIN trade_documents d ON d.id=b.trade_document_id WHERE a.trade_document_id=? AND d.status NOT IN('cancelled','void','rejected')",
                (source["id"],),
            ).fetchone()
        ):
            raise ac.ValidationError(
                "Fondasi kontrak baru memerlukan order tanpa pemenuhan/tagihan aktif; histori lama tidak direplay."
            )
        if not source["lines"] or source["shipping_minor"] or source["withholding_minor"]:
            raise ac.ValidationError(
                "Kontrak barang awal memakai rincian barang tanpa ongkir/potongan header."
            )
        trade._contact(conn, source["contact_id"], "sale")
        for line in source["lines"]:
            configuration.assert_master_active(conn, "products", line["product_id"])
            if not inventory.is_stock(conn, line["product_id"]) or inventory.is_bundle(
                conn, line["product_id"]
            ):
                raise ac.ValidationError(
                    "Kontrak barang memakai produk stok; paket/jasa mengikuti alur tersendiri."
                )
        if sum(x["net_minor"] for x in source["lines"]) <= 0:
            raise ac.ValidationError("Nilai bersih kontrak barang harus positif.")
        identity = uid()
        number = configuration.next_document_number(conn, "goods_contract", "KBR")
        conn.execute(
            "INSERT INTO goods_contracts VALUES(?,?,?,?,?,?,?,?,?)",
            (
                identity,
                number,
                source["id"],
                effective,
                ac.text(data.get("description") or "", "Nama kontrak", 500),
                json.dumps(document_snapshots.current_company(conn), sort_keys=True),
                json.dumps(source, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for sequence, line in enumerate(source["lines"], 1):
            product = conn.execute(
                "SELECT id,sku,name,unit,revenue_account_id FROM products WHERE id=?", (line["product_id"],)
            ).fetchone()
            snapshot = {
                **line,
                "product": dict(product),
                "unit_conversions": [
                    dict(x)
                    for x in conn.execute(
                        "SELECT * FROM inventory_unit_conversions WHERE product_id=? ORDER BY id",
                        (line["product_id"],),
                    )
                ],
            }
            conn.execute(
                "INSERT INTO goods_contract_lines VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    uid(),
                    identity,
                    sequence,
                    line["id"],
                    line["product_id"],
                    line["quantity_milli"],
                    line["net_minor"],
                    line["tax_minor"],
                    json.dumps(snapshot, sort_keys=True),
                ),
            )
        audit(
            conn,
            actor["id"],
            "goods.contract.created",
            "goods_contract",
            identity,
            {"number": number, "order_id": source["id"], "posting": False},
        )
        ac.remember(conn, actor, "goods.contract", key, data, identity)
        return identity


def add_stage(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    _fields(data, {"kind", "amount", "due_date", "description"})
    payload = {"contract_id": identity, **data}
    with transaction(conn):
        if old := ac.replay(conn, actor, "goods.stage", key, payload):
            return old
        item = get(conn, identity)
        goods_agreements.assert_open(conn, identity)
        if trade.get_document(conn, item["order_id"])["status"] not in {"open", "accepted"}:
            raise ac.ValidationError("Order sumber tidak aktif; histori kontrak tetap dapat dibaca.")
        kind = data.get("kind")
        if not isinstance(kind, str) or kind not in {"dp", "progress", "final"}:
            raise ac.ValidationError("Pilih DP, progres, atau final.")
        due = ac.iso_date(data.get("due_date"))
        ac.assert_open(conn, due)
        if due < item["effective_date"]:
            raise ac.ValidationError("Jatuh tempo tidak boleh sebelum kontrak.")
        active = [x for x in item["stages"] if not x["cancelled_date"]]
        if kind != "dp" and any(x["kind"] == "final" for x in active):
            raise ac.ValidationError(
                "Final sudah direncanakan; batalkan rencana yang belum aktif sebelum mengganti."
            )
        amount = item["remaining_plan_minor"] if kind == "final" else ac.money(data.get("amount"))
        if (
            kind == "final"
            and data.get("amount") is not None
            and data.get("amount") != ""
            and ac.money(data["amount"], positive=False) != amount
        ):
            raise ac.ValidationError("Nilai final mengikuti sisa rencana, bukan input bebas.")
        if (
            amount < 0
            or kind != "dp"
            and amount > item["remaining_plan_minor"]
            or kind == "dp"
            and (
                item["amendment"]
                or amount + goods_agreements.planned_dp(conn, identity)
                > goods_agreements.gross(conn, identity)
            )
        ):
            raise ac.ValidationError("Rencana melebihi plafon kontrak.")
        result = uid()
        sequence = max([0, *[x["sequence"] for x in item["stages"]]]) + 1
        conn.execute(
            "INSERT INTO goods_stages VALUES(?,?,?,?,?,?,?,?,?)",
            (
                result,
                identity,
                sequence,
                kind,
                amount,
                due,
                ac.text(data.get("description") or kind, "Nama tahap", 300),
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "goods.stage.planned",
            "goods_contract",
            identity,
            {"stage_id": result, "kind": kind, "amount_minor": amount, "posting": False},
        )
        ac.remember(conn, actor, "goods.stage", key, payload, result)
        return result
