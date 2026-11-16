"""Private connection-bound net/tax/cost allocation for goods invoice children."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from . import accounting as ac


@dataclass(frozen=True)
class Basis:
    delivery_line_id: str
    product_id: str
    quantity_milli: int
    unit_price_minor: int
    net_minor: int
    tax_minor: int
    cost_minor: int
    rate: int
    frozen_tax: dict[str, Any] | None


@dataclass(frozen=True)
class Policy:
    connection_id: int
    contract_id: str
    delivery_id: str
    lines: tuple[Basis, ...]


_current: ContextVar[Policy | None] = ContextVar("goods_invoice_policy", default=None)


@contextmanager
def bound(
    conn: sqlite3.Connection, contract_id: str, delivery_id: str, lines: tuple[Basis, ...]
) -> Iterator[None]:
    token = _current.set(Policy(id(conn), contract_id, delivery_id, lines))
    try:
        yield
    finally:
        _current.reset(token)


def line(
    conn: sqlite3.Connection,
    side: str,
    data: dict[str, Any],
    raw: dict[str, Any],
    index: int,
    count: int,
    product_id: str,
    quantity: int,
    price: int,
) -> Basis | None:
    policy = _current.get()
    if policy is None:
        return None
    if (
        policy.connection_id != id(conn)
        or side != "sale"
        or data.get("kind") != "invoice"
        or data.get("source_id") != policy.delivery_id
        or count != len(policy.lines)
    ):
        raise ac.ValidationError("Konteks invoice barang tidak cocok dengan koneksi/sumber.")
    item = policy.lines[index]
    if (raw.get("source_line_id"), product_id, quantity, price) != (
        item.delivery_line_id,
        item.product_id,
        item.quantity_milli,
        item.unit_price_minor,
    ):
        raise ac.ValidationError("Rincian sumber invoice barang berubah.")
    source = conn.execute(
        "SELECT d.source_id FROM trade_documents d JOIN trade_lines l ON l.trade_document_id=d.id WHERE d.id=? AND d.kind='delivery' AND d.side='sale' AND d.status='posted' AND l.id=? AND l.product_id=?",
        (policy.delivery_id, item.delivery_line_id, product_id),
    ).fetchone()
    if (
        not source
        or not conn.execute(
            "SELECT 1 FROM goods_contracts WHERE id=? AND order_id=?", (policy.contract_id, source[0])
        ).fetchone()
    ):
        raise ac.ValidationError("Pengiriman invoice bukan sumber kontrak perusahaan aktif.")
    return item


def tax_snapshot(basis: Basis) -> dict[str, Any] | None:
    value = deepcopy(basis.frozen_tax)
    if value is not None:
        value.update(tax_minor=basis.tax_minor, basis_minor=basis.net_minor, basis_points_display=basis.rate)
    return value
