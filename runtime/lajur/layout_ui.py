"""Read-only operational report-layout selection and local barcode printing."""

from __future__ import annotations

import hashlib
import re
import sqlite3
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import configuration as cfg
from . import layout_rendering as rendering
from . import report_catalog
from . import views as v
from .configuration_ui import UIResult
from .db import audit, transaction
from .security import AccessDenied


def _reader(actor: sqlite3.Row) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan aktif diperlukan untuk membaca layout perusahaan.")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    del csrf, values
    if path != "/layouts" and not path.startswith("/layouts/"):
        return None
    _reader(user)
    if method != "GET":
        return UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET")])
    if any(key in params for key in {"company_id", "tenant_id", "company", "database", "db_path"}):
        raise ac.ValidationError("Perusahaan layout ditentukan oleh sesi, bukan parameter.")
    if path in {"/layouts", "/layouts/reports", "/layouts/barcodes"}:
        html = v.page_heading(
            "PENGATURAN / OUTPUT LOKAL",
            "Layout laporan & barcode",
            "Pilih definisi aktif untuk menerapkan judul, footer, orientasi, dan tampilan ringkas. Tidak mengubah jurnal atau data historis.",
        )
        for kind, target in [("report_layout", "reports"), ("barcode_layout", "barcodes")]:
            if path != "/layouts" and path != "/layouts/" + target:
                continue
            records = cfg.list_records(conn, kind)
            html += '<section class="panel editor"><h2>' + v.h(cfg.KINDS[kind]) + "</h2>"
            html += v.table(
                ["Kode", "Nama", "Revisi", "Tindakan"],
                [
                    [
                        v.h(item["code"]),
                        v.h(item["name"]),
                        str(item["revision"]),
                        v.link("/layouts/" + target + "/" + item["id"], "Gunakan layout →"),
                    ]
                    for item in records
                ],
            )
            if user["role"] == "owner":
                html += v.link("/configuration/new?kind=" + kind, "Tambah definisi", "button secondary")
            html += "</section>"
        return UIResult("Layout laporan & barcode", html, "Pengaturan")
    match = re.fullmatch(r"/layouts/(reports|barcodes)/([^/]+)(?:/(print|download))?", path)
    if not match:
        raise LookupError()
    family, identity, action = match.groups()
    kind = "report_layout" if family == "reports" else "barcode_layout"
    layout = rendering.selected_layout(conn, identity, kind)
    if family == "reports":
        if action:
            raise LookupError()
        ready = [
            x for x in report_catalog.catalog() if x["status"] in {"implemented", "synthetic_adapter_only"}
        ]
        report_id = params.get("report_id", "")
        if report_id:
            if report_id not in {x["id"] for x in ready}:
                raise ac.ValidationError("Laporan tidak memiliki perhitungan yang tersedia.")
            dates = {key: ac.iso_date(params[key]) for key in ["start", "end"] if params.get(key)}
            return UIResult(
                redirect="/catalog/" + report_id + "?" + urlencode({**dates, "layout_id": identity})
            )
        html = v.page_heading(
            "LAYOUT / LAPORAN",
            layout["name"],
            "Pilih laporan; CSV tetap berisi data kanonis tanpa gaya layout.",
        )
        html += '<form class="panel editor" method="get"><div class="form-grid">'
        html += v.select("Laporan", "report_id", [(x["id"], x["name"]) for x in ready])
        html += v.input_field("Dari (opsional)", "start", type_="date", required=False)
        html += v.input_field("Sampai (opsional)", "end", type_="date", required=False)
        html += '</div><button class="button primary" type="submit">Pratinjau laporan</button></form>'
        return UIResult(layout["name"], html, "Pengaturan")
    product_id = params.get("product_id", "")
    copies = params.get("copies", "1")
    if action:
        with transaction(conn):
            labels = rendering.barcode_labels(conn, identity, product_id, copies)
            content = rendering.barcode_html(conn, labels, standalone=action == "download")
            audit(
                conn,
                user["id"],
                "barcode.rendered",
                "product",
                product_id,
                {key: value for key, value in labels.items() if key != "svg"}
                | {"sha256": hashlib.sha256(content).hexdigest(), "format": "html", "action": action},
            )
        return UIResult(
            body=content,
            content_type="text/html; charset=utf-8",
            headers=[
                (
                    "Content-Disposition",
                    ("inline" if action == "print" else "attachment") + '; filename="label-code128.html"',
                )
            ],
        )
    products = [
        row
        for row in conn.execute("SELECT id,sku,name FROM products ORDER BY name")
        if cfg.master_is_active(conn, "products", row["id"])
    ]
    html = v.page_heading(
        "LAYOUT / BARCODE PRODUK",
        layout["name"],
        "Code128 dari metadata barcode produk, atau SKU bila kosong. 1–40 karakter ASCII cetak. Ini label produk lokal; tidak mengaktifkan POS.",
    )
    html += '<form class="panel editor" method="get" action="' + v.h(path) + '/print"><div class="form-grid">'
    html += v.select(
        "Produk aktif", "product_id", [(x["id"], x["sku"] + " · " + x["name"]) for x in products], product_id
    )
    html += v.input_field("Jumlah salinan", "copies", copies, "number", extra='min="1" max="200" step="1"')
    html += '</div><div class="form-actions"><button class="button primary" type="submit">Pratinjau & cetak</button>'
    html += (
        '<button class="button secondary" type="submit" formaction="'
        + v.h(path)
        + '/download">Unduh HTML mandiri</button></div></form>'
    )
    return UIResult(layout["name"], html, "Pengaturan")
