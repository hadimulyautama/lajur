"""Read a deliberately narrow synthetic workbook into nonposting controls.

This is not a Kledo decoder, a database adapter, or an importer.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any
from xml.etree import ElementTree

from openpyxl import load_workbook

from .synthetic_history_reconcile import FORMAT, reconcile

MANIFEST_FORMAT = "lajur-synthetic-xlsx-manifest-v1"
SHEETS = (
    "metadata",
    "periods",
    "opening",
    "journals",
    "comparisons",
    "assets",
    "events",
    "asset_comparisons",
)
MAX_BYTES = 8 * 1024 * 1024
MAX_EXPANDED = 16 * 1024 * 1024


class BridgeError(ValueError):
    def __init__(self, code: str, message: str, sheet: str | None = None, row: int | None = None):
        super().__init__(message)
        self.code, self.sheet, self.row = code, sheet, row


def _reject_float(value: str) -> None:
    raise ValueError(f"Angka noninteger tidak diterima: {value}")


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"Kunci JSON berulang: {key}")
        out[key] = value
    return out


def _check_zip(raw: bytes) -> None:
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise BridgeError("archive_size", "Workbook wajib bytes dan maksimal 8 MiB.")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if (
                len(infos) > 100
                or len(set(names)) != len(names)
                or sum(i.file_size for i in infos) > MAX_EXPANDED
            ):
                raise BridgeError("archive_limits", "Isi workbook duplikat atau melampaui batas.")
            for info in infos:
                name = info.filename
                lower = name.lower()
                if name.startswith("/") or ".." in name.split("/") or "\\" in name or info.flag_bits & 1:
                    raise BridgeError("unsafe_archive", "Nama atau enkripsi workbook tidak didukung.")
                if any(
                    x in lower
                    for x in ("vbaproject", "externallinks/", "connections.xml", "embeddings/", "macrosheet")
                ):
                    raise BridgeError("active_content", f"Komponen aktif tidak didukung: {name}")
                if lower.endswith((".xml", ".rels")):
                    content = archive.read(info)
                    if (
                        b"\x00" in content
                        or b"<!DOCTYPE" in content.upper()
                        or b"<!ENTITY" in content.upper()
                    ):
                        raise BridgeError("unsafe_xml", f"DTD/entity tidak didukung: {name}")
                    if lower.endswith(".rels"):
                        root = ElementTree.fromstring(content)  # noqa: S314 -- DTD/entities rejected and XML size bounded above.
                        if any(el.attrib.get("TargetMode", "").lower() == "external" for el in root):
                            raise BridgeError("external_link", f"Relasi eksternal tidak didukung: {name}")
                    if name == "[Content_Types].xml" and b"macroenabled" in content.lower():
                        raise BridgeError("active_content", "Workbook macro-enabled tidak didukung.")
    except (zipfile.BadZipFile, ElementTree.ParseError, OSError) as exc:
        raise BridgeError("invalid_archive", f"Workbook tidak valid: {exc}") from exc


def inspect_workbook(raw: bytes, manifest: dict[str, Any]) -> dict[str, Any]:
    """Return private report; no filesystem, database, network, or posting access.

    Manifest is independently supplied: exact SHA-256 and expected data-row count
    for every sheet. Both source labels and manifest are claims, not proof of origin.
    """
    try:
        return _inspect(raw, manifest)
    except BridgeError as exc:
        issue: dict[str, Any] = {"code": exc.code, "message": str(exc)}
        if exc.sheet is not None:
            issue["sheet"] = exc.sheet
        if exc.row is not None:
            issue["row"] = exc.row
        return {
            "status": "rejected",
            "issues": [issue],
            "posting_performed": False,
            "history_completeness": "unknown",
            "source_binding_verified": False,
        }


def _inspect(raw: bytes, manifest: dict[str, Any], *, include_fixture: bool = False) -> dict[str, Any]:
    _check_zip(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"format", "sha256", "sheet_row_counts"}
        or manifest["format"] != MANIFEST_FORMAT
    ):
        raise BridgeError("manifest_format", "Manifest sintetis tidak sesuai kontrak.")
    counts = manifest["sheet_row_counts"]
    if manifest["sha256"] != digest:
        raise BridgeError("manifest_hash", "Hash workbook tidak cocok dengan manifest.")
    if (
        not isinstance(counts, dict)
        or set(counts) != set(SHEETS)
        or any(type(v) is not int or not 0 <= v <= 2000 for v in counts.values())
    ):
        raise BridgeError("manifest_counts", "Manifest wajib memuat hitungan setiap sheet.")
    try:
        book = load_workbook(io.BytesIO(raw), read_only=False, data_only=False, keep_links=False)
    except Exception as exc:
        raise BridgeError("workbook_decode", f"Workbook tidak dapat dibaca: {type(exc).__name__}") from exc
    try:
        if tuple(book.sheetnames) != SHEETS or book.defined_names:
            raise BridgeError(
                "sheet_contract", "Urutan/nama sheet harus persis; defined names tidak didukung."
            )
        rows: dict[str, list[dict[str, Any]]] = {}
        coordinates: dict[tuple[str, str], int] = {}
        for name in SHEETS:
            sheet = book[name]
            if sheet.sheet_state != "visible" or sheet.max_column != 1 or sheet.max_row > 2001:
                raise BridgeError(
                    "sheet_shape", "Sheet harus tampak, satu kolom dan maksimal 2000 baris data.", name
                )
            if sheet.cell(1, 1).value != "record_json":
                raise BridgeError("header", "Header harus record_json tepat pada A1.", name, 1)
            records: list[dict[str, Any]] = []
            for line in range(2, sheet.max_row + 1):
                cell = sheet.cell(line, 1)
                if cell.data_type == "f":
                    raise BridgeError("formula", "Formula tidak diizinkan.", name, line)
                if not isinstance(cell.value, str):
                    raise BridgeError("row_type", "Setiap baris wajib teks JSON objek.", name, line)
                try:
                    item = json.loads(
                        cell.value,
                        object_pairs_hook=_object_pairs,
                        parse_float=_reject_float,
                        parse_constant=_reject_float,
                    )
                except (ValueError, RecursionError) as exc:
                    raise BridgeError("row_json", f"JSON tidak valid: {exc}", name, line) from exc
                if not isinstance(item, dict):
                    raise BridgeError("row_json", "Baris wajib objek JSON.", name, line)
                identity = item.get("account") if name == "opening" else item.get("source_id")
                if name == "asset_comparisons":
                    identity = f"{item.get('asset_id')}|{item.get('date')}"
                if name != "metadata":
                    if not isinstance(identity, str) or not identity.strip():
                        raise BridgeError("missing_identity", "Identitas baris wajib ada.", name, line)
                    key = (name, identity)
                    if key in coordinates:
                        raise BridgeError(
                            "duplicate_identity",
                            f"Identitas {identity} berulang; pertama baris {coordinates[key]}.",
                            name,
                            line,
                        )
                    coordinates[key] = line
                records.append(item)
            if len(records) != counts[name]:
                raise BridgeError(
                    "row_count", f"Jumlah {len(records)} berbeda dari manifest {counts[name]}.", name
                )
            rows[name] = records
        if (
            len(rows["metadata"]) != 1
            or set(rows["metadata"][0]) != {"source_system", "source_company", "opening_date"}
            or rows["metadata"][0]["source_system"] != "synthetic"
        ):
            raise BridgeError("metadata", "Metadata sintetis tidak sesuai kontrak.", "metadata", 2)
        fixture = {
            "format": FORMAT,
            **rows["metadata"][0],
            "periods": rows["periods"],
            "opening": rows["opening"],
            "journals": rows["journals"],
            "comparisons": rows["comparisons"],
            "asset_evidence": {
                "assets": rows["assets"],
                "events": rows["events"],
                "comparisons": rows["asset_comparisons"],
            },
        }
        result = reconcile(fixture)
        for issue in result["issues"]:
            matches = []
            for field, sheet_name in (
                ("period_id", "periods"),
                ("journal_id", "journals"),
                ("comparison_id", "comparisons"),
                ("asset_id", "assets"),
                ("event_id", "events"),
            ):
                if (sheet_name, issue.get(field)) in coordinates:
                    matches.append({"sheet": sheet_name, "row": coordinates[(sheet_name, issue[field])]})
            if matches:
                issue["workbook_rows"] = matches
        result["workbook_sha256"] = digest
        result["sheet_row_counts"] = {name: len(rows[name]) for name in SHEETS}
        # Byte binding is checked, but external source authority/completeness is not.
        result["workbook_manifest_hash_matched"] = True
        result["source_binding_verified"] = False
        if include_fixture:
            result["_fixture"] = fixture
        return result
    finally:
        book.close()
