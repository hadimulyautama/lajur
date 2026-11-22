"""Typed transaction text lookup; selection only, no prices or inventory balances."""

from __future__ import annotations

import json
import sqlite3
import unicodedata
from collections.abc import Iterator
from typing import Any

from . import accounting as ac
from . import business_policy, history
from .db import transaction
from .product_profiles import read_snapshot
from .security import AccessDenied, require_role

SECTION = "product_lookup"
COLUMNS = {"both": "Nama dan kode", "name": "Nama", "code": "Kode / SKU"}
PATTERNS = {"contains": "Mengandung", "prefix": "Diawali", "suffix": "Diakhiri"}
DEFAULTS = {"column": "both", "pattern": "contains"}
SCOPES = {
    "sale": ("sales", "/trade/new?side=sale&kind=invoice"),
    "purchase": ("purchase", "/trade/new?side=purchase&kind=invoice"),
    "invoice": ("accounting", "/documents"),
}


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def validate(values: Any) -> dict[str, str]:
    if not isinstance(values, dict) or set(values) != set(DEFAULTS):
        raise ac.ValidationError("Pengaturan pencarian harus berisi kolom dan pola Simple.")
    if (
        not isinstance(values["column"], str)
        or values["column"] not in COLUMNS
        or not isinstance(values["pattern"], str)
        or values["pattern"] not in PATTERNS
    ):
        raise ac.ValidationError(
            "Kolom atau pola pencarian Simple tidak didukung; Full text belum diterapkan."
        )
    return dict(values)


def settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        "SELECT revision,values_json FROM company_policy_settings WHERE section=?", (SECTION,)
    ).fetchone()
    try:
        stored = json.loads(row["values_json"]) if row else {}
    except (json.JSONDecodeError, TypeError):
        raise ac.ValidationError("Pengaturan pencarian tersimpan tidak valid; tinjau konfigurasi.") from None
    if not isinstance(stored, dict):
        raise ac.ValidationError("Pengaturan pencarian tersimpan harus objek.")
    values = validate({**DEFAULTS, **stored})
    return {
        "section": SECTION,
        "revision": row["revision"] if row else 0,
        "values": values,
        "method": "simple",
        "source_parity_verified": False,
    }


def save_settings(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    business_policy._no_tenant(data)
    if set(data) - {"revision", "values"}:
        raise ac.ValidationError("Field pengaturan pencarian tidak dikenal.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "product.lookup.settings", key, data):
            return previous
        current = settings(conn)
        business_policy._revision(data, current["revision"])
        values = validate(data.get("values"))
        result = business_policy._save(conn, actor, SECTION, values, current["revision"])
        ac.remember(conn, actor, "product.lookup.settings", key, data, result)
        return result


def company_tag(conn: sqlite3.Connection) -> str:
    """Context comparison only: never a routing key or an authorization grant."""
    if hasattr(conn, "company_id"):
        identity = getattr(conn, "company_id", None)
        if not identity:
            raise AccessDenied("Koneksi perusahaan pencarian belum terikat.")
        return str(identity)
    # Non-tenant standalone SQLite entrypoint has only one trusted DB. Native
    # tenant SQLite always has this binding; no supplied database path is used.
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tenant_metadata'"
    ).fetchone()
    binding = (
        conn.execute("SELECT value FROM tenant_metadata WHERE key='company_id'").fetchone()
        if exists
        else None
    )
    if exists and not binding:
        raise AccessDenied("Identitas perusahaan pencarian tidak tersedia.")
    return str(binding[0]) if binding else "standalone-single-company"


def matches(name: str, code: str, query: str, values: dict[str, str]) -> bool:
    needle = normalize(query)
    candidates = (
        [name, code] if values["column"] == "both" else [name if values["column"] == "name" else code]
    )
    for raw in candidates:
        text = normalize(raw)
        if (
            values["pattern"] == "contains"
            and needle in text
            or values["pattern"] == "prefix"
            and text.startswith(needle)
            or values["pattern"] == "suffix"
            and text.endswith(needle)
        ):
            return True
    return False


def _records(
    conn: sqlite3.Connection, scope: str, query: str, kind: str, values: dict[str, str]
) -> Iterator[dict[str, str]]:
    from .product_availability import permitted

    allowed = permitted(conn, "sale" if scope == "invoice" else scope)
    # Fixed SQL; query text is never SQL or LIKE syntax. Projection has no money,
    # metadata, stock quantity/value, account or contact fields.
    for row in conn.execute("""SELECT p.id,p.sku,p.name,p.unit,
      CASE WHEN EXISTS(SELECT 1 FROM inventory_items i WHERE i.product_id=p.id) THEN 'stock'
      WHEN EXISTS(SELECT 1 FROM inventory_bundle_versions b WHERE b.product_id=p.id) THEN 'bundle' ELSE 'service' END product_type
      FROM products p LEFT JOIN master_extensions e ON e.entity_kind='products' AND e.entity_id=p.id
      WHERE COALESCE(e.active,1)=1 ORDER BY p.sku,p.id"""):
        if row["id"] not in allowed:
            continue
        if scope == "invoice" and row["product_type"] != "service" or kind and row["product_type"] != kind:
            continue
        if matches(row["name"], row["sku"], query, values):
            yield {key: str(row[key]) for key in ("id", "sku", "name", "unit", "product_type")}


def search(conn: sqlite3.Connection, scope: str, params: dict[str, Any]) -> dict[str, Any]:
    if scope not in SCOPES or set(params) - {"q", "page", "per_page", "type", "context", "settings_revision"}:
        raise ac.ValidationError("Cakupan atau filter pencarian produk tidak didukung.")
    query = params.get("q", "")
    kind = params.get("type", "")
    if not isinstance(query, str) or len(query) > 200 or not normalize(query):
        raise ac.ValidationError("Masukkan pencarian teks 1–200 karakter.")
    if not isinstance(kind, str) or kind not in {"", "stock", "bundle", "service"}:
        raise ac.ValidationError("Tipe pencarian produk tidak valid.")
    with read_snapshot(conn):
        if params.get("context") != company_tag(conn):
            raise AccessDenied("Konteks perusahaan form berubah. Muat ulang form sebelum mencari produk.")
        current = settings(conn)
        if "settings_revision" in params and str(params["settings_revision"]) != str(current["revision"]):
            raise ac.ValidationError("Pengaturan pencarian berubah. Muat ulang form sebelum mencari kembali.")
        page = history.collect_page(
            _records(conn, scope, query, kind, current["values"]), {"per_page": "25", **params}
        )
        return {
            "items": page.items,
            "total": page.total,
            "page": page.number,
            "pages": page.pages,
            "per_page": page.size,
            "settings_revision": current["revision"],
            "settings": current["values"],
            "method": "simple",
            "selection_only": True,
        }
