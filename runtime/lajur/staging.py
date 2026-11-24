"""Offline importer for Lajur's own synthetic fixture format, never for Kledo payloads."""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import sqlite3
from collections import defaultdict
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import require_role

FORMAT = "lajur-synthetic-v1"
MAX_BYTES = 1024 * 1024


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _signed_money(value: Any) -> int:
    raw = str(value)
    return -ac.money(raw[1:], positive=False) if raw.startswith("-") else ac.money(raw, positive=False)


def _control(
    conn: sqlite3.Connection,
    batch_id: str,
    effective_date: str,
    kind: str,
    expected: dict[str, Any],
    actual: dict[str, Any],
) -> None:
    expected_json, actual_json = _json(expected), _json(actual)
    if expected_json != actual_json:
        raise ac.ValidationError("Rekonsiliasi arsip/pembanding tidak cocok; import dirollback.")
    previous = conn.execute(
        "SELECT expected_json,actual_json FROM period_reconciliations WHERE batch_id=? AND period_start=? AND control_type=?",
        (batch_id, effective_date, kind),
    ).fetchone()
    if previous:
        if (previous["expected_json"], previous["actual_json"]) != (expected_json, actual_json):
            raise ac.ValidationError("Kontrol historis yang sudah cocok tidak boleh ditimpa.")
        return
    conn.execute(
        "INSERT INTO period_reconciliations VALUES(?,?,?,?,?,?,?,?)",
        (uid(), batch_id, effective_date, effective_date, kind, expected_json, actual_json, "matched"),
    )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ValueError("Non-finite JSON number")


def _parse(data: dict[str, Any]) -> dict[str, Any]:
    content = str(data.get("content", ""))
    try:
        size = len(content.encode("utf-8"))
    except UnicodeError:
        raise ac.ValidationError("Fixture harus teks UTF-8 valid.") from None
    if not content or size > MAX_BYTES:
        raise ac.ValidationError("Fixture wajib diisi, maksimal 1 MiB.")
    format_ = data.get("format", "json")
    if format_ == "json":
        try:
            fixture = json.loads(content, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
            # Reject escaped lone surrogates and numeric overflow too, including
            # optional metadata, before canonical hashing or any staging writes.
            json.dumps(fixture, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, TypeError, RecursionError, UnicodeError):
            raise ac.ValidationError("JSON fixture tidak valid.") from None
        if not isinstance(fixture, dict):
            raise ac.ValidationError("Root fixture harus object JSON.")
    elif format_ == "csv":
        reader = csv.DictReader(io.StringIO(content, newline=""), strict=True)
        fields = ["source_id", "date", "description", "account_code", "debit", "credit"]
        try:
            fieldnames = reader.fieldnames
        except csv.Error:
            raise ac.ValidationError("Header CSV journal tidak valid.") from None
        if fieldnames != fields:
            raise ac.ValidationError(
                "Header CSV journal: source_id,date,description,account_code,debit,credit."
            )
        groups: dict[str, dict[str, Any]] = {}
        try:
            for index, row in enumerate(reader):
                if index >= 5000 or None in row or any(row.get(key) is None for key in fields):
                    raise ac.ValidationError("CSV tidak lengkap atau melebihi 5000 baris.")
                source_id = ac.text(row["source_id"], "ID sumber", 100)
                record = groups.setdefault(
                    source_id,
                    {
                        "entity_type": "journal",
                        "source_id": source_id,
                        "date": row["date"],
                        "description": row["description"],
                        "lines": [],
                    },
                )
                if (record["date"], record["description"]) != (row["date"], row["description"]):
                    raise ac.ValidationError("Header journal dengan ID sumber sama harus identik.")
                record["lines"].append({field: row[field] for field in ["account_code", "debit", "credit"]})
        except csv.Error:
            raise ac.ValidationError("CSV journal tidak valid.") from None
        fixture = {
            "format": FORMAT,
            "source_system": data.get("source_system", "synthetic"),
            "source_company": data.get("source_company", "synthetic-local"),
            "authority": "historical_ledger",
            "records": list(groups.values()),
        }
    else:
        raise ac.ValidationError("Format harus json atau csv.")
    if fixture.get("format") != FORMAT or fixture.get("source_system") != "synthetic":
        raise ac.ValidationError(
            "Hanya fixture lajur-synthetic-v1 dengan source_system=synthetic. Data Kledo/nyata tidak diterima."
        )
    if data.get("source_system", "synthetic") != "synthetic":
        raise ac.ValidationError("Sumber selain synthetic ditolak.")
    if fixture.get("authority") != "historical_ledger":
        raise ac.ValidationError(
            "Fixture ini hanya mendukung otoritas historical_ledger; dokumen arsip tidak memposting ulang."
        )
    if not isinstance(fixture.get("source_company"), str):
        raise ac.ValidationError("Perusahaan sintetis harus teks.")
    fixture["source_company"] = ac.text(fixture.get("source_company", ""), "Perusahaan sintetis", 100)
    records = fixture.get("records")
    if not isinstance(records, list) or not 1 <= len(records) <= 1000:
        raise ac.ValidationError("Fixture memerlukan 1–1000 record.")
    identities = set()
    for record in records:
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("entity_type"), str)
            or record.get("entity_type")
            not in {
                "journal",
                "document",
                "comparative",
            }
        ):
            raise ac.ValidationError("entity_type harus journal, document, atau comparative.")
        if not isinstance(record.get("source_id"), str):
            raise ac.ValidationError("ID sumber harus teks.")
        for timestamp in ["source_created_at", "source_updated_at"]:
            if record.get(timestamp) is not None and not isinstance(record[timestamp], str):
                raise ac.ValidationError("Timestamp sumber harus teks atau null.")
        record["source_id"] = ac.text(record.get("source_id", ""), "ID sumber", 100)
        identity = (record["entity_type"], record["source_id"])
        if identity in identities:
            raise ac.ValidationError("Tuple jenis/ID sumber berulang pada fixture.")
        identities.add(identity)
    return fixture


def stage_batch(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    fixture = _parse(data)
    canonical = _json(fixture)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    with transaction(conn):
        if result := ac.replay(conn, actor, "staging.stage", key, data):
            return result
        existing = conn.execute(
            "SELECT batch_id FROM synthetic_stage_batches WHERE content_sha256=?", (digest,)
        ).fetchone()
        if existing:
            ac.remember(conn, actor, "staging.stage", key, data, existing["batch_id"])
            return str(existing["batch_id"])
        batch_id = uid()
        manifest = {
            "format": FORMAT,
            "synthetic_only": True,
            "sha256": digest,
            "record_count": len(fixture["records"]),
            "counts": {
                kind: sum(x["entity_type"] == kind for x in fixture["records"])
                for kind in ["journal", "document", "comparative"]
            },
            "raw_fixture": fixture,
        }
        conn.execute(
            "INSERT INTO import_batches VALUES(?,?,?,'historical_ledger','staged',?,?)",
            (batch_id, "synthetic", fixture["source_company"], _json(manifest), now()),
        )
        conn.execute(
            "INSERT INTO synthetic_stage_batches(batch_id,content_sha256,format) VALUES(?,?,?)",
            (batch_id, digest, str(data.get("format", "json"))),
        )
        for record in fixture["records"]:
            payload = _json(record)
            sha = hashlib.sha256(payload.encode()).hexdigest()
            existing_record = conn.execute(
                "SELECT * FROM source_records WHERE source_system=? AND source_company=? AND entity_type=? AND source_id=?",
                ("synthetic", fixture["source_company"], record["entity_type"], record["source_id"]),
            ).fetchone()
            if existing_record and existing_record["payload_sha256"] != sha:
                raise ac.ValidationError(
                    "ID sumber sudah diarsipkan dengan payload berbeda; perubahan historis tidak ditimpa."
                )
            if existing_record:
                source_record_id = existing_record["id"]
            else:
                source_record_id = uid()
                conn.execute(
                    "INSERT INTO source_records VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        source_record_id,
                        batch_id,
                        "synthetic",
                        fixture["source_company"],
                        record["entity_type"],
                        record["source_id"],
                        payload,
                        sha,
                        record.get("source_created_at"),
                        record.get("source_updated_at"),
                    ),
                )
                conn.execute(
                    "INSERT INTO source_record_versions VALUES(?,?,?,?,?,?)",
                    (uid(), source_record_id, payload, sha, record.get("source_updated_at"), now()),
                )
            conn.execute("INSERT INTO synthetic_stage_records VALUES(?,?)", (batch_id, source_record_id))
        audit(
            conn,
            actor["id"],
            "synthetic.batch.staged",
            "import_batch",
            batch_id,
            {"sha256": digest, "records": len(fixture["records"]), "no_real_data": True},
        )
        ac.remember(conn, actor, "staging.stage", key, data, batch_id)
        return batch_id


def _records(conn: sqlite3.Connection, batch_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT s.* FROM synthetic_stage_records b JOIN source_records s ON s.id=b.source_record_id WHERE b.batch_id=? ORDER BY s.entity_type,s.source_id",
        (batch_id,),
    ).fetchall()


def _validate_record(conn: sqlite3.Connection, record: dict[str, Any]) -> None:
    if record["entity_type"] == "journal":
        ac.iso_date(record.get("date"))
        ac.text(record.get("description", ""), "Keterangan journal", 500)
        lines = record.get("lines")
        if not isinstance(lines, list) or not 2 <= len(lines) <= 50:
            raise ac.ValidationError("Journal memerlukan 2–50 baris.")
        debit = credit = 0
        for line in lines:
            if not isinstance(line, dict):
                raise ac.ValidationError("Baris journal harus object.")
            if not isinstance(line.get("account_code"), str):
                raise ac.ValidationError("Kode akun harus teks.")
            if any(not isinstance(line.get(side, "0"), str) for side in ["debit", "credit"]):
                raise ac.ValidationError("Nominal JSON wajib string desimal, bukan float/angka JSON.")
            account = conn.execute(
                "SELECT id FROM accounts WHERE code=? AND active=1", (line.get("account_code"),)
            ).fetchone()
            if not account:
                raise ac.ValidationError("Kode akun journal tidak tersedia.")
            d, c = (
                ac.money(line.get("debit", "0"), positive=False),
                ac.money(line.get("credit", "0"), positive=False),
            )
            if bool(d) == bool(c):
                raise ac.ValidationError("Baris journal hanya boleh satu sisi positif.")
            debit += d
            credit += c
        if debit != credit or not 0 < debit <= ac.MAX_MINOR:
            raise ac.ValidationError("Journal tidak seimbang atau total di luar batas.")
    elif record["entity_type"] == "comparative":
        ac.iso_date(record.get("period_end"))
        if not isinstance(record.get("balance"), str):
            raise ac.ValidationError("Saldo pembanding JSON wajib string desimal.")
        _signed_money(record.get("balance"))
        if not isinstance(record.get("account_code"), str):
            raise ac.ValidationError("Kode akun pembanding harus teks.")
        if not conn.execute("SELECT id FROM accounts WHERE code=?", (record.get("account_code"),)).fetchone():
            raise ac.ValidationError("Kode akun pembanding tidak tersedia.")
    else:
        ac.iso_date(record.get("date"))
        ac.text(record.get("description", ""), "Keterangan dokumen", 500)
        if not isinstance(record.get("payload", {}), dict):
            raise ac.ValidationError("Payload arsip dokumen harus object.")


def validate_batch(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "staging.validate", key, data):
            return result
        batch_id = str(data.get("batch_id", ""))
        batch = conn.execute(
            "SELECT * FROM import_batches WHERE id=? AND source_system='synthetic'", (batch_id,)
        ).fetchone()
        if not batch:
            raise ac.ValidationError("Batch sintetis tidak ditemukan.")
        errors = []
        for row in _records(conn, batch_id):
            try:
                if hashlib.sha256(row["payload_json"].encode()).hexdigest() != row["payload_sha256"]:
                    raise ac.ValidationError("Hash payload arsip tidak cocok.")
                _validate_record(conn, json.loads(row["payload_json"]))
            except (ac.ValidationError, ValueError, TypeError) as error:
                errors.append({"source_id": row["source_id"], "error": str(error)})
        if batch["status"] != "reconciled":
            conn.execute(
                "UPDATE import_batches SET status=? WHERE id=?",
                ("rejected" if errors else "validated", batch_id),
            )
            conn.execute(
                "UPDATE synthetic_stage_batches SET errors_json=? WHERE batch_id=?", (_json(errors), batch_id)
            )
        audit(conn, actor["id"], "synthetic.batch.validated", "import_batch", batch_id, {"errors": errors})
        ac.remember(conn, actor, "staging.validate", key, data, batch_id)
        return batch_id


def import_batch(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "staging.import", key, data):
            return result
        batch_id = str(data.get("batch_id", ""))
        batch = conn.execute(
            "SELECT * FROM import_batches WHERE id=? AND source_system='synthetic' AND authority='historical_ledger'",
            (batch_id,),
        ).fetchone()
        if not batch or batch["status"] not in {"validated", "reconciled"}:
            raise ac.ValidationError("Batch harus lolos validasi sebelum import sintetis.")
        expected: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"debit_minor": 0, "credit_minor": 0, "lines": 0, "accounts": {}}
        )
        actual: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"debit_minor": 0, "credit_minor": 0, "lines": 0, "accounts": {}}
        )
        for row in _records(conn, batch_id):
            if (
                row["source_system"] != "synthetic"
                or hashlib.sha256(row["payload_json"].encode()).hexdigest() != row["payload_sha256"]
            ):
                raise ac.ValidationError("Sumber atau hash arsip tidak valid.")
            record = json.loads(row["payload_json"])
            _validate_record(conn, record)
            mapping = conn.execute(
                "SELECT * FROM source_mappings WHERE source_record_id=?", (row["id"],)
            ).fetchone()
            if record["entity_type"] == "journal":
                lines = []
                period = record["date"][:7]
                for line in record["lines"]:
                    account = conn.execute(
                        "SELECT id FROM accounts WHERE code=? AND active=1", (line["account_code"],)
                    ).fetchone()
                    debit, credit = (
                        ac.money(line.get("debit", "0"), positive=False),
                        ac.money(line.get("credit", "0"), positive=False),
                    )
                    lines.append((account["id"], debit, credit, record["description"]))
                    expected[period]["debit_minor"] += debit
                    expected[period]["credit_minor"] += credit
                    expected[period]["lines"] += 1
                    account_control = expected[period]["accounts"].setdefault(
                        line["account_code"], {"debit_minor": 0, "credit_minor": 0, "lines": 0}
                    )
                    account_control["debit_minor"] += debit
                    account_control["credit_minor"] += credit
                    account_control["lines"] += 1
                if mapping:
                    if (
                        mapping["posting_authority"] != "historical_ledger"
                        or mapping["target_type"] != "document"
                    ):
                        raise ac.ValidationError("Otoritas posting sumber tidak konsisten.")
                    document_id = mapping["target_id"]
                    if not conn.execute(
                        "SELECT 1 FROM documents WHERE id=? AND status='posted'", (document_id,)
                    ).fetchone():
                        raise ac.ValidationError(
                            "Target journal arsip telah dibatalkan atau hilang; tidak diposting ulang."
                        )
                else:
                    total = sum(x[1] for x in lines)
                    document_id = ac.create_document(
                        conn,
                        actor,
                        "manual",
                        record["date"],
                        record["description"],
                        total,
                        identity_policy="legacy_unknown",
                    )
                    ac.post(conn, document_id, lines)
                    conn.execute(
                        "INSERT INTO source_mappings VALUES(?,'document',?,'historical_ledger')",
                        (row["id"], document_id),
                    )
                    audit(
                        conn,
                        actor["id"],
                        "synthetic.journal.imported",
                        "document",
                        document_id,
                        {"batch_id": batch_id, "source_record_id": row["id"], "source_id": row["source_id"]},
                    )
                posted = conn.execute(
                    "SELECT a.code,l.account_id,l.debit_minor,l.credit_minor,l.description,e.description AS entry_description,e.effective_date FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN accounts a ON a.id=l.account_id WHERE e.document_id=? AND e.state='posted'",
                    (document_id,),
                ).fetchall()
                document = conn.execute(
                    "SELECT effective_date,description,total_minor FROM documents WHERE id=?",
                    (document_id,),
                ).fetchone()
                _control(
                    conn,
                    batch_id,
                    record["date"],
                    "journal:" + record["source_id"],
                    {
                        "effective_date": record["date"],
                        "description": record["description"],
                        "total_minor": sum(line[1] for line in lines),
                        "lines": sorted(
                            [
                                [
                                    account_id,
                                    debit,
                                    credit,
                                    description,
                                    record["date"],
                                    record["description"],
                                ]
                                for account_id, debit, credit, description in lines
                            ]
                        ),
                    },
                    {
                        **dict(document),
                        "lines": sorted(
                            [
                                [
                                    line["account_id"],
                                    line["debit_minor"],
                                    line["credit_minor"],
                                    line["description"],
                                    line["effective_date"],
                                    line["entry_description"],
                                ]
                                for line in posted
                            ]
                        ),
                    },
                )
                for line in posted:
                    actual_period = line["effective_date"][:7]
                    actual[actual_period]["debit_minor"] += line["debit_minor"]
                    actual[actual_period]["credit_minor"] += line["credit_minor"]
                    actual[actual_period]["lines"] += 1
                    account_control = actual[actual_period]["accounts"].setdefault(
                        line["code"], {"debit_minor": 0, "credit_minor": 0, "lines": 0}
                    )
                    account_control["debit_minor"] += line["debit_minor"]
                    account_control["credit_minor"] += line["credit_minor"]
                    account_control["lines"] += 1
            elif record["entity_type"] == "document":
                if mapping:
                    if (
                        mapping["target_type"] != "archived_document"
                        or mapping["posting_authority"] != "non_posting_document"
                    ):
                        raise ac.ValidationError("Otoritas dokumen arsip tidak konsisten.")
                    archived_id = mapping["target_id"]
                else:
                    archived_id = uid()
                    conn.execute(
                        "INSERT INTO archived_source_documents VALUES(?,?,?,?)",
                        (archived_id, row["id"], row["payload_json"], now()),
                    )
                    conn.execute(
                        "INSERT INTO source_mappings VALUES(?,'archived_document',?,'non_posting_document')",
                        (row["id"], archived_id),
                    )
                archived = conn.execute(
                    "SELECT payload_json,source_record_id FROM archived_source_documents WHERE id=?",
                    (archived_id,),
                ).fetchone()
                if not archived:
                    raise ac.ValidationError("Target arsip dokumen tidak ditemukan.")
                _control(
                    conn,
                    batch_id,
                    record["date"],
                    "archive:" + record["source_id"],
                    {"sha256": row["payload_sha256"], "source_record_id": row["id"]},
                    {
                        "sha256": hashlib.sha256(archived["payload_json"].encode()).hexdigest(),
                        "source_record_id": archived["source_record_id"],
                    },
                )
            else:
                account_id = conn.execute(
                    "SELECT id FROM accounts WHERE code=?", (record["account_code"],)
                ).fetchone()[0]
                if mapping:
                    if (
                        mapping["target_type"] != "comparative"
                        or mapping["posting_authority"] != "non_posting_document"
                    ):
                        raise ac.ValidationError("Otoritas saldo pembanding tidak konsisten.")
                    comparative_id = mapping["target_id"]
                else:
                    comparative_id = uid()
                    conn.execute(
                        "INSERT INTO historical_comparatives VALUES(?,?,?,?,?)",
                        (
                            comparative_id,
                            account_id,
                            record["period_end"],
                            _signed_money(record["balance"]),
                            row["id"],
                        ),
                    )
                    conn.execute(
                        "INSERT INTO source_mappings VALUES(?,'comparative',?,'non_posting_document')",
                        (row["id"], comparative_id),
                    )
                comparative = conn.execute(
                    "SELECT account_id,period_end,balance_minor,source_record_id FROM historical_comparatives WHERE id=?",
                    (comparative_id,),
                ).fetchone()
                if not comparative:
                    raise ac.ValidationError("Target saldo pembanding tidak ditemukan.")
                _control(
                    conn,
                    batch_id,
                    record["period_end"],
                    "comparative:" + record["source_id"],
                    {
                        "account_id": account_id,
                        "period_end": record["period_end"],
                        "balance_minor": _signed_money(record["balance"]),
                        "source_record_id": row["id"],
                    },
                    dict(comparative),
                )
        for period in sorted(set(expected) | set(actual)):
            expected_json, actual_json = _json(expected[period]), _json(actual[period])
            if expected_json != actual_json:
                raise ac.ValidationError(
                    "Rekonsiliasi journal sintetis tidak cocok; seluruh import dirollback."
                )
            existing = conn.execute(
                "SELECT id FROM period_reconciliations WHERE batch_id=? AND period_start=? AND control_type='ledger_totals'",
                (batch_id, period + "-01"),
            ).fetchone()
            if not existing:
                year, month = (int(x) for x in period.split("-"))
                period_end = f"{period}-{calendar.monthrange(year, month)[1]:02}"
                conn.execute(
                    "INSERT INTO period_reconciliations VALUES(?,?,?,?,?,?,?,?)",
                    (
                        uid(),
                        batch_id,
                        period + "-01",
                        period_end,
                        "ledger_totals",
                        expected_json,
                        actual_json,
                        "matched",
                    ),
                )
        conn.execute("UPDATE import_batches SET status='reconciled' WHERE id=?", (batch_id,))
        conn.execute(
            "UPDATE synthetic_stage_batches SET imported_at=COALESCE(imported_at,?) WHERE batch_id=?",
            (now(), batch_id),
        )
        audit(
            conn,
            actor["id"],
            "synthetic.batch.imported",
            "import_batch",
            batch_id,
            {"periods": sorted(expected), "authority": "historical_ledger", "real_migration": False},
        )
        ac.remember(conn, actor, "staging.import", key, data, batch_id)
        return batch_id


def list_batches(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT b.*,s.content_sha256,s.format,s.errors_json,s.imported_at FROM import_batches b JOIN synthetic_stage_batches s ON s.batch_id=b.id ORDER BY b.created_at DESC,b.id"
        )
    ]


def get_batch(conn: sqlite3.Connection, batch_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT b.*,s.content_sha256,s.format,s.errors_json,s.imported_at FROM import_batches b JOIN synthetic_stage_batches s ON s.batch_id=b.id WHERE b.id=?",
        (batch_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Batch tidak ditemukan.")
    result = dict(row)
    result["manifest"] = json.loads(result["manifest_json"])
    result["errors"] = json.loads(result["errors_json"])
    result["records"] = [dict(x) for x in _records(conn, batch_id)]
    result["controls"] = [
        dict(x)
        for x in conn.execute(
            "SELECT * FROM period_reconciliations WHERE batch_id=? ORDER BY period_start,control_type",
            (batch_id,),
        )
    ]
    return result
