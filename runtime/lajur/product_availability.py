"""Prospective sale/purchase availability; historical documents stay immutable."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac

FIELDS = {"sale_enabled": "Boleh dijual", "purchase_enabled": "Boleh dibeli"}


def flag(value: Any) -> bool:
    if type(value) is bool:
        return value
    if isinstance(value, str) and value in {"0", "1", "false", "true"}:
        return value in {"1", "true"}
    raise ac.ValidationError("Pilihan jual/beli produk harus Ya atau Tidak.")


def _field(side: str) -> str:
    if side not in {"sale", "purchase"}:
        raise ac.ValidationError("Sisi transaksi produk tidak valid.")
    return side + "_enabled"


def _enabled(raw: Any, field: str) -> bool:
    metadata = json.loads(raw) if raw else {}
    if not isinstance(metadata, dict):
        raise ac.ValidationError("Metadata produk harus objek.")
    # Omitted legacy flags retain prior behavior without rewriting metadata.
    return flag(metadata[field]) if field in metadata else True


def permitted(conn: sqlite3.Connection, side: str) -> set[str]:
    field = _field(side)
    return {
        row["id"]
        for row in conn.execute(
            "SELECT p.id,e.metadata_json FROM products p LEFT JOIN master_extensions e ON e.entity_kind='products' AND e.entity_id=p.id WHERE COALESCE(e.active,1)=1"
        )
        if _enabled(row["metadata_json"], field)
    }


def require(conn: sqlite3.Connection, product_id: str, side: str) -> None:
    field = _field(side)
    row = conn.execute(
        "SELECT p.id,e.metadata_json FROM products p LEFT JOIN master_extensions e ON e.entity_kind='products' AND e.entity_id=p.id WHERE p.id=?",
        (product_id,),
    ).fetchone()
    if not row or not _enabled(row["metadata_json"], field):
        raise ac.ValidationError(
            "Produk tidak diizinkan untuk "
            + ("penjualan" if side == "sale" else "pembelian")
            + " baru. Tinjau pengaturan produk."
        )
