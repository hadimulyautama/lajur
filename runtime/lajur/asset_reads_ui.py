"""Asset registry and stored lifecycle reads; financial action handlers stay separate."""

from __future__ import annotations

import re
import sqlite3
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import asset_reads as reads
from . import fixed_assets, history
from . import operations_ui as ui
from . import views as v
from .security import AccessDenied


def _table(headings: list[str], rows: list[list[str]]) -> str:
    return v.table(headings, rows, "Daftar aset").replace(
        '<div class="table-wrap">',
        '<div class="table-wrap" role="region" aria-label="Daftar aset" tabindex="0">',
        1,
    )


def registry(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    page = reads.page(conn, params)
    body = v.page_heading(
        "ASET / RIWAYAT NILAI",
        "Aset tetap",
        "Tanggal filter adalah perolehan asli; nilai dan status adalah keadaan saat ini. Perhitungan sumber belum diklaim setara.",
        ui.action_link("/assets/new", "+ Daftarkan aset", actor),
    )
    body += v.link("/assets/automation", "Otomatisasi penyusutan & antrean", "button secondary")
    body += '<form class="report-filters" method="get" action="/assets">'
    body += v.input_field("Cari nama / ID aset", "q", params.get("q", ""), required=False)
    body += ui.choose(
        "Status", "status", [("all", "Semua"), ("active", "Aktif"), ("disposed", "Dilepas")], params, "all"
    )
    body += ui.choose(
        "Metode", "method", [("", "Semua metode"), *fixed_assets.METHODS.items()], params, required=False
    )
    body += ui.choose(
        "Akun aset",
        "account_id",
        [("", "Semua akun aset"), *reads.account_options(conn)],
        params,
        required=False,
    )
    body += v.input_field(
        "Perolehan dari", "start", params.get("start", ""), "date", required=False
    ) + v.input_field("Perolehan sampai", "end", params.get("end", ""), "date", required=False)
    body += ui.choose(
        "Urutkan",
        "sort",
        [
            ("name", "Nama"),
            ("acquisition_date", "Tanggal perolehan"),
            ("method", "Metode"),
            ("status", "Status"),
            ("cost", "Biaya"),
            ("accumulated", "Akumulasi"),
            ("book", "Nilai buku"),
        ],
        params,
        "name",
    )
    body += ui.choose("Arah", "direction", [("asc", "Naik / A–Z"), ("desc", "Turun / Z–A")], params, "asc")
    body += ui.choose(
        "Baris per halaman", "per_page", [(str(n), str(n)) for n in (25, 50, 100)], params, "25"
    )
    body += (
        '<button class="button primary" type="submit">Terapkan filter</button>'
        + v.link("/assets", "Reset filter", "button secondary")
        + '</form><section class="panel">'
    )
    rows = []
    for row in page.items:
        rows.append(
            [
                v.link("/assets/" + row["id"] + "?" + urlencode(params), row["name"]),
                v.h(row["acquisition_date"]),
                v.h(fixed_assets.METHODS[row["method"]]),
                v.badge("Aktif" if row["status"] == "active" else "Dilepas"),
                ac.amount_display(row["cost_minor"]),
                ac.amount_display(row["accumulated_minor"]),
                ac.amount_display(row["book_value_minor"]),
            ]
        )
    body += _table(
        ["Nama", "Tanggal perolehan", "Metode", "Status", "Biaya kini", "Akumulasi kini", "Nilai buku kini"],
        rows,
    )
    body += history.pager("/assets", params, page)
    body += v.link(
        "/assets/export.csv?" + urlencode(params), "Ekspor seluruh hasil filter", "button secondary"
    )
    body += '<p class="muted">CSV memuat field aset yang ditentukan, bukan seluruh ledger atau raw audit. Fokuskan tabel lalu gunakan tombol panah untuk menggeser.</p></section>'
    return ui.UIResult("Aset tetap", body, "Aset tetap")


def _history_pager(path: str, params: dict[str, str], page: history.Page) -> str:
    def target(number: int) -> str:
        return path + "?" + urlencode({**params, "history_page": number, "history_per_page": page.size})

    body = (
        '<nav class="toolbar" aria-label="Halaman riwayat aset"><span role="status">'
        + str(page.total)
        + " peristiwa · Halaman "
        + str(page.number)
        + " / "
        + str(page.pages)
        + "</span>"
    )
    if page.number > 1:
        body += v.link(target(1), "Awal", "button secondary") + v.link(
            target(page.number - 1), "← Sebelumnya", "button secondary"
        )
    if page.number < page.pages:
        body += v.link(target(page.number + 1), "Berikutnya →", "button secondary") + v.link(
            target(page.pages), "Akhir", "button secondary"
        )
    body += '</nav><form class="report-filters" method="get" action="' + v.h(path) + '">'
    for key, value in params.items():
        if key not in {"history_page", "history_per_page"}:
            body += '<input type="hidden" name="' + v.h(key) + '" value="' + v.h(value) + '">'
    body += (
        ui.choose(
            "Peristiwa per halaman",
            "history_per_page",
            [(str(n), str(n)) for n in (25, 50, 100)],
            params,
            "25",
        )
        + '<button class="button secondary" type="submit">Tampilkan riwayat</button></form>'
    )
    return body


def detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, params: dict[str, str]
) -> ui.UIResult:
    base = {key: value for key, value in params.items() if not key.startswith("history_")}
    if set(params) - reads.FILTERS - {"history_page", "history_per_page"}:
        raise ac.ValidationError("Pilihan riwayat aset tidak didukung.")
    reads.query(conn, base)
    page = reads.event_page(conn, identity, params)
    result = ui._asset_detail(conn, actor, identity, history_rows=page.items)
    result.content = (
        v.link("/assets?" + urlencode(base), "← Kembali ke hasil aset", "button secondary") + result.content
    )
    result.content = result.content.replace(
        '<div class="table-wrap">',
        '<div class="table-wrap" role="region" aria-label="Riwayat aset" tabindex="0">',
        1,
    )
    path = "/assets/" + identity
    result.content += _history_pager(path, params, page)
    result.content += v.link(
        path + "/print?" + urlencode(params), "Cetak seluruh riwayat aset", "button secondary"
    )
    result.content += v.link(
        path + "/history/export.csv?" + urlencode(params),
        "Ekspor seluruh peristiwa tersimpan",
        "button secondary",
    )
    result.content += '<p class="muted">CSV berisi seluruh baris event dan koreksi tersimpan pada field yang ditentukan, bukan raw snapshot/audit, jadwal masa depan atau bukti histori sumber lengkap.</p>'
    return result


def lifecycle_print(conn: sqlite3.Connection, identity: str, params: dict[str, str]) -> ui.UIResult:
    """Printable current values plus every stored event; no financial writes."""
    base = {key: value for key, value in params.items() if key not in {"history_page", "history_per_page"}}
    reads.query(conn, base)
    reads.pagination(params, events=True)
    with reads.read_snapshot(conn):
        item = fixed_assets.asset_summary(conn, identity)
        events = list(reads.events(conn, identity))
    body = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Riwayat aset · " + v.h(item["name"]) + " · Lajur</title>"
        '<link rel="stylesheet" href="/static/app.css">'
        '</head><body class="asset-lifecycle-print"><main>'
        '<p class="small">Dokumen lokal · gunakan Cmd+P atau menu cetak browser untuk mencetak / menyimpan PDF.</p>'
    )
    body += v.page_heading("ASET / CETAK RIWAYAT", item["name"], "ID aset " + identity)
    body += "<p>Nilai dan status adalah keadaan saat ini, bukan rekonstruksi saldo pada tanggal historis. Peristiwa di bawah adalah seluruh catatan tersimpan, bukan jadwal masa depan atau bukti kesetaraan histori sumber.</p>"
    body += '<section class="panel editor"><dl>'
    for label, value in (
        ("Tanggal perolehan asli", item["acquisition_date"]),
        ("Metode", fixed_assets.METHODS[item["method"]]),
        ("Status kini", item["status"]),
        ("Biaya kini", ac.amount_display(item["cost_minor"])),
        ("Akumulasi kini", ac.amount_display(item["accumulated_minor"])),
        ("Nilai buku kini", ac.amount_display(item["book_value_minor"])),
        ("Nilai residu", ac.amount_display(item["residual_minor"])),
    ):
        body += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    body += "</dl></section>"
    rows = []
    for event in events:
        document_id = event.get("document_id")
        reference = "Jurnal tercatat" if document_id else "Tanpa referensi jurnal"
        if document_id and v.can_read("/documents/" + document_id):
            reference = str(event.get("document_number") or document_id)
        rows.append(
            [
                v.h(event["effective_date"]),
                v.h(event["event_type"]),
                v.h(event.get("period_month") or "—"),
                ac.amount_display(event["amount_minor"]),
                v.h(reference),
                v.h(
                    event.get("description")
                    or ("Rincian historis belum tersedia" if not event.get("detail_available", 1) else "")
                ),
            ]
        )
    body += ui.panel(
        "Seluruh peristiwa tersimpan · " + str(len(events)),
        ["Tanggal", "Peristiwa", "Periode", "Nominal", "Jurnal", "Keterangan"],
        rows,
    )
    body += "</main></body></html>"
    return ui.UIResult(body=body.encode("utf-8"), content_type="text/html; charset=utf-8")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    correction = re.fullmatch(r"/assets/([^/]+)/corrections/([^/]+)", path)
    match = re.fullmatch(r"/assets/([^/]+)(/history/export\.csv|/print)?", path)
    if (
        not correction
        and path not in {"/assets", "/assets/export.csv"}
        and (not match or match[1] in {"new", "automation"})
    ):
        return None
    if (
        not actor
        or not actor["active"]
        or actor["role"] not in {"owner", "accountant", "viewer"}
        or not v.can_read("/assets")
    ):
        raise AccessDenied("Izin baca aset perusahaan aktif diperlukan.")
    if method != "GET":
        return ui.UIResult(
            status="405 Method Not Allowed",
            content="<p>Daftar dan riwayat aset hanya dibaca melalui GET.</p>",
            headers=[("Allow", "GET")],
        )
    try:
        if correction:
            if params:
                raise ac.ValidationError("Parameter bukti koreksi tidak didukung.")
            from .asset_correction_history import detail as correction_detail

            return correction_detail(conn, correction[1], correction[2])
        if path == "/assets/export.csv":
            return ui.UIResult(
                stream=history.csv_stream(
                    conn, actor, "asset-registry", params, reads.records(conn, params), reads.COLUMNS
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="lajur-aset.csv"')],
            )
        if match and match[2] == "/print":
            return lifecycle_print(conn, match[1], params)
        if match and match[2]:
            base = {
                key: value for key, value in params.items() if key not in {"history_page", "history_per_page"}
            }
            reads.query(conn, base)
            reads.pagination(params, events=True)
            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "asset-lifecycle",
                    params,
                    reads.events(conn, match[1]),
                    reads.HISTORY_COLUMNS,
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="lajur-riwayat-aset.csv"')],
            )
        if path == "/assets":
            return registry(conn, actor, params)
        assert match is not None
        return detail(conn, actor, match[1], params)
    except ac.ValidationError as exc:
        body = v.page_heading(
            "VALIDASI ASET",
            "Periksa pilihan aset",
            str(exc),
            v.link("/assets", "Reset filter aset", "button secondary"),
        )
        return ui.UIResult("Periksa pilihan aset", body, "Aset tetap", status="422 Unprocessable Entity")
