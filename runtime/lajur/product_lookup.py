"""Company-local code choices; selection only, with existing form price policy."""

from __future__ import annotations

import json
import sqlite3
import unicodedata

from . import accounting as ac


def code_key(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().lower()


def codes(conn: sqlite3.Connection, allowed_ids: set[str]) -> dict[str, list[str]]:
    result = {}
    for row in conn.execute(
        "SELECT p.id,p.sku,e.active,e.metadata_json FROM products p LEFT JOIN master_extensions e ON e.entity_kind='products' AND e.entity_id=p.id"
    ):
        if row["id"] not in allowed_ids or row["active"] is not None and not row["active"]:
            continue
        metadata = json.loads(row["metadata_json"]) if row["metadata_json"] else {}
        barcode = metadata.get("barcode", "")
        values = [row["sku"]] + ([barcode] if isinstance(barcode, str) else [])
        result[row["id"]] = sorted({code_key(value) for value in values if code_key(value)})
    return result


def resolve(conn: sqlite3.Connection, value: str, allowed_ids: set[str]) -> str:
    query = code_key(ac.text(value, "Barcode/SKU", 2000))
    matches = [identity for identity, values in codes(conn, allowed_ids).items() if query in values]
    if len(matches) != 1:
        raise ac.ValidationError("Barcode/SKU ambigu atau tidak tersedia; pilih produk secara manual.")
    return matches[0]


def selection(
    conn: sqlite3.Connection,
    label: str,
    name: str,
    options: list[tuple[str, str]],
    selected: str = "",
    *,
    text_scope: str | None = None,
) -> str:
    from . import views as v

    allowed_ids = {identity for identity, _ in options}
    if text_scope in {"sale", "purchase", "invoice"}:
        from .product_availability import permitted

        allowed_ids &= permitted(conn, "sale" if text_scope == "invoice" else text_scope)
    available = codes(conn, allowed_ids)
    html = (
        '<div class="product-lookup" data-product-scan><label>'
        + v.h(label)
        + '<select required name="'
        + v.h(name)
        + '"><option value="">Pilih produk…</option>'
    )
    for identity, title in options:
        if identity not in available:
            continue
        html += (
            '<option value="'
            + v.h(identity)
            + '" data-scan-codes="'
            + v.h(json.dumps(available[identity], ensure_ascii=False))
            + '"'
            + (" selected" if identity == selected else "")
            + ">"
            + v.h(title)
            + "</option>"
        )
    search_html = ""
    if text_scope is not None:
        from .product_search import COLUMNS, PATTERNS, SCOPES, company_tag, settings

        if text_scope not in SCOPES:
            raise ac.ValidationError("Cakupan pencarian produk tidak tersedia.")
        current = settings(conn)
        values = current["values"]
        search_html = (
            '<div class="product-text-search" data-product-text-search data-endpoint="/product-lookup/'
            + text_scope
            + '" data-context="'
            + v.h(company_tag(conn))
            + '" data-revision="'
            + str(current["revision"])
            + '"><label>Cari teks produk<input type="search" data-product-query maxlength="200" autocomplete="off"></label>'
            + '<label>Tipe hasil<select data-search-type><option value="">Semua tipe tersedia</option><option value="service">Jasa / nonstok</option><option value="stock">Stok</option><option value="bundle">Paket</option></select></label>'
            + '<div class="form-actions"><button type="button" class="button secondary" data-search-products disabled>Cari teks</button>'
            + '<button type="button" class="button secondary" data-search-prev disabled>Sebelumnya</button>'
            + '<button type="button" class="button secondary" data-search-next disabled>Berikutnya</button></div>'
            + "<small>Simple · "
            + v.h(COLUMNS[values["column"]])
            + " · "
            + v.h(PATTERNS[values["pattern"]])
            + '. Tanpa JavaScript gunakan pilihan manual di atas.</small><small role="status" aria-live="polite" data-search-status></small>'
            + '<ul aria-label="Pilihan pencarian teks" data-search-results></ul></div>'
        )
    return (
        html
        + '</select></label><div class="scan-control"><label>Scan Barcode/SKU'
        + '<input type="text" data-scan-code maxlength="2000" autocomplete="off"></label>'
        + '<button type="button" class="button secondary" data-find-product disabled>Temukan</button></div>'
        + '<small role="status" aria-live="polite" data-product-status></small>'
        + search_html
        + "<small>Hanya memilih produk. Kode ambigu tidak dipilih; tanpa JavaScript gunakan pilihan manual.</small></div>"
    )
