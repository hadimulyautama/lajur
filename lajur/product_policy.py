"""Company product-name policy with indexed claims and an explicit local comparator."""

from __future__ import annotations

import sqlite3
import unicodedata
from typing import Any

from . import accounting as ac


def new_price_decision(
    conn: sqlite3.Connection, sale_minor: int, purchase_minor: int | None
) -> dict[str, Any]:
    """A new-product constraint only; unknown purchase price is not zero."""
    from .business_policy import boolean, settings

    current = settings(conn, "product")
    enabled = boolean(current["values"]["reject_new_buy_above_sale"])
    if enabled and purchase_minor is not None and purchase_minor > sale_minor:
        raise ac.ValidationError(
            "Produk baru ditolak: harga beli default lebih tinggi dari harga jual. Tinjau harga atau kebijakan perusahaan."
        )
    return {
        "policy_revision": current["revision"],
        "reject_new_buy_above_sale": enabled,
        "purchase_price_specified": purchase_minor is not None,
        "scope": "new_product_only_not_historical_margin",
    }


def tracking_decision(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    """Resolve a NEW product only; omitted API input follows company policy.

    HTML checkboxes need an explicit marker because unchecked fields are absent.
    This function accepts no client-supplied company, revision, or permissions.
    """
    from .business_policy import boolean, settings

    policy = settings(conn, "product")
    default = boolean(policy["values"]["default_track_stock"])
    marker = "track_stock_present" in data
    if marker and not boolean(data["track_stock_present"]):
        raise ac.ValidationError("Penanda pilihan pelacakan stok harus aktif.")
    if "track_stock" in data and type(data["track_stock"]) not in {bool, str}:
        raise ac.ValidationError("Pilihan pelacakan stok harus boolean atau nilai form boolean.")
    if "track_stock" in data and data["track_stock"] == "":
        raise ac.ValidationError("Pilih pelacakan stok atau nonstok secara eksplisit.")
    explicit = "track_stock" in data or marker
    effective = boolean(data.get("track_stock", False)) if explicit else default
    return {
        "effective": effective,
        "explicit": explicit,
        "default": default,
        "policy_revision": policy["revision"],
    }


def name_key(name: str) -> str:
    # Comparison only. Stored product names and historical snapshots are retained.
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def claim(conn: sqlite3.Connection, product_id: str, name: str) -> None:
    if not conn.in_transaction:
        raise ac.ValidationError("Validasi nama produk harus di dalam transaksi perusahaan.")
    key = name_key(name)
    if not key:
        raise ac.ValidationError("Nama produk tidak boleh kosong setelah normalisasi.")
    old = conn.execute("SELECT product_id FROM product_name_claims WHERE name_key=?", (key,)).fetchone()
    if old and old[0] != product_id:
        raise ac.ValidationError("Nama produk harus unik pada perusahaan aktif, termasuk produk arsip.")
    conn.execute("DELETE FROM product_name_claims WHERE product_id=?", (product_id,))
    conn.execute("INSERT INTO product_name_claims VALUES(?,?)", (key, product_id))


def rebuild(conn: sqlite3.Connection, enabled: bool) -> None:
    if not conn.in_transaction:
        raise ac.ValidationError("Perubahan kebijakan harus di dalam transaksi perusahaan.")
    conn.execute("DELETE FROM product_name_claims")
    if enabled:
        for product in conn.execute("SELECT id,name FROM products ORDER BY id"):
            claim(conn, product["id"], product["name"])


def enforce(conn: sqlite3.Connection, product_id: str, name: str) -> None:
    from .business_policy import settings

    if settings(conn, "product")["values"]["unique_name"]:
        claim(conn, product_id, name)
