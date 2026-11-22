"""In-memory report formats with explicit spreadsheet precision and text safety."""

from __future__ import annotations

import io
import json
import re
from decimal import Decimal, localcontext
from typing import Any

from .accounting import ValidationError

MAX_ROWS = 100_000
MAX_CELLS = 1_000_000
MAX_BYTES = 20 * 1024 * 1024
MAX_TEXT = 32_767
EXCEL_SAFE_DIGITS = 15


def exact_decimal(value: int, scale: int) -> str:
    if type(value) is not int or scale not in {1, 100, 1000}:
        raise ValidationError("Nilai laporan tidak sesuai tipe integer presisi yang dinyatakan.")
    sign = "-" if value < 0 else ""
    major, minor = divmod(abs(value), scale)
    return sign + str(major) if scale == 1 else f"{sign}{major}.{minor:0{len(str(scale)) - 1}}"


def _text(value: Any) -> str:
    raw = (
        json.dumps(value, ensure_ascii=False, sort_keys=True)
        if isinstance(value, (dict, list))
        else str(value)
    )
    # Preserve unsupported XML controls visibly instead of silently discarding text.
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", lambda match: "\\u" + f"{ord(match[0]):04x}", raw)
    if len(raw) > MAX_TEXT:
        raise ValidationError(
            "Satu sel melebihi batas 32.767 karakter Excel. Gunakan CSV atau persempit rincian."
        )
    return raw


def spreadsheet_value(value: Any, kind: str) -> tuple[Any, str, bool]:
    """Return value, number format, force-text. Financial input never passes through float."""
    if value is None or value == "":
        return "", "General", True
    if kind in {"money", "quantity", "integer"}:
        if type(value) is not int:
            raise ValidationError("Nilai numerik laporan harus integer sesuai kontrak tipe.")
        scale = 100 if kind == "money" else 1000 if kind == "quantity" else 1
        exact = exact_decimal(value, scale)
        if len(str(abs(value))) > EXCEL_SAFE_DIGITS:
            return exact, "@", True
        if scale == 1:
            return value, "#,##0", False
        with localcontext() as context:
            context.prec = max(40, len(str(abs(value))) + 8)
            decimal = Decimal(value) / Decimal(scale)
        return decimal, "#,##0.00" if kind == "money" else "#,##0.000", False
    return _text(value), "@", True


def _set_text(cell: Any, value: Any) -> None:
    cell.value = _text(value)
    cell.data_type = "s"


def _write_value(cell: Any, value: Any, kind: str) -> None:
    converted, number_format, force_text = spreadsheet_value(value, kind)
    cell.value = converted
    cell.number_format = number_format
    if force_text:
        cell.data_type = "s"


def total_kind(key: str, columns: list[dict[str, Any]]) -> str:
    declared = next((str(column["type"]) for column in columns if column["key"] == key), None)
    if declared:
        return declared
    if key.endswith("_minor"):
        return "money"
    if key.endswith("_milli"):
        return "quantity"
    return "integer"


def xlsx_bytes(
    report: dict[str, Any],
    *,
    company_name: str = "",
    filters: dict[str, Any] | None = None,
    generated_at: str = "",
) -> bytes:
    """Produce genuine OOXML XLSX, never a mislabeled legacy XLS/CSV file."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    if report.get("status") not in {"implemented", "synthetic_adapter_only"}:
        raise ValidationError("Laporan yang diblokir atau dikecualikan tidak memiliki ekspor angka.")
    columns, rows = report["columns"], report["rows"]
    if not columns:
        raise ValidationError("Tidak ada struktur kolom laporan untuk diekspor.")
    if len(rows) > MAX_ROWS or (len(rows) + 1) * (len(columns) + 1) > MAX_CELLS:
        raise ValidationError("Hasil melebihi batas ekspor Excel. Persempit periode atau filter.")
    book = Workbook()
    sheet = book.active
    if sheet is None:
        raise ValidationError("Workbook tidak dapat disiapkan.")
    sheet.title = "Laporan"
    book.properties.creator = "Lajur"
    book.properties.title = _text(report["title"])
    book.properties.subject = "Laporan lokal perusahaan aktif"
    book.properties.description = "IDR = 0,01; kuantitas = 0,001. Nilai di luar 15 digit integer terskala disimpan sebagai teks presisi."
    ink = "153B3D"
    mint = "E3F2E8"
    _set_text(sheet.cell(1, 1), report["title"])
    sheet.cell(1, 1).font = Font(size=19, bold=True, color=ink)
    _set_text(sheet.cell(2, 1), company_name)
    period = report.get("period", {})
    _set_text(
        sheet.cell(3, 1), "Periode " + str(period.get("start", "")) + " — " + str(period.get("end", ""))
    )
    _set_text(
        sheet.cell(4, 1),
        "IDR; jumlah presisi. Sel di luar batas 15 digit Excel disimpan sebagai teks, bukan dibulatkan.",
    )
    has_source = any(row.get("_url") for row in rows)
    headers = [str(column["label"]) for column in columns] + (["Sumber lokal"] if has_source else [])
    for index, label in enumerate(headers, start=1):
        cell = sheet.cell(5, index)
        _set_text(cell, label)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=ink)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        sheet.column_dimensions[get_column_letter(index)].width = min(52, max(15, len(label) + 3))
    for row_number, row in enumerate(rows, start=6):
        for index, column in enumerate(columns, start=1):
            cell = sheet.cell(row_number, index)
            _write_value(cell, row.get(column["key"], ""), column["type"])
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=column["type"] == "text",
                horizontal="right" if column["type"] in {"money", "quantity", "integer"} else "left",
            )
            if row_number % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F4F7F1")
        if has_source:
            _set_text(sheet.cell(row_number, len(columns) + 1), row.get("_url") or "")
    sheet.freeze_panes = "A6"
    sheet.auto_filter.ref = "A5:" + get_column_letter(len(headers)) + str(max(5, len(rows) + 5))
    sheet.sheet_view.showGridLines = False
    sheet.print_title_rows = "1:5"
    sheet.print_options.horizontalCentered = True
    presentation = report.get("presentation", {})
    layout = presentation.get("attributes", {})
    sheet.page_setup.orientation = "landscape" if layout.get("orientation") == "landscape" else "portrait"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    if sheet.sheet_properties.pageSetUpPr is not None:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    if layout.get("compact"):
        sheet.sheet_format.defaultRowHeight = 12
        for cells in sheet.iter_rows(min_row=6):
            for cell in cells:
                cell.font = Font(size=9, color=ink)
    if layout.get("footer"):
        # Excel footer syntax gives '&' special meaning. Keep user text literal
        # in a cell rather than injecting printer field codes.
        _set_text(sheet.cell(len(rows) + 7, 1), layout["footer"])
        sheet.cell(len(rows) + 7, 1).alignment = Alignment(wrap_text=True)
    totals = book.create_sheet("Ringkasan")
    for index, label in enumerate(["Kontrol / total", "Nilai"], start=1):
        _set_text(totals.cell(1, index), label)
        totals.cell(1, index).font = Font(bold=True, color=ink)
        totals.cell(1, index).fill = PatternFill("solid", fgColor=mint)
    for row_number, (key, value) in enumerate(report.get("totals", {}).items(), start=2):
        _set_text(totals.cell(row_number, 1), key)
        kind = total_kind(key, columns) if type(value) is int else "text"
        _write_value(totals.cell(row_number, 2), value, kind)
    totals.column_dimensions["A"].width = 45
    totals.column_dimensions["B"].width = 28
    metadata = book.create_sheet("Metadata")
    information = [
        ("Perusahaan", company_name),
        ("Laporan", report["title"]),
        ("Leaf sumber", report.get("source_leaf", report["title"])),
        ("Status", report["status"]),
        ("Dibuat UTC", generated_at),
        ("Filter", json.dumps(filters or {}, ensure_ascii=False, sort_keys=True)),
        ("Jumlah baris", str(len(rows))),
        (
            "Presisi",
            "Money integer 0,01 IDR; quantity integer 0,001. Integer terskala >15 digit disimpan teks persis.",
        ),
        (
            "Keamanan teks",
            "Sel teks dipaksa string; tidak ada formula, macro, link eksternal atau DDE yang dibuat.",
        ),
    ]
    if report.get("status") == "synthetic_adapter_only":
        information += [
            ("Mode data", report.get("data_mode", "synthetic_provider_simulation")),
            ("Verifikasi", report.get("verification", "synthetic_adapter_only")),
            ("Live terverifikasi", "false"),
            (
                "Penanda",
                "SIMULASI TIDAK SAH"
                if report.get("source_leaf") == "Laporan E-meterai"
                else "SIMULASI DATA SINTETIS — BELUM TERVERIFIKASI LIVE",
            ),
        ]
    information += [
        ("Catatan " + str(index), note) for index, note in enumerate(report.get("notes", []), start=1)
    ]
    if presentation:
        information += [("Layout snapshot", json.dumps(presentation, ensure_ascii=False, sort_keys=True))]
    for row_number, (label, value) in enumerate(information, start=1):
        _set_text(metadata.cell(row_number, 1), label)
        _set_text(metadata.cell(row_number, 2), value)
        metadata.cell(row_number, 2).alignment = Alignment(wrap_text=True, vertical="top")
    metadata.column_dimensions["A"].width = 24
    metadata.column_dimensions["B"].width = 105
    output = io.BytesIO()
    book.save(output)
    content = output.getvalue()
    book.close()
    if len(content) > MAX_BYTES:
        raise ValidationError("Berkas Excel melebihi 20 MiB. Persempit periode atau filter.")
    return content
