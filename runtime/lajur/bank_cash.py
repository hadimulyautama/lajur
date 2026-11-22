"""Multiline company-local cash documents; no bank instructions or history replay.

Legacy bank_operations remain untouched. This document has its own number and
normalised lines; its related financial document has the usual journal number.
Tax input is explicit exclusive/inclusive with one residual per line. These are
local policies, not a claim about Kledo's tax/rounding implementation.
"""

# ruff: noqa: S608 — query fragments are fixed allowlists; values stay bound.

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterator
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from . import accounting as ac
from . import banking, commerce_policy, configuration, history
from .db import audit, now, transaction, uid
from .security import require_role


def _optional(value: Any, label: str, maximum: int) -> str:
    if value is None or value == "":
        return ""
    return _text(value, label, maximum, False)


def _text(value: Any, label: str, maximum: int, required: bool = True) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise ac.ValidationError(label + " harus teks tanpa NUL.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ac.ValidationError(label + " harus UTF-8 valid.") from None
    return ac.text(value, label, maximum, required)


def _source(value: Any, label: str) -> str:
    if value is None or value == "":
        return ""
    if not isinstance(value, str) or value != value.strip() or "\x00" in value:
        raise ac.ValidationError(label + " harus teks tanpa spasi tepi atau NUL.")
    return _text(value, label, 100)


def _bank_snapshot(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    account = banking._bank(conn, identity)
    configuration.assert_master_active(conn, "accounts", identity)
    if identity in ac.subledger_control_accounts(conn):
        raise ac.ValidationError("Rekening tidak boleh menjadi akun kontrol modul lain.")
    registered = conn.execute(
        "SELECT bank_name FROM bank_accounts WHERE account_id=?", (identity,)
    ).fetchone()
    return {
        "id": identity,
        "code": account["code"],
        "name": account["name"],
        "bank_name": registered[0] if registered else "",
        "revision": configuration.get_master(conn, "accounts", identity)["revision"],
    }


def _lines(
    conn: sqlite3.Connection, data: dict[str, Any], direction: str, bank_id: str
) -> list[dict[str, Any]]:
    raw = data.get("lines")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise ac.ValidationError("Transaksi memerlukan 1–50 baris akun.")
    mode = str(data.get("tax_mode") or "exclusive")
    if mode not in {"exclusive", "inclusive"}:
        raise ac.ValidationError("Pilih nominal sebelum atau termasuk pajak.")
    protected = ac.subledger_control_accounts(conn)
    result = []
    for item in raw:
        if not isinstance(item, dict):
            raise ac.ValidationError("Baris transaksi tidak valid.")
        account = ac.account(conn, str(item.get("account_id") or ""))
        configuration.assert_master_active(conn, "accounts", account["id"])
        if account["id"] == bank_id or account["id"] in protected:
            raise ac.ValidationError("Akun kontrol harus memakai modul asal, bukan transaksi kas.")
        if (
            account["system_role"] == "bank"
            or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (account["id"],)).fetchone()
        ):
            raise ac.ValidationError("Gunakan transfer untuk perpindahan antar rekening.")
        original = ac.money(item.get("amount"))
        tax = commerce_policy.resolve_line_tax(
            conn,
            "sale" if direction == "receive" else "purchase",
            {"tax_id": item.get("tax_id")},
            {},
            original,
        )
        if tax:
            mapped = configuration.tax_account(
                conn, tax["account_id"], "asset" if direction == "spend" else "liability"
            )
            tax["account"] = {name: mapped[name] for name in ["id", "code", "name", "kind"]}
        net = original
        if tax and mode == "inclusive":
            with localcontext() as context:
                context.prec = 40
                net = int(
                    (Decimal(original) * 100 / (100 + Decimal(tax["rate"]))).quantize(
                        Decimal(1), rounding=ROUND_HALF_UP
                    )
                )
            tax.update(tax_minor=original - net, basis_minor=net)
        if net <= 0:
            raise ac.ValidationError("Nominal terlalu kecil untuk menghasilkan nilai sebelum pajak positif.")
        tax_minor = tax["tax_minor"] if tax else 0
        result.append(
            {
                "account_id": account["id"],
                "account_code": account["code"],
                "account_name": account["name"],
                "description": _optional(item.get("description"), "Deskripsi baris", 500)
                or data["description"],
                "input_minor": original,
                "net_minor": net,
                "tax_minor": tax_minor,
                "total_minor": net + tax_minor,
                "tax": tax,
                "tax_mode": mode,
                "source_line_id": _source(item.get("source_line_id"), "ID baris sumber") or None,
            }
        )
    if sum(line["total_minor"] for line in result) > ac.MAX_MINOR:
        raise ac.ValidationError("Total transaksi melebihi batas nominal.")
    return result


def _number(conn: sqlite3.Connection, direction: str, requested: Any) -> str:
    explicit = _optional(requested, "Nomor transaksi", 40)
    if explicit:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/_.-]{0,39}", explicit):
            raise ac.ValidationError("Nomor memakai huruf/angka, garis miring, titik, strip atau underscore.")
        if conn.execute("SELECT 1 FROM bank_cash_documents WHERE number=?", (explicit,)).fetchone():
            raise ac.ValidationError("Nomor transaksi sudah digunakan pada perusahaan ini.")
        return explicit
    while True:
        number = configuration.next_document_number(
            conn, "bank_cash_" + direction, "BKM" if direction == "receive" else "BKK"
        )
        if not conn.execute("SELECT 1 FROM bank_cash_documents WHERE number=?", (number,)).fetchone():
            return number


def create(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.cash_document", key, data):
            return result
        namespace = _source(data.get("source_namespace"), "Namespace sumber")
        source_id = _source(data.get("source_id"), "ID sumber")
        if bool(namespace) != bool(source_id):
            raise ac.ValidationError("Namespace dan ID sumber harus diisi bersama.")
        if namespace:
            previous = conn.execute(
                "SELECT * FROM bank_cash_sources WHERE source_namespace=? AND source_id=?",
                (namespace, source_id),
            ).fetchone()
            if previous:
                if previous["request_sha256"] != ac.canonical(data):
                    raise ac.ValidationError("ID sumber sudah digunakan dengan isi berbeda.")
                ac.remember(conn, actor, "bank.cash_document", key, data, previous["cash_document_id"])
                return str(previous["cash_document_id"])
        direction = str(data.get("direction") or "")
        if direction not in {"receive", "spend"}:
            raise ac.ValidationError("Pilih Terima uang atau Kirim uang.")
        bank = _bank_snapshot(conn, str(data.get("account_id") or ""))
        contact_id = str(data.get("contact_id") or "")
        contact = conn.execute("SELECT id,code,name FROM contacts WHERE id=?", (contact_id,)).fetchone()
        if not contact:
            raise ac.ValidationError("Pilih kontak transaksi.")
        configuration.assert_master_active(conn, "contacts", contact_id)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        description = _text(data.get("description", ""), "Keterangan", 500)
        lines = _lines(conn, {**data, "description": description}, direction, bank["id"])
        source_lines = [line["source_line_id"] for line in lines if line["source_line_id"]]
        if source_lines and (
            not namespace or len(source_lines) != len(lines) or len(set(source_lines)) != len(source_lines)
        ):
            raise ac.ValidationError(
                "ID baris sumber memerlukan pasangan namespace/dokumen dan ID unik pada seluruh baris."
            )
        tag_ids = data.get("tag_ids", [])
        if (
            not isinstance(tag_ids, list)
            or len(tag_ids) > 20
            or any(not isinstance(x, str) for x in tag_ids)
            or len(set(tag_ids)) != len(tag_ids)
        ):
            raise ac.ValidationError("Pilih maksimal 20 tag unik.")
        tags = [commerce_policy._selected(conn, identity, "tag") for identity in tag_ids]
        reference = _optional(data.get("reference"), "Referensi", 1000)
        number = _number(conn, direction, data.get("number"))
        subtotal = sum(line["net_minor"] for line in lines)
        tax = sum(line["tax_minor"] for line in lines)
        total = subtotal + tax
        document = ac.create_document(conn, actor, "manual", effective, description, total, contact_id)
        identity = uid()
        snapshot = {
            "policy": "bank-cash-local-v1",
            "tax_mode": str(data.get("tax_mode") or "exclusive"),
            "bank": bank,
            "contact": dict(contact),
            "tags": tags,
            "reference": reference,
            "source_namespace": namespace,
            "source_id": source_id,
        }
        conn.execute(
            "INSERT INTO bank_cash_documents VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                document,
                number,
                direction,
                bank["id"],
                subtotal,
                tax,
                total,
                reference,
                json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        journal = [
            (
                bank["id"],
                total if direction == "receive" else 0,
                total if direction == "spend" else 0,
                description,
            )
        ]
        for position, line in enumerate(lines):
            conn.execute(
                "INSERT INTO bank_cash_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    uid(),
                    identity,
                    position,
                    line["account_id"],
                    line["description"],
                    line["input_minor"],
                    line["net_minor"],
                    line["tax_minor"],
                    line["total_minor"],
                    line["tax"]["account_id"] if line["tax"] else None,
                    line["source_line_id"],
                    json.dumps(line, ensure_ascii=False, sort_keys=True),
                ),
            )
            journal.append(
                (
                    line["account_id"],
                    line["net_minor"] if direction == "spend" else 0,
                    line["net_minor"] if direction == "receive" else 0,
                    line["description"],
                )
            )
            if line["tax_minor"]:
                journal.append(
                    (
                        line["tax"]["account_id"],
                        line["tax_minor"] if direction == "spend" else 0,
                        line["tax_minor"] if direction == "receive" else 0,
                        "Pajak · " + line["description"],
                    )
                )
        ac.post(conn, document, journal)
        if namespace:
            conn.execute(
                "INSERT INTO bank_cash_sources VALUES(?,?,?,?)",
                (namespace, source_id, ac.canonical(data), identity),
            )
        audit(
            conn,
            actor["id"],
            "bank.cash_document.posted",
            "bank_cash_document",
            identity,
            {"document_id": document, "number": number, "total_minor": total, "lines": len(lines)},
        )
        ac.remember(conn, actor, "bank.cash_document", key, data, identity)
        return identity


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT c.*,d.effective_date,d.status,d.description,d.contact_id,d.number journal_number,d.reversed_by FROM bank_cash_documents c JOIN documents d ON d.id=c.document_id WHERE c.id=?",
        (identity,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Transaksi kas tidak ditemukan pada perusahaan ini.")
    lines = []
    for item in conn.execute(
        "SELECT * FROM bank_cash_lines WHERE cash_document_id=? ORDER BY position,id", (identity,)
    ):
        lines.append({**dict(item), "snapshot": json.loads(item["snapshot_json"])})
    return {**dict(row), "snapshot": json.loads(row["snapshot_json"]), "lines": lines}


def reverse(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "bank.cash_document.reverse", key, data):
            return result
        document = get(conn, str(data.get("cash_id") or ""))
        if conn.execute(
            "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON c.target_kind='journal' AND c.target_id=l.id JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=? LIMIT 1",
            (document["document_id"],),
        ).fetchone():
            raise ac.ValidationError("Batalkan pencocokan rekonsiliasi terlebih dahulu.")
        with banking._cash_reverse_scope(conn, document["document_id"]):
            result = ac.reverse_document(
                conn,
                actor,
                {
                    "document_id": document["document_id"],
                    "date": data.get("date"),
                    "reason": data.get("reason"),
                },
                hashlib.sha256(("bank-cash-reverse:" + key).encode()).hexdigest(),
            )
        audit(
            conn,
            actor["id"],
            "bank.cash_document.reversed",
            "bank_cash_document",
            document["id"],
            {"reversal_document_id": result},
        )
        ac.remember(conn, actor, "bank.cash_document.reverse", key, data, result)
        return result


def _records_query(conn: sqlite3.Connection, params: dict[str, Any]) -> tuple[str, list[Any]]:
    criteria, values = history._criteria(
        params, "c.number||' '||d.description||' '||c.reference", "d.effective_date"
    )
    if params.get("cash_id"):
        get(conn, str(params["cash_id"]))
        criteria += " AND c.id=?"
        values.append(params["cash_id"])
    if params.get("account_id"):
        banking._bank(conn, str(params["account_id"]))
        criteria += " AND c.account_id=?"
        values.append(params["account_id"])
    state = params.get("status", "all")
    if state not in {"all", "posted", "void"}:
        raise ac.ValidationError("Status transaksi tidak valid.")
    if state != "all":
        criteria += " AND d.status=?"
        values.append(state)
    if params.get("direction"):
        if params["direction"] not in {"receive", "spend"}:
            raise ac.ValidationError("Jenis transaksi tidak valid.")
        criteria += " AND c.direction=?"
        values.append(params["direction"])
    query = (
        "SELECT c.*,d.effective_date,d.description,d.status,d.number journal_number FROM bank_cash_documents c JOIN documents d ON d.id=c.document_id WHERE "
        + criteria
    )
    return query, values


def records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    query, values = _records_query(conn, params)
    yield from history.iter_sql(conn, query, values, "d.effective_date DESC,c.number,c.id")


def export_records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    # One batched join, rather than a header and line query per document. The
    # caller spools inside a transaction, so pages share the same read snapshot.
    headers, values = _records_query(conn, params)
    query = (
        "SELECT h.*,l.position,l.source_line_id,l.description line_description,"
        "l.snapshot_json line_snapshot_json,l.net_minor,l.tax_minor line_tax_minor,"
        "l.total_minor line_total_minor FROM (" + headers + ") h "
        "JOIN bank_cash_lines l ON l.cash_document_id=h.id"
    )
    for document in history.iter_sql(
        conn, query, values, "h.effective_date DESC,h.number,h.id,l.position,l.id"
    ):
        snapshot = json.loads(document["snapshot_json"])
        line = json.loads(document["line_snapshot_json"])
        yield {
            "id": document["id"],
            "number": document["number"],
            "journal_number": document["journal_number"],
            "date": document["effective_date"],
            "direction": document["direction"],
            "status": document["status"],
            "bank_name": snapshot["bank"]["name"],
            "contact_name": snapshot["contact"]["name"],
            "reference": document["reference"],
            "source_namespace": snapshot["source_namespace"],
            "source_id": snapshot["source_id"],
            "line_source_id": document["source_line_id"],
            "tags": "; ".join(x["name"] for x in snapshot["tags"]),
            "line": document["position"] + 1,
            "account_code": line["account_code"],
            "account_name": line["account_name"],
            "description": document["line_description"],
            "net_minor": document["net_minor"],
            "tax_minor": document["line_tax_minor"],
            "line_total_minor": document["line_total_minor"],
            "document_total_minor": document["total_minor"],
        }


EXPORT_COLUMNS = [
    (name, "document_total_minor_repeated" if name == "document_total_minor" else name)
    for name in (
        "id",
        "number",
        "journal_number",
        "date",
        "direction",
        "status",
        "bank_name",
        "contact_name",
        "reference",
        "source_namespace",
        "source_id",
        "line_source_id",
        "tags",
        "line",
        "account_code",
        "account_name",
        "description",
        "net_minor",
        "tax_minor",
        "line_total_minor",
        "document_total_minor",
    )
]


def tax_records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Cash tax event lines, including a negative event at reversal date.

    A current void flag never removes an original event from an earlier period.
    Only configured-tax lines appear; an untaxed cash line is not a tax basis.
    """
    allowed = {
        "q",
        "start",
        "end",
        "page",
        "per_page",
        "account_id",
        "contact_id",
        "tax_account_id",
        "tax_id",
        "cash_id",
        "direction",
    }
    if set(params) - allowed:
        raise ac.ValidationError("Filter pajak kas tidak didukung; gunakan tanggal peristiwa Dari/Sampai.")
    criteria, values = history._criteria(params, "number||' '||reference||' '||description", "event_date")
    for field, table in [
        ("account_id", "accounts"),
        ("contact_id", "contacts"),
        ("tax_account_id", "accounts"),
    ]:
        if params.get(field):
            if not conn.execute("SELECT 1 FROM " + table + " WHERE id=?", (params[field],)).fetchone():
                raise ac.ValidationError("Filter " + field + " tidak tersedia pada perusahaan ini.")
            criteria += " AND " + field + "=?"
            values.append(params[field])
    if params.get("cash_id"):
        get(conn, str(params["cash_id"]))
        criteria += " AND cash_id=?"
        values.append(params["cash_id"])
    if params.get("direction"):
        if params["direction"] not in {"receive", "spend"}:
            raise ac.ValidationError("Jenis transaksi tidak valid.")
        criteria += " AND direction=?"
        values.append(params["direction"])
    original = "SELECT c.id cash_id,c.number,c.direction,c.account_id,c.reference,d.contact_id,l.id line_id,l.position,l.description,l.net_minor,l.tax_minor,l.total_minor,l.tax_account_id,l.snapshot_json line_snapshot_json,c.snapshot_json header_snapshot_json,d.id event_document_id,d.number event_number,d.effective_date event_date,1 event_sign FROM bank_cash_documents c JOIN documents d ON d.id=c.document_id JOIN journal_entries j ON j.document_id=d.id AND j.state='posted' JOIN bank_cash_lines l ON l.cash_document_id=c.id"
    reversal = "SELECT c.id cash_id,c.number,c.direction,c.account_id,c.reference,d.contact_id,l.id line_id,l.position,l.description,l.net_minor,l.tax_minor,l.total_minor,l.tax_account_id,l.snapshot_json line_snapshot_json,c.snapshot_json header_snapshot_json,r.id event_document_id,r.number event_number,r.effective_date event_date,-1 event_sign FROM bank_cash_documents c JOIN documents d ON d.id=c.document_id JOIN journal_entries j ON j.document_id=d.id AND j.state='posted' JOIN documents r ON r.id=d.reversed_by JOIN journal_entries rj ON rj.document_id=r.id AND rj.reversal_of=j.id AND rj.state='posted' JOIN bank_cash_lines l ON l.cash_document_id=c.id"
    query = "SELECT * FROM (" + original + " UNION ALL " + reversal + ") cash_tax WHERE " + criteria
    for raw in history.iter_sql(conn, query, values, "event_date,number,position,event_sign DESC,line_id"):
        line = json.loads(raw["line_snapshot_json"])
        tax = line.get("tax")
        if not tax:
            continue
        if params.get("tax_id") and tax["configuration"]["id"] != params["tax_id"]:
            continue
        header = json.loads(raw["header_snapshot_json"])
        account = tax.get("account") or {
            "id": tax["account_id"],
            "code": "",
            "name": "Identitas akun historis belum direkam",
        }
        sign = int(raw["event_sign"])
        yield {
            "cash_id": raw["cash_id"],
            "number": raw["number"],
            "line": raw["position"] + 1,
            "date": raw["event_date"],
            "event": "original" if sign == 1 else "reversal",
            "event_document_id": raw["event_document_id"],
            "journal_number": raw["event_number"],
            "direction": raw["direction"],
            "bank_name": header["bank"]["name"],
            "contact": header["contact"]["name"],
            "reference": raw["reference"],
            "tax_id": tax["configuration"]["id"],
            "tax_name": tax["configuration"]["name"],
            "rate": tax["rate"],
            "tax_account_id": account["id"],
            "tax_account_code": account["code"],
            "tax_account_name": account["name"],
            "description": raw["description"],
            "net_minor": sign * int(raw["net_minor"]),
            "tax_minor": sign * int(raw["tax_minor"]),
            "total_minor": sign * int(raw["total_minor"]),
            "_url": "/bank/cash-documents/" + raw["cash_id"],
        }


TAX_EXPORT_COLUMNS = [
    (name, name)
    for name in (
        "cash_id",
        "number",
        "line",
        "date",
        "event",
        "journal_number",
        "direction",
        "bank_name",
        "contact",
        "reference",
        "tax_id",
        "tax_name",
        "rate",
        "tax_account_id",
        "tax_account_code",
        "tax_account_name",
        "description",
        "net_minor",
        "tax_minor",
        "total_minor",
    )
]
