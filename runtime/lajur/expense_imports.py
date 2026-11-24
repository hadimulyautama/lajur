"""Lajur's explicit synthetic CSV for NEW expenses, never Kledo/history replay."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import approvals, configuration, expense_policy, expenses
from .db import audit, now, transaction, uid
from .security import require_role

FORMAT = "lajur-synthetic-expenses-v1"
MAX_BYTES = 1024 * 1024
HEADERS = (
    "format",
    "source_id",
    "line_source_id",
    "date",
    "contact_code",
    "description",
    "payment_mode",
    "bank_code",
    "due_date",
    "term_code",
    "payment_method_code",
    "tax_mode",
    "withholding_code",
    "reference",
    "message",
    "tag_codes",
    "custom_fields_json",
    "account_code",
    "line_description",
    "amount",
    "tax_code",
)
LINE_FIELDS = {"line_source_id", "account_code", "line_description", "amount", "tax_code"}


def _unique_metadata(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate custom field key")
        result[key] = value
    return result


def _identity(value: Any, label: str) -> str:
    result = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}", result):
        raise ac.ValidationError(label + " harus 1–100 karakter huruf/angka atau ._:/-.")
    return result


def parse(content: str) -> list[dict[str, Any]]:
    try:
        encoded = content.encode()
    except UnicodeError:
        raise ac.ValidationError("CSV harus UTF-8 valid.") from None
    if not content or "\x00" in content or len(encoded) > MAX_BYTES:
        raise ac.ValidationError("CSV sintetis wajib UTF-8, tanpa NUL, maksimal 1 MiB.")
    grouped: dict[str, dict[str, Any]] = {}
    line_ids: set[tuple[str, str]] = set()
    try:
        reader = csv.reader(io.StringIO(content, newline=""), strict=True)
        header = next(reader, [])
        if header:
            header[0] = header[0].removeprefix("\ufeff")
        if tuple(header) != HEADERS:
            raise ac.ValidationError("Header CSV harus persis template Lajur sintetis; bukan format Kledo.")
        count = 0
        for values in reader:
            if not values:
                continue
            count += 1
            if count > 500 or len(values) != len(HEADERS) or any(len(value) > 16000 for value in values):
                raise ac.ValidationError(
                    "CSV maksimal 500 baris; jumlah kolom/panjang field harus sesuai template."
                )
            row = dict(zip(HEADERS, (value.strip() for value in values), strict=True))
            if row["format"] != FORMAT:
                raise ac.ValidationError("Hanya format Lajur sintetis untuk transaksi baru yang diterima.")
            source = _identity(row["source_id"], "Source ID dokumen")
            line_id = _identity(row["line_source_id"], "Source ID baris")
            if (source, line_id) in line_ids:
                raise ac.ValidationError("Source ID baris ganda dalam satu dokumen.")
            line_ids.add((source, line_id))
            common = {key: value for key, value in row.items() if key not in LINE_FIELDS}
            if source not in grouped:
                grouped[source] = {"header": common, "lines": []}
            elif grouped[source]["header"] != common:
                raise ac.ValidationError("Header tidak konsisten pada Source ID " + source)
            grouped[source]["lines"].append({key: row[key] for key in LINE_FIELDS})
            if len(grouped) > 100 or len(grouped[source]["lines"]) > 50:
                raise ac.ValidationError("CSV maksimal 100 dokumen dan 50 baris tiap dokumen.")
    except (csv.Error, UnicodeError):
        raise ac.ValidationError("CSV tidak valid: periksa UTF-8, tanda kutip dan panjang field.") from None
    if not grouped:
        raise ac.ValidationError("CSV tidak berisi dokumen sintetis.")
    return list(grouped.values())


def stage(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "expense.import.stage", key, data):
            return result
        if data.get("synthetic_only") not in (True, "1", "true"):
            raise ac.ValidationError("Konfirmasikan file hanya data sintetis untuk transaksi baru.")
        namespace = _identity(data.get("source_namespace"), "Namespace sumber")
        content = str(data.get("content") or "")
        documents = parse(content)
        digest = hashlib.sha256(content.encode()).hexdigest()
        old = conn.execute(
            "SELECT id FROM expense_import_batches WHERE created_by=? AND source_namespace=? AND content_sha256=?",
            (actor["id"], namespace, digest),
        ).fetchone()
        identity = str(old[0]) if old else uid()
        if not old:
            conn.execute(
                "INSERT INTO expense_import_batches VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    identity,
                    namespace,
                    FORMAT,
                    digest,
                    content,
                    json.dumps(documents, sort_keys=True),
                    len(documents),
                    sum(len(doc["lines"]) for doc in documents),
                    actor["id"],
                    now(),
                ),
            )
            audit(
                conn,
                actor["id"],
                "expense.import.staged",
                "expense_import",
                identity,
                {
                    "source_namespace": namespace,
                    "documents": len(documents),
                    "sha256": digest,
                    "posting": False,
                },
            )
        ac.remember(conn, actor, "expense.import.stage", key, data, identity)
        return identity


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM expense_import_batches WHERE id=?", (identity,)).fetchone()
    if not row:
        raise ac.ValidationError("Batch impor tidak ditemukan pada perusahaan ini.")
    item = dict(row)
    if hashlib.sha256(item["raw_csv"].encode()).hexdigest() != item["content_sha256"] or parse(
        item["raw_csv"]
    ) != json.loads(item["documents_json"]):
        raise ac.ValidationError("Hash/isi staging tidak cocok.")
    item["documents"] = json.loads(item["documents_json"])
    done = conn.execute("SELECT * FROM expense_import_commits WHERE batch_id=?", (identity,)).fetchone()
    item["commit"] = dict(done) if done else None
    return item


def _master(conn: sqlite3.Connection, kind: str, code: str) -> str:
    if kind not in {"accounts", "contacts"}:
        raise ac.ValidationError("Jenis master impor tidak valid.")
    row = conn.execute("SELECT id FROM " + kind + " WHERE code=?", (code,)).fetchone()  # noqa: S608 — fixed table allowlist.
    if not row:
        raise ac.ValidationError("Kode " + kind + " tidak ditemukan: " + code)
    configuration.assert_master_active(conn, kind, row[0])
    return str(row[0])


def _record(conn: sqlite3.Connection, kind: str, code: str) -> str:
    if not code:
        return ""
    row = conn.execute(
        "SELECT id FROM configuration_records WHERE kind=? AND code=? AND active=1", (kind, code)
    ).fetchone()
    if not row:
        raise ac.ValidationError("Konfigurasi aktif tidak ditemukan: " + kind + "/" + code)
    return str(row[0])


def _payload(conn: sqlite3.Connection, group: dict[str, Any]) -> dict[str, Any]:
    header = group["header"]
    data = {
        key: header[key]
        for key in ["date", "description", "payment_mode", "due_date", "tax_mode", "reference", "message"]
    }
    data["contact_id"] = _master(conn, "contacts", header["contact_code"])
    term, method = header["term_code"], header["payment_method_code"]
    data["term_id"] = term if term in expense_policy.STANDARD_TERMS else _record(conn, "term", term)
    data["payment_method_id"] = (
        method if method in expense_policy.STANDARD_METHODS else _record(conn, "payment_method", method)
    )
    data["withholding_tax_id"] = _record(conn, "tax", header["withholding_code"])
    tags = [code.strip() for code in header["tag_codes"].split("|") if code.strip()]
    if len(tags) != len(set(tags)) or len(tags) > 50:
        raise ac.ValidationError("Tag impor maksimal 50 kode unik.")
    data["tag_ids"] = [_record(conn, "tag", code) for code in tags]
    try:
        custom = json.loads(header["custom_fields_json"] or "{}", object_pairs_hook=_unique_metadata)
        # Metadata is evidence too: reject non-finite numbers and escaped lone
        # surrogates before preview or posting can stringify a different value.
        json.dumps(custom, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError, UnicodeError):
        raise ac.ValidationError(
            "custom_fields_json harus JSON valid dengan key unik dan teks UTF-8."
        ) from None
    if not isinstance(custom, dict) or len(custom) > 50:
        raise ac.ValidationError("Custom field impor harus objek maksimal 50 field.")
    data["custom_fields"] = {_record(conn, "custom_field", code): value for code, value in custom.items()}
    if data["payment_mode"] == "direct":
        data["bank_account_id"] = _master(conn, "accounts", header["bank_code"])
    elif header["bank_code"]:
        raise ac.ValidationError("bank_code hanya diisi untuk biaya bayar langsung.")
    data["lines"] = [
        {
            "account_id": _master(conn, "accounts", line["account_code"]),
            "amount": line["amount"],
            "description": line["line_description"],
            "tax_id": _record(conn, "tax", line["tax_code"]),
        }
        for line in group["lines"]
    ]
    return data


def _row(
    conn: sqlite3.Connection, source: str, document: str, reused: bool, lines: int, persisted: bool
) -> dict[str, Any]:
    doc = conn.execute("SELECT * FROM documents WHERE id=?", (document,)).fetchone()
    profile = expenses.profile(conn, document)
    if not doc or not profile:
        raise ac.ValidationError("Relasi posting impor tidak lengkap.")
    return {
        "source_id": source,
        "document_id": document if persisted else None,
        "number": doc["number"],
        "date": doc["effective_date"],
        "due_date": doc["due_date"],
        "description": doc["description"],
        "status": doc["status"],
        "reused": reused,
        "net_minor": profile["net_minor"],
        "tax_minor": profile["tax_minor"],
        "withholding_minor": profile["withholding_minor"],
        "total_minor": profile["payable_minor"],
        "line_count": lines,
    }


def _apply(
    conn: sqlite3.Connection, actor: sqlite3.Row | None, item: dict[str, Any], allow_create: bool = True
) -> list[dict[str, Any]]:
    output = []
    namespace = item["source_namespace"]
    for group in item["documents"]:
        source, digest = group["header"]["source_id"], ac.canonical(group)
        old = conn.execute(
            "SELECT * FROM expense_import_sources WHERE source_namespace=? AND source_id=?",
            (namespace, source),
        ).fetchone()
        if old:
            if old["source_sha256"] != digest:
                raise ac.ValidationError("Source ID sudah diimpor dengan isi berbeda: " + source)
            document = str(old["document_id"])
            if old["batch_id"] == item["id"] and not item["commit"]:
                raise ac.ValidationError(
                    "Batch belum commit mempunyai sumber parsial; periksa integritas data."
                )
        else:
            if not allow_create:
                raise ac.ValidationError("Relasi sumber batch terposting tidak lengkap.")
            if actor is None:
                raise ac.ValidationError("Pemohon wajib tersedia untuk posting impor.")
            payload = _payload(conn, group)
            derived_key = ac.canonical(
                {"operation": "expense.import.row", "namespace": namespace, "source_id": source}
            )
            document = ac.create_expense(conn, actor, payload, derived_key)
            conn.execute(
                "INSERT INTO expense_import_sources VALUES(?,?,?,?,?)",
                (namespace, source, digest, document, item["id"]),
            )
            stored = conn.execute(
                "SELECT id FROM expense_profile_lines WHERE document_id=? ORDER BY sequence", (document,)
            ).fetchall()
            for raw, posted in zip(group["lines"], stored, strict=True):
                conn.execute(
                    "INSERT INTO expense_import_line_sources VALUES(?,?,?,?,?)",
                    (namespace, source, raw["line_source_id"], document, posted[0]),
                )
        output.append(
            _row(
                conn,
                source,
                document,
                bool(old and old["batch_id"] != item["id"]),
                len(group["lines"]),
                bool(old),
            )
        )
    return output


def results(conn: sqlite3.Connection, identity: str) -> list[dict[str, Any]]:
    item = get(conn, identity)
    if not item["commit"]:
        return []
    return _apply(conn, None, item, allow_create=False)


def state_hash(conn: sqlite3.Connection, item: dict[str, Any]) -> str:
    return ac.canonical(
        {
            "batch_id": item["id"],
            "content_sha256": item["content_sha256"],
            "dependency": approvals.dependencies(conn),
        }
    )


def preview(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> dict[str, Any]:
    require_role(actor)
    with transaction(conn):
        item = get(conn, identity)
        if item["commit"]:
            return {
                "batch": item,
                "rows": results(conn, identity),
                "state_hash": item["commit"]["expected_state_hash"],
                "committed": True,
            }
        rows: list[dict[str, Any]] = []
        token = state_hash(conn, item)

        def run() -> str:
            rows.extend(_apply(conn, actor, item))
            return identity

        approvals._probe(
            conn, {"transport": "web", "path": "/expense-imports/" + identity + "/commit", "fields": {}}, run
        )
        assert token == state_hash(conn, item), "Preview changed persistent state"
        return {"batch": item, "rows": rows, "state_hash": token, "committed": False}


def commit(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "expense.import.commit", key, data):
            return result
        item = get(conn, str(data.get("batch_id") or ""))
        expected = str(data.get("expected_state_hash") or "")
        if item["commit"]:
            if expected != item["commit"]["expected_state_hash"]:
                raise ac.ValidationError("Batch sudah diposting dengan preview lain.")
        else:
            if not re.fullmatch(r"[a-f0-9]{64}", expected) or expected != state_hash(conn, item):
                raise ac.ValidationError("Keadaan perusahaan berubah; muat ulang preview sebelum impor.")
            rows = _apply(conn, actor, item)
            conn.execute(
                "INSERT INTO expense_import_commits VALUES(?,?,?,?)",
                (item["id"], expected, actor["id"], now()),
            )
            audit(
                conn,
                actor["id"],
                "expense.import.committed",
                "expense_import",
                item["id"],
                {
                    "new_documents": sum(not row["reused"] for row in rows),
                    "reused_documents": sum(row["reused"] for row in rows),
                    "source_namespace": item["source_namespace"],
                },
            )
        ac.remember(conn, actor, "expense.import.commit", key, data, item["id"])
        return str(item["id"])


def template(conn: sqlite3.Connection) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=HEADERS, lineterminator="\n")
    writer.writeheader()
    contact = conn.execute("SELECT code FROM contacts WHERE kind='vendor' ORDER BY code LIMIT 1").fetchone()
    expense = conn.execute("SELECT code FROM accounts WHERE system_role='expense'").fetchone()
    bank = conn.execute("SELECT code FROM accounts WHERE system_role='bank'").fetchone()
    row = dict.fromkeys(HEADERS, "")
    row.update(
        format=FORMAT,
        source_id="demo-expense-001",
        line_source_id="line-001",
        date=date.today().isoformat(),
        contact_code=contact[0] if contact else "KODE-KONTAK",
        description="Biaya sintetis contoh",
        payment_mode="direct",
        bank_code=bank[0] if bank else "KODE-BANK",
        payment_method_code="standard-transfer",
        tax_mode="exclusive",
        account_code=expense[0] if expense else "KODE-BEBAN",
        line_description="Data uji lokal",
        amount="100.00",
        custom_fields_json="{}",
    )
    writer.writerow(row)
    return output.getvalue()
