"""Typed product master reads and prospective default price; never inventory valuation."""

# Every SQL fragment is a fixed local allowlist; all external values are bound.
# ruff: noqa: S608

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from . import accounting as ac
from . import history

SORTS = {
    "name": "p.name,p.id",
    "-name": "p.name DESC,p.id",
    "code": "p.sku,p.id",
    "-code": "p.sku DESC,p.id",
    "sale_price": "p.price_minor,p.id",
    "-sale_price": "p.price_minor DESC,p.id",
}
TYPES = {"stock": "Stok · Averaging", "bundle": "Paket komposisi", "service": "Jasa / nonstok"}
META = {
    "category",
    "description",
    "dimensions",
    "variant_id",
    "modifier_ids",
    "minimum_stock",
    "barcode",
    "purchase_price_minor",
    "sale_enabled",
    "purchase_enabled",
}
COLUMNS = [
    (x, x)
    for x in (
        "id",
        "code",
        "sku",
        "name",
        "product_type",
        "unit",
        "sale_price_minor",
        "default_purchase_price_minor",
        "revenue_account_id",
        "category",
        "barcode",
        "active",
        "status",
        "master_revision",
        "created_utc",
        "metadata_json",
    )
]
HISTORY_COLUMNS = [
    (x, x)
    for x in (
        "version_id",
        "revision",
        "recorded_utc",
        "actor_id",
        "snapshot_json",
    )
]


def purchase_price(value: Any) -> int | None:
    """Blank is unspecified. Explicit zero is a valid default, never a cost."""
    return None if value is None or value == "" else ac.money(value, positive=False)


def create_metadata(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the bounded new-product profile once, before its single snapshot."""
    from .configuration import _validate_metadata

    supplied = data.get("metadata", {})
    if isinstance(supplied, str):
        try:
            supplied = json.loads(supplied)
        except json.JSONDecodeError:
            raise ac.ValidationError("Metadata harus JSON objek.") from None
    allowed = {"category", "description", "barcode", "sale_enabled", "purchase_enabled"}
    if not isinstance(supplied, dict) or set(supplied) - allowed:
        raise ac.ValidationError(
            "Profil produk baru hanya menerima kategori, deskripsi, barcode dan pilihan jual/beli."
        )
    raw = dict(supplied)
    for field in allowed:
        key = "meta_" + field
        if key in data:
            if field in raw and raw[field] != data[key]:
                raise ac.ValidationError("Profil produk memuat dua nilai berbeda untuk " + field + ".")
            raw[field] = data[key]
    if any(
        not isinstance(value, str)
        for key, value in raw.items()
        if key not in {"sale_enabled", "purchase_enabled"}
    ):
        raise ac.ValidationError("Kategori, deskripsi dan barcode harus berupa teks.")
    metadata = {key: value for key, value in _validate_metadata(conn, "products", raw).items() if value != ""}
    price = purchase_price(data.get("purchase_price"))
    if price is not None:
        metadata["purchase_price_minor"] = price
    return metadata


def default_purchase_minor(metadata: dict[str, Any]) -> int | None:
    """Read-only optional price: legacy JSON null is unknown, never zero."""
    price = metadata.get("purchase_price_minor")
    if price is None:
        return None
    if type(price) is not int or not 0 <= price <= ac.MAX_MINOR:
        raise ac.ValidationError(
            "Harga beli default tersimpan bukan integer minor yang valid; tinjau metadata tanpa menghitung ulang histori."
        )
    return price


def safe_metadata(raw: Any) -> dict[str, Any]:
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        raise ac.ValidationError("Metadata produk harus objek.")
    selected = {name: value for name, value in data.items() if name in META}
    from .product_availability import flag

    for name in ("sale_enabled", "purchase_enabled"):
        if name in selected:
            selected[name] = flag(selected[name])
    if default_purchase_minor(selected) is None:
        selected.pop("purchase_price_minor", None)
    return selected


def query(params: dict[str, Any]) -> tuple[str, list[Any], str]:
    if set(params) - {
        "q",
        "category",
        "archive",
        "type",
        "sort",
        "page",
        "per_page",
        "start",
        "end",
        "saved",
    }:
        raise ac.ValidationError("Filter produk tidak dikenal. Gunakan kontrol daftar.")
    search = params.get("q", "")
    category = params.get("category", "")
    if (
        not isinstance(search, str)
        or len(search) > 200
        or not isinstance(category, str)
        or len(category) > 2000
    ):
        raise ac.ValidationError("Pencarian maksimal 200 karakter dan kategori maksimal 2000 karakter.")
    archive, kind, sort = params.get("archive", "all"), params.get("type", ""), params.get("sort", "name")
    if (
        not all(isinstance(value, str) for value in (archive, kind, sort))
        or archive not in {"all", "active", "archived"}
        or kind not in {"", *TYPES}
        or sort not in SORTS
    ):
        raise ac.ValidationError("Status, pelacakan atau urutan produk tidak valid.")
    where: list[str] = ["1=1"]
    args: list[Any] = []
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("LOWER(p.sku || ' ' || p.name) LIKE LOWER(?) ESCAPE '\\'")
        args.append("%" + escaped + "%")
    if category:
        where.append("COALESCE(json_extract(e.metadata_json,'$.category'),'')=?")
        args.append(category)
    if archive != "all":
        where.append("COALESCE(e.active,1)=?")
        args.append(int(archive == "active"))
    starts, ends = params.get("start", ""), params.get("end", "")
    if starts:
        where.append("SUBSTR(p.created_at,1,10)>=?")
        args.append(ac.iso_date(starts))
    if ends:
        where.append("SUBSTR(p.created_at,1,10)<=?")
        args.append(ac.iso_date(ends))
    if starts and ends and starts > ends:
        raise ac.ValidationError("Tanggal awal harus sebelum atau sama dengan tanggal akhir.")
    stock = "EXISTS(SELECT 1 FROM inventory_items i WHERE i.product_id=p.id)"
    bundle = "EXISTS(SELECT 1 FROM inventory_bundle_versions b WHERE b.product_id=p.id)"
    if kind:
        where.append(
            {
                "stock": stock,
                "bundle": f"NOT {stock} AND {bundle}",
                "service": f"NOT {stock} AND NOT {bundle}",
            }[kind]
        )
    # SQL structure is a fixed allowlist; every external value is a parameter.
    sql = (
        "SELECT p.id,p.sku,p.name,p.unit,p.price_minor sale_price_minor,p.revenue_account_id,p.created_at created_utc,"
        "COALESCE(e.active,1) active,COALESCE(e.revision,0) master_revision,COALESCE(e.metadata_json,'{}') metadata_json,"
        f"CASE WHEN {stock} THEN 'stock' WHEN {bundle} THEN 'bundle' ELSE 'service' END product_type "
        "FROM products p LEFT JOIN master_extensions e ON e.entity_kind='products' AND e.entity_id=p.id WHERE "
        + " AND ".join(where)
    )  # noqa: S608 — only fixed SQL fragments above; values bound.
    return sql, args, SORTS[sort]


def record(raw: dict[str, Any]) -> dict[str, Any]:
    metadata = safe_metadata(raw["metadata_json"])
    return {
        **raw,
        "code": raw["sku"],
        "status": "active" if raw["active"] else "archived",
        "metadata": metadata,
        "category": metadata.get("category", ""),
        "barcode": metadata.get("barcode", ""),
        "default_purchase_price_minor": metadata.get("purchase_price_minor", ""),
        "metadata_json": json.dumps(metadata, ensure_ascii=False, sort_keys=True),
    }


@contextmanager
def read_snapshot(conn: sqlite3.Connection) -> Iterator[None]:
    """Own a deferred read only when needed; never commit a caller's work."""
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()


def page(conn: sqlite3.Connection, params: dict[str, Any]) -> history.Page:
    number, size = history.pagination(params)
    sql, args, order = query(params)
    with read_snapshot(conn):
        total = int(conn.execute("SELECT COUNT(*) FROM (" + sql + ") counted", args).fetchone()[0])
        result = history.Page([], total, number, size)
        if number > result.pages:
            raise ac.ValidationError("Halaman melewati hasil filter produk.")
        result.items = [
            record(dict(row))
            for row in conn.execute(
                sql + " ORDER BY " + order + " LIMIT ? OFFSET ?", [*args, size, (number - 1) * size]
            )
        ]  # noqa: S608 — allowlisted query/order.
        return result


def records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    history.pagination(params)
    sql, args, order = query(params)
    for row in history.iter_sql(conn, sql, args, order):
        yield record(row)


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    sql, args, _ = query({})
    row = conn.execute(sql + " AND p.id=?", [*args, identity]).fetchone()
    if not row:
        raise ac.ValidationError("Produk tidak ditemukan pada perusahaan aktif.")
    return record(dict(row))


def safe_snapshot(raw: str) -> dict[str, Any]:
    """Allowlist stored master fields; never propagate arbitrary legacy financial payloads."""
    source = json.loads(raw)
    allowed = {
        "id",
        "sku",
        "name",
        "unit",
        "price_minor",
        "revenue_account_id",
        "created_at",
        "active",
        "revision",
    }
    return {
        **{name: value for name, value in source.items() if name in allowed},
        "metadata": safe_metadata(source.get("metadata", {})),
    }


def versions(conn: sqlite3.Connection, identity: str) -> Iterator[dict[str, Any]]:
    get(conn, identity)
    sql = "SELECT id version_id,revision,created_at recorded_utc,actor_id,snapshot_json FROM master_versions WHERE entity_kind='products' AND entity_id=?"
    for row in history.iter_sql(conn, sql, [identity], "revision DESC,id DESC"):
        yield {
            **row,
            "snapshot_json": json.dumps(
                safe_snapshot(row["snapshot_json"]), ensure_ascii=False, sort_keys=True
            ),
        }


def version_page(conn: sqlite3.Connection, identity: str, params: dict[str, Any]) -> history.Page:
    if set(params) - {"page", "per_page", "saved"}:
        raise ac.ValidationError("Filter histori produk tidak dikenal.")
    get(conn, identity)
    number, size = history.pagination(params)
    with read_snapshot(conn):
        total = int(
            conn.execute(
                "SELECT COUNT(*) FROM master_versions WHERE entity_kind='products' AND entity_id=?",
                (identity,),
            ).fetchone()[0]
        )
        result = history.Page([], total, number, size)
        if number > result.pages:
            raise ac.ValidationError("Halaman melewati histori produk.")
        rows = conn.execute(
            "SELECT id version_id,revision,created_at recorded_utc,actor_id,snapshot_json FROM master_versions WHERE entity_kind='products' AND entity_id=? ORDER BY revision DESC,id DESC LIMIT ? OFFSET ?",
            (identity, size, (number - 1) * size),
        )
        result.items = [
            dict(row)
            | {
                "snapshot_json": json.dumps(
                    safe_snapshot(row["snapshot_json"]), ensure_ascii=False, sort_keys=True
                )
            }
            for row in rows
        ]
        return result
