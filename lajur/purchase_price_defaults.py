"""Opt-in prospective defaults from new tax-exclusive purchase documents."""

from __future__ import annotations

import json
import sqlite3

from . import accounting as ac
from . import business_policy, configuration
from .db import audit
from .security import require_role


def apply_new_document(conn: sqlite3.Connection, actor: sqlite3.Row, trade_id: str) -> None:
    require_role(actor)
    if not conn.in_transaction:
        raise ac.ValidationError("Pembaruan harga harus atomik dengan dokumen pembelian.")
    source = conn.execute(
        "SELECT * FROM trade_documents WHERE id=? AND side='purchase' AND ((kind='invoice' AND status='posted') OR (kind IN ('quote','order') AND status='open'))",
        (trade_id,),
    ).fetchone()
    if not source:
        raise ac.ValidationError("Sumber harga wajib invoice, penawaran atau pesanan pembelian baru.")
    request = {"trade_document_id": trade_id}
    key = "purchase-price-source-" + trade_id
    if ac.replay(conn, actor, "product.purchase_default", key, request):
        return
    policy = business_policy.settings(conn, "product")
    if not policy["values"]["update_purchase_default"]:
        return
    if source["kind"] in {"quote", "order"} and not policy["values"]["update_purchase_quote_order"]:
        return
    if json.loads(source["metadata_json"]).get("tax_inclusive"):
        audit(
            conn,
            actor["id"],
            "product.purchase_default.skipped",
            "trade_document",
            trade_id,
            {"policy_revision": policy["revision"], "reason": "tax_inclusive_price_basis"},
        )
        ac.remember(conn, actor, "product.purchase_default", key, request, trade_id)
        return
    totals: dict[str, list[int]] = {}
    for line in conn.execute(
        "SELECT product_id,net_minor,quantity_milli FROM trade_lines WHERE trade_document_id=? ORDER BY sequence",
        (trade_id,),
    ):
        group = totals.setdefault(line["product_id"], [0, 0])
        group[0] += line["net_minor"]
        group[1] += line["quantity_milli"]
    for product_id, (net, quantity) in totals.items():
        # Exact positive half-up rounding, never binary floating point.
        price = (2 * net * 1000 + quantity) // (2 * quantity)
        old = configuration.get_master(conn, "products", product_id)
        previous = old["metadata"].get("purchase_price_minor")
        if previous != price:
            configuration.update_master(
                conn,
                actor,
                "products",
                product_id,
                {
                    "revision": str(old["revision"]),
                    "metadata": {**old["metadata"], "purchase_price_minor": price},
                },
                "purchase-default-" + trade_id + "-" + product_id,
            )
        current = configuration.get_master(conn, "products", product_id)
        audit(
            conn,
            actor["id"],
            "product.purchase_default.updated",
            "product",
            product_id,
            {
                "trade_document_id": trade_id,
                "policy_revision": policy["revision"],
                "source_kind": source["kind"],
                "previous_price_minor": previous,
                "new_price_minor": price,
                "previous_master_revision": old["revision"],
                "master_revision": current["revision"],
                "net_minor": net,
                "quantity_milli": quantity,
                "basis": "weighted_document_net_tax_exclusive_save_order",
            },
        )

    ac.remember(conn, actor, "product.purchase_default", key, request, trade_id)


def apply_new_invoice(conn: sqlite3.Connection, actor: sqlite3.Row, trade_id: str) -> None:
    """Compatibility entry point for existing invoice-only callers."""
    source = conn.execute("SELECT kind FROM trade_documents WHERE id=?", (trade_id,)).fetchone()
    if not source or source["kind"] != "invoice":
        raise ac.ValidationError("Sumber harus invoice.")
    apply_new_document(conn, actor, trade_id)
