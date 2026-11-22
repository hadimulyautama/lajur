"""Local presentation only: frozen report settings and generated Code128 labels."""

from __future__ import annotations

import copy
import re
import sqlite3
from pathlib import Path
from typing import Any

from . import accounting as ac
from . import configuration as cfg
from . import views as v


def selected_layout(conn: sqlite3.Connection, identity: str, kind: str) -> dict[str, Any]:
    if kind not in {"report_layout", "barcode_layout"}:
        raise ac.ValidationError("Jenis layout tidak tersedia.")
    record = cfg.get_record(conn, identity)
    if record["kind"] != kind or not record["active"]:
        raise ac.ValidationError("Layout tidak aktif atau bukan jenis yang dipilih pada perusahaan ini.")
    return {
        "id": record["id"],
        "revision": record["revision"],
        "code": record["code"],
        "name": record["name"],
        "kind": kind,
        "attributes": copy.deepcopy(record["attributes"]),
    }


def apply_report_layout(
    conn: sqlite3.Connection, report: dict[str, Any], identity: str = ""
) -> dict[str, Any]:
    """Never changes accounting values, columns, source or verification flags."""
    result = copy.deepcopy(report)
    if not identity:
        return result
    snapshot = selected_layout(conn, identity, "report_layout")
    result["presentation"] = snapshot
    result["calculation_title"] = report["title"]
    result["title"] = snapshot["attributes"]["heading"] + " — " + report["title"]
    return result


def presentation_classes(report: dict[str, Any]) -> str:
    attributes = report.get("presentation", {}).get("attributes", {})
    return (
        "layout-output layout-"
        + ("landscape" if attributes.get("orientation") == "landscape" else "portrait")
        + (" layout-compact" if attributes.get("compact") else "")
    )


def presentation_footer(report: dict[str, Any]) -> str:
    presentation = report.get("presentation", {})
    if not presentation:
        return ""
    return (
        '<footer class="layout-footer"><p>'
        + v.h(presentation["attributes"]["footer"])
        + '</p><p class="small">Layout '
        + v.h(presentation["name"])
        + " · revisi "
        + str(presentation["revision"])
        + "</p></footer>"
    )


def code128_svg(value: str, *, compact: bool = False) -> str:
    """Encode bounded printable ASCII with python-barcode, draw trusted geometry.

    No uploaded SVG, active HTML, URL or user style is accepted. Ten module quiet
    zones and physical module width are retained; printing must use 100% scale.
    """
    from barcode import Code128  # type: ignore[import-untyped]

    if not isinstance(value, str) or not re.fullmatch(r"[\x20-\x7e]{1,40}", value) or not value.strip():
        raise ac.ValidationError(
            "Barcode Code128 harus 1–40 karakter ASCII cetak; tanpa kontrol atau Unicode."
        )
    pattern = Code128(value).build()[0]
    quiet = 10
    width = len(pattern) + quiet * 2
    module = 0.30 if compact else 0.33
    height = 12 if compact else 18
    rectangles = []
    for match in re.finditer("1+", pattern):
        rectangles.append(
            f'<rect x="{quiet + match.start()}" y="0" width="{len(match[0])}" height="{height}" fill="black"/>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{v.h(value)}" '
        f'width="{width * module:.2f}mm" height="{height}mm" viewBox="0 0 {width} {height}" '
        'preserveAspectRatio="none"><title>Code128 '
        + v.h(value)
        + f'</title><rect width="{width}" height="{height}" fill="white"/>'
        + "".join(rectangles)
        + "</svg>"
    )


def barcode_labels(
    conn: sqlite3.Connection, layout_id: str, product_id: str, copies: Any = "1"
) -> dict[str, Any]:
    layout = selected_layout(conn, layout_id, "barcode_layout")
    if not re.fullmatch(r"[1-9][0-9]{0,2}", str(copies)) or int(copies) > 200:
        raise ac.ValidationError("Jumlah label harus bilangan bulat 1–200.")
    cfg.assert_master_active(conn, "products", product_id)
    product = cfg.get_master(conn, "products", product_id)
    value = product["metadata"].get("barcode") or product["sku"]
    svg = code128_svg(value, compact=layout["attributes"]["compact"])
    return {
        "layout": layout,
        "product": {
            "id": product["id"],
            "name": product["name"],
            "sku": product["sku"],
            "revision": product["revision"],
        },
        "value": value,
        "copies": int(copies),
        "svg": svg,
    }


def barcode_html(conn: sqlite3.Connection, labels: dict[str, Any], *, standalone: bool = False) -> bytes:
    layout, product = labels["layout"], labels["product"]
    company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()["name"]
    attributes = layout["attributes"]
    report = {"presentation": layout}
    css = (
        "<style>" + (Path(__file__).parent / "static" / "layouts.css").read_text() + "</style>"
        if standalone
        else '<link rel="stylesheet" href="/static/layouts.css">'
    )
    label = (
        '<article class="barcode-label"><h2>'
        + v.h(attributes["heading"])
        + "</h2><p>"
        + v.h(company)
        + '</p><strong class="barcode-product">'
        + v.h(product["name"])
        + "</strong>"
        + labels["svg"]
        + '<p class="barcode-value">'
        + v.h(labels["value"])
        + "</p><p>SKU: "
        + v.h(product["sku"])
        + '</p><p class="layout-footer">'
        + v.h(attributes["footer"])
        + "</p></article>"
    )
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Label barcode · Lajur</title>'
        + css
        + '</head><body><main class="'
        + presentation_classes(report)
        + '"><p class="print-instructions">Label lokal Code128. Cetak skala 100%; jangan potong area putih di sisi barcode. Gunakan Cmd+P. Uji printer dan pemindai sebelum penggunaan operasional.</p><section class="barcode-sheet">'
        + label * labels["copies"]
        + "</section>"
        + presentation_footer(report)
        + "</main></body></html>"
    ).encode()
