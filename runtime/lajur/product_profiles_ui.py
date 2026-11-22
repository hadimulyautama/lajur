"""Read-only product catalog/detail/history; capabilities never come from a base role."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import history
from . import operations_ui as ui
from . import product_profiles as products
from . import views as v
from .security import AccessDenied


def _table(label: str, headings: list[str], rows: list[list[str]]) -> str:
    return v.table(headings, rows, label).replace(
        '<div class="table-wrap">',
        '<div class="table-wrap" role="region" aria-label="' + v.h(label) + '" tabindex="0">',
        1,
    )


def catalog(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    page = products.page(conn, params)
    action = (
        v.link("/master/new?kind=products", "+ Tambah produk", "button primary")
        if actor["role"] != "viewer" and v.can_write("/master/products", {"track_stock": False})
        else ""
    )
    body = v.page_heading(
        "DATA UTAMA",
        "Produk / jasa",
        "Harga default berlaku prospektif. Halaman ini tidak memuat kuantitas, valuasi atau HPP inventori.",
        action,
    )
    extra = (
        v.input_field("Kategori", "category", params.get("category", ""), required=False)
        + v.select(
            "Status",
            "archive",
            [("all", "Semua"), ("active", "Aktif"), ("archived", "Arsip")],
            params.get("archive", "all"),
        )
        + ui.choose("Pelacakan", "type", [("", "Semua"), *products.TYPES.items()], params, required=False)
        + v.select(
            "Urutan",
            "sort",
            [
                ("name", "Nama A–Z"),
                ("-name", "Nama Z–A"),
                ("code", "SKU A–Z"),
                ("-code", "SKU Z–A"),
                ("sale_price", "Harga jual naik"),
                ("-sale_price", "Harga jual turun"),
            ],
            params.get("sort", "name"),
        )
    )
    body += '<p class="muted">Cari lokal: nama/SKU mengandung teks. Ini bukan pengaturan full-text sumber. Tanggal mengikuti pembuatan master UTC.</p>'
    body += history.filters("/products", params, extra)
    rows = []
    for row in page.items:
        detail = "/master/products/" + row["id"]
        rows.append(
            [
                v.h(row["sku"]),
                v.link(detail, row["name"]),
                v.h(row["category"] or "—"),
                v.h(row["unit"]),
                v.h(products.TYPES[row["product_type"]]),
                ac.amount_display(row["sale_price_minor"]),
                ac.amount_display(row["default_purchase_price_minor"])
                if row["default_purchase_price_minor"] != ""
                else "Belum diisi",
                v.badge("Aktif" if row["active"] else "Arsip", "mint" if row["active"] else "amber"),
                v.link(detail + "/edit", "Ubah / arsip")
                if actor["role"] != "viewer" and row["active"] and v.can_write(detail + "/edit")
                else "—",
            ]
        )
    body += (
        '<p class="muted">Pada layar kecil, fokuskan tabel lalu gunakan tombol panah untuk menggeser.</p><section class="panel">'
        + _table(
            "Daftar produk dan jasa",
            [
                "SKU",
                "Produk / jasa",
                "Kategori",
                "Satuan",
                "Pelacakan",
                "Harga jual",
                "Harga beli default",
                "Status",
                "Pengelolaan",
            ],
            rows,
        )
    )
    body += history.pager("/products", params, page)
    body += (
        v.link("/products/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary")
        + "</section>"
    )
    return ui.UIResult("Produk / jasa", body, "Produk")


def detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, params: dict[str, str]
) -> ui.UIResult:
    row = products.get(conn, identity)
    versions = products.version_page(conn, identity, params)
    path = "/master/products/" + identity
    actions = v.link("/products", "← Produk / jasa", "button secondary")
    if actor["role"] != "viewer" and row["active"] and v.can_write(path + "/edit"):
        actions += v.link(path + "/edit", "Ubah / arsip", "button secondary")
    body = v.page_heading("PRODUK / PROFIL", row["name"], row["sku"], actions)
    fields = [
        ["ID", v.h(identity)],
        ["Status", "Aktif" if row["active"] else "Arsip"],
        ["Pelacakan", v.h(products.TYPES[row["product_type"]])],
        ["Satuan dasar", v.h(row["unit"])],
        ["Harga jual default", ac.amount_display(row["sale_price_minor"])],
        [
            "Harga beli default",
            ac.amount_display(row["default_purchase_price_minor"])
            if row["default_purchase_price_minor"] != ""
            else "Belum diisi",
        ],
        ["Akun pendapatan ID", v.h(row["revenue_account_id"])],
        ["Boleh dijual", "Ya" if row["metadata"].get("sale_enabled", True) else "Tidak"],
        ["Boleh dibeli", "Ya" if row["metadata"].get("purchase_enabled", True) else "Tidak"],
        ["Revisi master", str(row["master_revision"])],
        ["Dibuat UTC", v.h(row["created_utc"])],
    ]
    fields += [
        [v.h(name), v.h(json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value)]
        for name, value in row["metadata"].items()
        if name not in {"purchase_price_minor", "sale_enabled", "purchase_enabled"}
    ]
    body += (
        '<section class="panel"><h2>Profil saat ini</h2>'
        + _table("Profil produk", ["Field", "Nilai"], fields)
        + '</section><p class="muted">Harga beli default adalah pilihan untuk transaksi baru; bukan saldo persediaan atau HPP historis. Histori di bawah hanya snapshot master yang tersimpan, bukan rekonstruksi riwayat harga transaksi.</p>'
    )
    links = []
    targets = [
        ("/trade?" + urlencode({"side": "sale", "product_id": identity}), "Dokumen penjualan"),
        ("/trade?" + urlencode({"side": "purchase", "product_id": identity}), "Dokumen pembelian"),
    ]
    if row["product_type"] == "stock":
        targets.append(("/inventory/" + identity, "Kartu stok · Inventori"))
    for target, label in targets:
        if v.can_read(target):
            links.append(v.link(target, label, "button secondary"))
    if links:
        body += '<div class="form-actions">' + "".join(links) + "</div>"
    history_rows = [
        [
            str(item["revision"]),
            v.h(item["recorded_utc"]),
            v.h(item["actor_id"]),
            "<details><summary>Lihat snapshot master</summary><pre>"
            + v.h(item["snapshot_json"])
            + "</pre></details>",
        ]
        for item in versions.items
    ]
    body += '<section class="panel"><h2>Histori master tersimpan</h2>' + _table(
        "Histori master produk", ["Revisi", "Dicatat UTC", "Aktor ID", "Snapshot terbatas"], history_rows
    )
    body += history.pager(path, params, versions)
    body += (
        v.link(path + "/history/export.csv", "Ekspor seluruh histori master", "button secondary")
        + "</section>"
    )
    return ui.UIResult("Profil produk", body, "Produk")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    match = re.fullmatch(r"/master/products/([^/]+)(/history/export\.csv)?", path)
    if path not in {"/products", "/master/products", "/products/export.csv"} and not match:
        return None
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan aktif diperlukan.")
    if method != "GET":
        # Existing POST /master/products is the gated create service.
        return (
            None
            if path == "/master/products"
            else ui.UIResult(
                status="405 Method Not Allowed",
                content="<p>Profil produk hanya dibaca melalui GET.</p>",
                headers=[("Allow", "GET")],
            )
        )
    if not v.can_read("/products"):
        raise AccessDenied("Izin baca master diperlukan.")
    if path == "/products/export.csv":
        return ui.UIResult(
            stream=history.csv_stream(
                conn, actor, "products", params, products.records(conn, params), products.COLUMNS
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-produk.csv"')],
        )
    if match and match[2]:
        if params:
            raise ac.ValidationError("Ekspor histori tidak menerima filter tambahan.")
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "product-master-history",
                {},
                products.versions(conn, match[1]),
                products.HISTORY_COLUMNS,
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-histori-produk.csv"')],
        )
    return detail(conn, actor, match[1], params) if match else catalog(conn, actor, params)
