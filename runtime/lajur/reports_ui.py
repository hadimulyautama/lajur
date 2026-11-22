"""Company-scoped report catalog, genuine exports and accessible report tables."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import urlencode, urlsplit

from . import accounting as ac
from . import configuration, enhancements, export_formats, layout_rendering, report_catalog
from . import views as v
from .db import now, transaction
from .operations_ui import UIResult
from .security import AccessDenied

STATES = {
    "implemented": "Tersedia lokal",
    "synthetic_adapter_only": "Adapter simulasi — bukan live",
    "blocked": "Belum dapat dihitung",
    "excluded": "Di luar cakupan",
}
READY = {"implemented", "synthetic_adapter_only"}
FAMILIES = {
    "ledger": "Buku utama",
    "cash": "Kas dan bank",
    "receivables": "Hutang / piutang",
    "trade": "Penjualan / pembelian",
    "inventory": "Inventori",
    "assets": "Aset tetap",
    "history": "Histori",
    "expenses": "Biaya",
    "unavailable": "Cakupan terbatas",
    "enhancements": "Operasional pendukung",
    "providers": "Adapter provider simulasi",
}
DIMENSIONS = ["account_id", "contact_id", "product_id", "warehouse_id", "tag_id"]
FILTER_LABELS = {
    "account_id": "Akun",
    "contact_id": "Kontak",
    "product_id": "Produk",
    "warehouse_id": "Gudang",
    "tag_id": "Tag",
}
PER_PAGE = [25, 50, 100]
CURRENT = "Katalog laporan"


def _reader(actor: sqlite3.Row | dict[str, Any]) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Autentikasi perusahaan aktif diperlukan untuk membaca laporan.")


def _url(path: str, params: dict[str, Any] | None = None) -> str:
    selected = {key: value for key, value in (params or {}).items() if value not in {"", None}}
    return path + ("?" + urlencode(selected) if selected else "")


def _descriptor(slug: str) -> dict[str, Any]:
    descriptor = next((item for item in report_catalog.catalog() if item["id"] == slug), None)
    if not descriptor:
        raise LookupError()
    return descriptor


def _supported(descriptor: dict[str, Any]) -> set[str]:
    declared = descriptor.get("supported_filters")
    if declared is not None:
        return set(declared)
    # Conservative fallback while a backend descriptor evolves; never present a
    # selector as functional if the family does not apply it.
    filters = {"start", "end", "as_of"}
    if descriptor["family"] == "ledger" and descriptor["variant"] in {"ledger", "subsidiary"}:
        filters.add("account_id")
    if descriptor["family"] == "inventory" and descriptor["variant"] in {
        "summary",
        "warehouse",
        "low_stock",
        "movements",
        "adjustment",
        "transfer",
        "production",
    }:
        filters.update({"warehouse_id", "product_id"})
    if descriptor["family"] == "inventory" and descriptor["variant"] in {"material_usage", "material_tags"}:
        filters.add("tag_id")
    return filters


def _options(conn: sqlite3.Connection, name: str) -> list[tuple[str, str]]:
    queries = {
        "account_id": "SELECT id,code,name FROM accounts ORDER BY code",
        "contact_id": "SELECT id,code,name FROM contacts ORDER BY name",
        "product_id": "SELECT id,sku code,name FROM products ORDER BY name",
        "warehouse_id": "SELECT id,code,name FROM inventory_warehouses ORDER BY name",
        "tag_id": "SELECT id,code,name FROM configuration_records WHERE kind='tag' ORDER BY name",
    }
    return [(row["id"], row["code"] + " · " + row["name"]) for row in conn.execute(queries[name])]


def _today(descriptor: dict[str, Any]) -> str:
    if descriptor.get("date_basis") == "recorded_utc":
        return datetime.now(UTC).date().isoformat()
    return date.today().isoformat()


def _filters(conn: sqlite3.Connection, descriptor: dict[str, Any], params: dict[str, str]) -> dict[str, Any]:
    if any(key in params for key in {"company_id", "tenant_id", "company", "database", "db_path"}):
        raise ac.ValidationError("Perusahaan ditentukan oleh sesi dan keanggotaan, bukan parameter laporan.")
    today = _today(descriptor)
    end = ac.iso_date(params.get("end") or params.get("as_of") or today)
    start = ac.iso_date(params.get("start") or end[:7] + "-01")
    if params.get("end") and params.get("as_of") and params["end"] != params["as_of"]:
        raise ac.ValidationError("Tanggal akhir dan posisi per tanggal tidak boleh berbeda.")
    if start > end:
        raise ac.ValidationError("Awal periode harus sebelum akhir periode.")
    result: dict[str, Any] = {"start": start, "end": end}
    supported = _supported(descriptor)
    if params.get("account") and params.get("account_id") and params["account"] != params["account_id"]:
        raise ac.ValidationError("Filter akun berulang tidak konsisten.")
    canonical = {**params, "account_id": params.get("account_id") or params.get("account", "")}
    for key in DIMENSIONS:
        value = canonical.get(key)
        if not value:
            continue
        if key not in supported:
            raise ac.ValidationError(
                FILTER_LABELS[key]
                + " belum didukung untuk perhitungan laporan ini. Jalankan tanpa filter tersebut."
            )
        if value not in {identity for identity, _ in _options(conn, key)}:
            raise ac.ValidationError(FILTER_LABELS[key] + " tidak ditemukan pada perusahaan aktif.")
        result[key] = value
    return result


def _presentation_params(conn: sqlite3.Connection, params: dict[str, str]) -> dict[str, str]:
    identity = params.get("layout_id", "")
    if identity:
        layout_rendering.selected_layout(conn, identity, "report_layout")
    return {"layout_id": identity} if identity else {}


def _pagination(params: dict[str, str], count: int) -> tuple[int, int, int]:
    raw_page, raw_size = str(params.get("page") or "1"), str(params.get("per_page") or "50")
    if not re.fullmatch(r"[1-9][0-9]{0,8}", raw_page) or raw_size not in {str(value) for value in PER_PAGE}:
        raise ac.ValidationError("Halaman harus bilangan positif dan ukuran halaman 25, 50, atau 100.")
    size = int(raw_size)
    maximum = max(1, (count + size - 1) // size)
    page = int(raw_page)
    if page > maximum:
        raise ac.ValidationError(
            "Halaman melewati hasil laporan. Kembali ke halaman pertama setelah mengganti filter."
        )
    return page, size, maximum


def _pager(path: str, params: dict[str, Any], page: int, size: int, maximum: int, count: int) -> str:
    first, last = ((page - 1) * size + 1, min(page * size, count)) if count else (0, 0)
    html = (
        '<div class="panel-heading"><span role="status">Baris '
        + str(first)
        + "–"
        + str(last)
        + " dari "
        + str(count)
        + '</span><nav aria-label="Halaman hasil">'
    )
    if page > 1:
        html += v.link(
            _url(path, {**params, "page": page - 1, "per_page": size}), "← Sebelumnya", "button secondary"
        )
    html += "<span>Halaman " + str(page) + " / " + str(maximum) + "</span>"
    if page < maximum:
        html += v.link(
            _url(path, {**params, "page": page + 1, "per_page": size}), "Berikutnya →", "button secondary"
        )
    return html + "</nav></div>"


def _select(label: str, name: str, choices: list[tuple[str, str]], value: str = "") -> str:
    return v.select(label, name, choices, value).replace(" required>", ">")


def _filter_form(conn: sqlite3.Connection, descriptor: dict[str, Any], params: dict[str, Any]) -> str:
    today = _today(descriptor)
    end = params.get("end") or params.get("as_of") or today
    start = params.get("start") or str(end)[:7] + "-01"
    html = (
        '<form class="panel editor" method="get" action="/catalog/'
        + v.h(descriptor["id"])
        + '"><div class="form-grid">'
    )
    html += v.input_field("Dari", "start", start, "date") + v.input_field(
        "Sampai / posisi per tanggal", "end", end, "date"
    )
    for name in DIMENSIONS:
        if name in _supported(descriptor):
            selected = params.get(name) or (params.get("account") if name == "account_id" else "") or ""
            html += _select(
                FILTER_LABELS[name] + " (opsional)",
                name,
                _options(conn, name),
                str(selected),
            )
    html += _select(
        "Layout laporan (opsional)",
        "layout_id",
        [(item["id"], item["name"]) for item in configuration.list_records(conn, "report_layout")],
        str(params.get("layout_id") or ""),
    )
    html += _select(
        "Baris per halaman",
        "per_page",
        [(str(value), str(value)) for value in PER_PAGE],
        str(params.get("per_page") or "50"),
    )
    html += (
        '</div><div class="form-actions">'
        + v.link("/catalog/" + descriptor["id"], "Reset filter", "button secondary")
        + '<button class="button primary" type="submit">Terapkan filter</button></div></form>'
    )
    return html


def _catalog_page(params: dict[str, str]) -> UIResult:
    catalog = report_catalog.catalog()
    state = params.get("status", "")
    family = params.get("family", "")
    if state and state not in STATES:
        raise ac.ValidationError("Status katalog tidak tersedia.")
    if family and family not in {item["family"] for item in catalog}:
        raise ac.ValidationError("Keluarga laporan tidak tersedia.")
    query = params.get("q", "").strip().casefold()
    selected = [
        item
        for item in catalog
        if (not state or item["status"] == state)
        and (not family or item["family"] == family)
        and (not query or query in (item["name"] + " " + item["blocker"]).casefold())
    ]
    page, size, maximum = _pagination(params, len(selected))
    html = v.page_heading(
        "LAPORAN / KATALOG BUKTI",
        "Katalog laporan",
        str(len(catalog))
        + " leaf sumber dipetakan. Tersedia lokal berarti dihitung dari model perusahaan aktif; status terbatas tidak ditampilkan sebagai angka nol.",
    )
    html += (
        '<section class="metrics" aria-label="Status katalog">'
        + "".join(
            '<article class="metric"><span>'
            + v.h(label)
            + "</span><strong>"
            + str(sum(item["status"] == key for item in catalog))
            + "</strong><small>"
            + ("Perhitungan lokal" if key == "implemented" else "Alasan tersedia per leaf")
            + "</small></article>"
            for key, label in STATES.items()
        )
        + "</section>"
    )
    html += (
        '<form class="panel editor report-catalog-search" method="get" action="/catalog"><div class="form-grid">'
        + v.input_field("Cari nama laporan atau batas", "q", params.get("q", ""), required=False)
        + _select("Status", "status", list(STATES.items()), state)
        + _select(
            "Kelompok",
            "family",
            sorted([(key, FAMILIES.get(key, key)) for key in {item["family"] for item in catalog}]),
            family,
        )
        + _select(
            "Baris per halaman", "per_page", [(str(value), str(value)) for value in PER_PAGE], str(size)
        )
        + '</div><div class="form-actions">'
        + v.link("/catalog", "Reset", "button secondary")
        + '<button class="button primary" type="submit">Cari laporan</button></div></form>'
    )
    rows = [
        [
            v.link("/catalog/" + item["id"], item["name"]),
            v.h(FAMILIES.get(item["family"], item["family"])),
            v.badge(STATES[item["status"]], "mint" if item["status"] == "implemented" else "amber"),
            v.h(item["blocker"] or "Lihat metode, periode, filter yang tersedia, dan catatan perhitungan."),
        ]
        for item in selected[(page - 1) * size : page * size]
    ]
    html += (
        '<section class="panel">'
        + v.table(["Laporan", "Kelompok", "Status", "Batas / catatan"], rows, "Laporan perusahaan aktif")
        + _pager("/catalog", params, page, size, maximum, len(selected))
        + "</section>"
    )
    return UIResult("Katalog laporan", html, CURRENT)


def _local_link(raw: Any) -> str | None:
    if (
        not isinstance(raw, str)
        or not raw.startswith("/")
        or raw.startswith("//")
        or "\\" in raw
        or any(ord(char) < 32 for char in raw)
    ):
        return None
    parsed = urlsplit(raw)
    allowed = (
        "/documents/",
        "/trade/",
        "/assets/",
        "/inventory/",
        "/files/",
        "/staging/",
        "/bank/",
        "/claims/",
        "/shipping/",
        "/quotas/",
        "/catalog/",
        "/reports",
    )
    return raw if not parsed.scheme and not parsed.netloc and raw.startswith(allowed) else None


def _formatted(value: Any, kind: str) -> str:
    if value is None or value == "":
        return "—"
    if kind == "money":
        if type(value) is not int:
            raise ac.ValidationError(
                "Perhitungan laporan menghasilkan nominal yang tidak bertipe integer presisi."
            )
        return '<span class="money">' + v.h(ac.amount_display(value)) + "</span>"
    if kind == "quantity":
        return v.h(export_formats.exact_decimal(value, 1000).rstrip("0").rstrip("."))
    if kind == "integer":
        if type(value) is not int:
            raise ac.ValidationError("Perhitungan laporan menghasilkan jumlah yang bukan integer.")
        return v.h(str(value))
    if isinstance(value, (list, dict)):
        return v.h(json.dumps(value, ensure_ascii=False, sort_keys=True))
    return v.h(value)


def _table(report: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    columns = report["columns"]
    has_sources = any(_local_link(row.get("_url")) for row in rows)
    headers = [column["label"] for column in columns] + (["Sumber"] if has_sources else [])
    formatted = []
    for row in rows:
        cells = [_formatted(row.get(column["key"]), column["type"]) for column in columns]
        if has_sources:
            target = _local_link(row.get("_url"))
            cells.append(v.link(target, "Telusuri →") if target else "—")
        formatted.append(cells)
    return v.table(headers, formatted, report["title"])


def _totals(report: dict[str, Any]) -> str:
    rows = []
    for key, value in report.get("totals", {}).items():
        kind = export_formats.total_kind(key, report["columns"]) if type(value) is int else "text"
        label = key.removesuffix("_minor").removesuffix("_milli").replace("_", " ").capitalize()
        rows.append([v.h(label), _formatted(value, kind)])
    return (
        '<section class="panel"><div class="panel-heading"><h2>Total & kontrol seluruh hasil filter</h2></div>'
        + v.table(["Kontrol", "Nilai"], rows)
        + "</section>"
        if rows
        else ""
    )


def _unavailable(descriptor: dict[str, Any]) -> UIResult:
    state = descriptor["status"]
    html = v.page_heading(
        "LAPORAN / STATUS CAKUPAN",
        descriptor["name"],
        STATES[state],
        v.link("/catalog", "← Katalog", "button secondary"),
    )
    html += (
        '<section class="panel editor" data-report-state="'
        + v.h(state)
        + '"><h2>'
        + v.h(STATES[state])
        + "</h2><p>"
        + v.h(descriptor["blocker"])
        + "</p><p>Tidak ada perhitungan atau ekspor angka untuk leaf ini. Status ini tidak berarti nilai transaksi atau saldo nol.</p></section>"
    )
    return UIResult(descriptor["name"], html, CURRENT)


def _report_page(conn: sqlite3.Connection, descriptor: dict[str, Any], params: dict[str, str]) -> UIResult:
    if descriptor["status"] not in READY:
        return _unavailable(descriptor)
    filters = _filters(conn, descriptor, params)
    presentation = _presentation_params(conn, params)
    with transaction(conn):
        report = report_catalog.run_report(conn, descriptor["id"], filters)
        report = layout_rendering.apply_report_layout(conn, report, presentation.get("layout_id", ""))
    if report["status"] not in READY:
        return _unavailable({**descriptor, "status": report["status"], "blocker": " ".join(report["notes"])})
    page, size, maximum = _pagination(params, len(report["rows"]))
    clean = {**filters, **presentation, "per_page": size}
    output_filters = {**filters, **presentation}
    actions = (
        v.link(_url("/catalog/" + descriptor["id"] + "/export.csv", filters), "Unduh CSV", "button secondary")
        + v.link(
            _url("/catalog/" + descriptor["id"] + "/export.xlsx", output_filters),
            "Excel XLSX",
            "button secondary",
        )
        + v.link(
            _url("/catalog/" + descriptor["id"] + "/print", output_filters),
            "Dokumen cetak",
            "button secondary",
        )
    )
    html = v.page_heading(
        "LAPORAN / " + FAMILIES.get(descriptor["family"], descriptor["family"]).upper(),
        report["title"],
        filters["start"] + " — " + filters["end"],
        actions,
    )
    html += _filter_form(conn, descriptor, {**params, **filters})
    html += (
        '<section class="panel editor"><h2>Dasar perhitungan</h2><ul>'
        + "".join("<li>" + v.h(note) + "</li>" for note in report["notes"])
        + '</ul><p class="small">Filter dimensi yang ditampilkan adalah filter yang diterapkan backend. Ekspor memuat seluruh hasil filter, bukan hanya halaman ini.</p></section>'
    )
    html += '<div class="' + layout_rendering.presentation_classes(report) + '">'
    html += (
        '<section class="panel" data-report-state="'
        + v.h(report["status"])
        + '">'
        + _table(report, report["rows"][(page - 1) * size : page * size])
        + _pager("/catalog/" + descriptor["id"], clean, page, size, maximum, len(report["rows"]))
        + "</section>"
    )
    html += _totals(report)
    html += layout_rendering.presentation_footer(report) + "</div>"
    return UIResult(report["title"], html, CURRENT)


def _print_bytes(conn: sqlite3.Connection, report: dict[str, Any], filters: dict[str, Any]) -> bytes:
    if len(report["rows"]) > 10_000:
        raise ac.ValidationError(
            "Dokumen cetak melebihi 10.000 baris. Persempit filter; CSV/Excel tersedia untuk ekspor yang lebih besar."
        )
    company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()["name"]
    dimensions = [
        "<li>" + v.h(FILTER_LABELS[key]) + ": " + v.h(dict(_options(conn, key))[str(filters[key])]) + "</li>"
        for key in DIMENSIONS
        if filters.get(key)
    ]
    filter_summary = (
        '<section class="panel editor"><h2>Filter laporan</h2><ul>' + "".join(dimensions) + "</ul></section>"
        if dimensions
        else ""
    )
    html = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(report["title"])
        + ' · Lajur</title><link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/layouts.css"></head><body><main class="'
        + layout_rendering.presentation_classes(report)
        + '"><p class="small print-instructions">Gunakan Cmd+P atau menu cetak browser untuk mencetak / menyimpan PDF.</p>'
        + v.page_heading(company, report["title"], filters["start"] + " — " + filters["end"])
        + filter_summary
        + (
            '<section class="panel editor"><strong>SIMULASI DATA SINTETIS — BELUM TERVERIFIKASI LIVE</strong><p>Mode data: synthetic_provider_simulation; live_verified=false. Tidak ada aktivitas provider nyata atau meterai sah.</p></section>'
            if report.get("status") == "synthetic_adapter_only"
            else ""
        )
        + '<section class="panel">'
        + _table(report, report["rows"])
        + "</section>"
        + _totals(report)
        + layout_rendering.presentation_footer(report)
        + '<section class="panel editor"><h2>Catatan</h2><ul>'
        + "".join("<li>" + v.h(note) + "</li>" for note in report["notes"])
        + '</ul><p class="small">Dibuat UTC '
        + v.h(now())
        + " · hanya perusahaan aktif.</p></section></main></body></html>"
    )
    content = html.encode()
    if len(content) > export_formats.MAX_BYTES:
        raise ac.ValidationError("Dokumen cetak melebihi 20 MiB; persempit filter.")
    return content


def _export(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    descriptor: dict[str, Any],
    params: dict[str, str],
    kind: str,
) -> UIResult:
    if descriptor["status"] not in READY:
        raise ac.ValidationError("Ekspor tidak tersedia: " + descriptor["blocker"])
    filters = _filters(conn, descriptor, params)
    presentation = _presentation_params(conn, params)
    if kind == "csv":
        if presentation:
            raise ac.ValidationError(
                "CSV memakai data kanonis tanpa layout. Pilih Excel atau dokumen cetak untuk layout."
            )
        metadata, content = enhancements.report_export(conn, actor, descriptor["id"], filters)
    else:
        with transaction(conn):
            report = report_catalog.run_report(conn, descriptor["id"], filters)
            report = layout_rendering.apply_report_layout(conn, report, presentation.get("layout_id", ""))
            if report["status"] not in READY:
                raise ac.ValidationError("Laporan belum tersedia untuk ekspor angka.")
            company = conn.execute("SELECT name FROM company WHERE id=1").fetchone()["name"]
            content = (
                export_formats.xlsx_bytes(report, company_name=company, filters=filters, generated_at=now())
                if kind == "xlsx"
                else _print_bytes(conn, report, filters)
            )
            metadata = enhancements.log_export(
                conn,
                actor,
                descriptor["id"],
                filters,
                kind,
                content,
                len(report["rows"]),
                title=report["title"],
                presentation=report.get("presentation"),
            )
    content_type = metadata.get("content_type") or (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if kind == "xlsx"
        else "text/html; charset=utf-8"
    )
    disposition = (
        metadata.get("content_disposition")
        or ("inline" if kind == "print" else "attachment")
        + '; filename="'
        + descriptor["id"]
        + (".xlsx" if kind == "xlsx" else ".html")
        + '"'
    )
    if kind == "print":
        disposition = 'inline; filename="' + metadata["filename"] + '"'
    return UIResult(body=content, content_type=content_type, headers=[("Content-Disposition", disposition)])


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
    if path != "/catalog" and not path.startswith("/catalog/"):
        return None
    _reader(user)
    if method != "GET":
        return UIResult(
            "Metode tidak tersedia",
            "<p>Katalog dan ekspor laporan dibuka melalui GET.</p>",
            CURRENT,
            status="405 Method Not Allowed",
            headers=[("Allow", "GET")],
        )
    descriptor: dict[str, Any] | None = None
    try:
        if path == "/catalog":
            return _catalog_page(params)
        match = re.fullmatch(r"/catalog/([a-z0-9-]+)(?:/(export\.csv|export\.xlsx|print))?", path)
        if not match:
            raise LookupError()
        descriptor = _descriptor(match[1])
        if not match[2]:
            return _report_page(conn, descriptor, params)
        return _export(
            conn,
            user,
            descriptor,
            params,
            {"export.csv": "csv", "export.xlsx": "xlsx", "print": "print"}[match[2]],
        )
    except ac.ValidationError as error:
        html = (
            v.page_heading(
                "LAPORAN / VALIDASI",
                descriptor["name"] if descriptor else "Periksa filter katalog",
                "Permintaan laporan tidak dihitung dengan filter yang tidak sesuai.",
            )
            + '<div class="alert error" role="alert">'
            + v.h(str(error))
            + "</div>"
        )
        if descriptor and descriptor["status"] in READY:
            html += _filter_form(conn, descriptor, params)
        html += v.link(
            "/catalog/" + descriptor["id"] if descriptor else "/catalog",
            "Kembali ke laporan" if descriptor else "Reset katalog",
            "button secondary",
        )
        return UIResult("Periksa filter laporan", html, CURRENT, status="422 Unprocessable Content")
