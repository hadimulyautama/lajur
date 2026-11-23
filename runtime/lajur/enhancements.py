from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import banking, configuration, inventory
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role


def _read_actor(actor: sqlite3.Row | None) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Autentikasi aktif diperlukan.")


def _decimal(value: int, scale: int) -> str:
    sign = "-" if value < 0 else ""
    major, minor = divmod(abs(value), scale)
    return f"{sign}{major}.{minor:0{len(str(scale)) - 1}}"


def log_export(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    report_id: str,
    params: dict[str, Any],
    format_: str,
    content: bytes,
    row_count: int,
    title: str | None = None,
    *,
    presentation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from .report_catalog import catalog

    _read_actor(actor)
    descriptor = next((x for x in catalog() if x["id"] == report_id or x["name"] == report_id), None)
    if not descriptor or descriptor["status"] not in {"implemented", "synthetic_adapter_only"}:
        raise ac.ValidationError("Laporan tidak tersedia untuk ekspor.")
    if (
        format_ not in {"csv", "xlsx", "print"}
        or not isinstance(content, bytes)
        or not 0 < len(content) <= 20 * 1024 * 1024
        or type(row_count) is not int
        or not 0 <= row_count <= 100000
    ):
        raise ac.ValidationError("Format/ukuran/jumlah baris ekspor tidak valid.")
    filters: dict[str, Any] = {
        k: str(v)
        for k, v in params.items()
        if k
        in {
            "start",
            "end",
            "as_of",
            "account_id",
            "account",
            "warehouse_id",
            "product_id",
            "contact_id",
            "tag_id",
        }
    }
    digest = hashlib.sha256(content).hexdigest()
    job_id = uid()
    created = now()
    title = title or descriptor["name"]
    context = {
        "status": descriptor["status"],
        "verification": descriptor["verification"],
        "live_verified": False,
    }
    if descriptor["status"] == "synthetic_adapter_only":
        context.update(
            {
                "data_mode": "synthetic_provider_simulation",
                "label": "SIMULASI DATA SINTETIS — BELUM TERVERIFIKASI LIVE",
            }
        )
        if "SIMULASI" not in title:
            title += " — SIMULASI"
    filters["_report_context"] = context
    if presentation:
        filters["_presentation"] = presentation
    with transaction(conn):
        conn.execute(
            "INSERT INTO report_export_jobs VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                job_id,
                descriptor["id"],
                title,
                format_,
                json.dumps(filters, sort_keys=True),
                row_count,
                digest,
                len(content),
                actor["id"],
                created,
            ),
        )
        audit(
            conn,
            actor["id"],
            "report.exported",
            "export_job",
            job_id,
            {
                "report_id": descriptor["id"],
                "format": format_,
                "sha256": digest,
                "rows": row_count,
                "bytes": len(content),
                "report_context": context,
                **({"presentation": presentation} if presentation else {}),
            },
        )
    extension = "html" if format_ == "print" else format_
    filename = (
        ("simulasi-" if descriptor["status"] == "synthetic_adapter_only" else "")
        + descriptor["id"]
        + "."
        + extension
    )
    return {
        "id": job_id,
        "filename": filename,
        "content_type": {
            "csv": "text/csv; charset=utf-8",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "print": "text/html; charset=utf-8",
        }[format_],
        "content_disposition": 'attachment; filename="' + filename + '"',
        "sha256": digest,
        "row_count": row_count,
        "created_at": created,
        "report_context": context,
    }


def report_export(
    conn: sqlite3.Connection, actor: sqlite3.Row, report_id: str, params: dict[str, Any] | None = None
) -> tuple[dict[str, Any], bytes]:
    from .report_catalog import run_report

    _read_actor(actor)
    params = params or {}
    filters = {
        key: str(value)
        for key, value in params.items()
        if key
        in {
            "start",
            "end",
            "as_of",
            "account_id",
            "account",
            "warehouse_id",
            "product_id",
            "contact_id",
            "tag_id",
        }
    }
    with transaction(conn):
        report = run_report(conn, report_id, filters)
        if report["status"] not in {"implemented", "synthetic_adapter_only"}:
            raise ac.ValidationError("Laporan ini belum tersedia untuk ekspor: " + " ".join(report["notes"]))
        if len(report["rows"]) > 100000:
            raise ac.ValidationError("Ekspor melebihi 100.000 baris; persempit filter.")
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        if report["status"] == "synthetic_adapter_only":
            writer.writerow(
                [
                    report["title"],
                    "SIMULASI DATA SINTETIS — BELUM TERVERIFIKASI LIVE",
                    "SIMULASI TIDAK SAH"
                    if report.get("source_leaf") == "Laporan E-meterai"
                    else "Tidak ada pembayaran provider nyata",
                ]
            )
        writer.writerow([column["label"] for column in report["columns"]])
        for row in report["rows"]:
            cells = []
            for column in report["columns"]:
                value = row.get(column["key"], "")
                if value is None:
                    value = ""
                if column["type"] in {"money", "quantity"} and isinstance(value, int):
                    value = _decimal(value, 100 if column["type"] == "money" else 1000)
                elif column["type"] == "integer" and isinstance(value, int):
                    value = str(value)
                else:
                    value = str(value)
                    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
                        value = "'" + value
                cells.append(value)
            writer.writerow(cells)
        content = output.getvalue().encode("utf-8-sig")
        if len(content) > 20 * 1024 * 1024:
            raise ac.ValidationError("Ukuran ekspor melebihi 20 MiB; persempit filter.")
        return log_export(
            conn,
            actor,
            report["id"],
            {**report.get("period", {}), **filters},
            "csv",
            content,
            len(report["rows"]),
            report["title"],
        ), content


def set_shipping(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "shipping.set", key, data):
            return result
        target = str(data.get("trade_document_id", ""))
        document = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind IN ('quote','order','delivery','invoice','return')",
            (target,),
        ).fetchone()
        if not document:
            raise ac.ValidationError("Dokumen pengiriman tidak ditemukan pada perusahaan ini.")
        if document["status"] in {"void", "cancelled", "rejected"}:
            raise ac.ValidationError("Dokumen dibatalkan tidak dapat diubah metadata pengirimannya.")
        dispatch = ac.iso_date(data.get("dispatch_date") or document["effective_date"])
        ac.assert_open(conn, document["effective_date"])
        ac.assert_open(conn, dispatch)
        expedition_id = data.get("expedition_id") or None
        expedition = (
            conn.execute(
                "SELECT * FROM configuration_records WHERE id=? AND kind='shipping' AND active=1",
                (expedition_id,),
            ).fetchone()
            if expedition_id
            else None
        )
        if expedition_id and not expedition:
            raise ac.ValidationError("Ekspedisi aktif tidak ditemukan.")
        old = conn.execute("SELECT * FROM trade_shipping WHERE trade_document_id=?", (target,)).fetchone()
        if "revision" in data and str(data["revision"]) != str(old["revision"] if old else 0):
            raise ac.ValidationError("Metadata sudah berubah. Muat ulang form.")
        revision = old["revision"] + 1 if old else 1
        snapshot = {
            "trade_document_id": target,
            "expedition_id": expedition_id,
            "expedition_name": expedition["name"] if expedition else "Tanpa ekspedisi",
            "dispatch_date": dispatch,
            "tracking_reference": ac.text(data.get("tracking_reference", ""), "Referensi/resi", 200, False),
            "region": ac.text(data.get("region", ""), "Region", 200, False),
            "sales_person": ac.text(data.get("sales_person", ""), "Sales", 200, False),
            "revision": revision,
            "actor_id": actor["id"],
            "updated_at": now(),
        }
        conn.execute(
            "INSERT INTO trade_shipping VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(trade_document_id) DO UPDATE SET expedition_id=excluded.expedition_id,expedition_name=excluded.expedition_name,dispatch_date=excluded.dispatch_date,tracking_reference=excluded.tracking_reference,region=excluded.region,sales_person=excluded.sales_person,revision=excluded.revision,actor_id=excluded.actor_id,updated_at=excluded.updated_at",
            tuple(snapshot.values()),
        )
        conn.execute(
            "INSERT INTO trade_shipping_versions VALUES(?,?,?,?,?,?)",
            (uid(), target, revision, json.dumps(snapshot, sort_keys=True), actor["id"], now()),
        )
        audit(conn, actor["id"], "shipping.updated", "trade_document", target, snapshot)
        ac.remember(conn, actor, "shipping.set", key, data, target)
        return target


def get_shipping(conn: sqlite3.Connection, trade_document_id: str) -> dict[str, Any]:
    document = conn.execute(
        "SELECT id,number,effective_date,metadata_json FROM trade_documents WHERE id=?", (trade_document_id,)
    ).fetchone()
    if not document:
        raise ac.ValidationError("Dokumen perdagangan tidak ditemukan.")
    row = conn.execute(
        "SELECT * FROM trade_shipping WHERE trade_document_id=?", (trade_document_id,)
    ).fetchone()
    result = (
        dict(row)
        if row
        else {
            "trade_document_id": trade_document_id,
            "expedition_id": "",
            "expedition_name": "Belum ditetapkan",
            "dispatch_date": document["effective_date"],
            "tracking_reference": "",
            "region": "",
            "sales_person": json.loads(document["metadata_json"]).get("sales_person", ""),
            "revision": 0,
        }
    )
    result["number"] = document["number"]
    result["versions"] = [
        dict(x)
        for x in conn.execute(
            "SELECT * FROM trade_shipping_versions WHERE trade_document_id=? ORDER BY revision",
            (trade_document_id,),
        )
    ]
    return result


def _liability(conn: sqlite3.Connection, kind: str) -> str:
    role, code, name = (
        ("employee_claims", "2180", "Utang Klaim Pegawai")
        if kind == "claim"
        else ("expense_payable", "2190", "Utang Biaya Terutang")
    )
    row = conn.execute("SELECT id FROM accounts WHERE system_role=?", (role,)).fetchone()
    if row:
        return ac.account(conn, row["id"], "liability")["id"]
    if conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
        code = "CLM-LIAB" if kind == "claim" else "DEF-LIAB"
        suffix = 1
        while conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
            suffix += 1
            code = ("CLM-LIAB-" if kind == "claim" else "DEF-LIAB-") + str(suffix)
    account_id = uid()
    conn.execute(
        "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,'liability',?,?)",
        (account_id, code, name, role, now()),
    )
    return account_id


def submit_claim(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "claim.submit", key, data):
            return result
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        due = ac.iso_date(data.get("due_date") or effective)
        if due < effective:
            raise ac.ValidationError("Jatuh tempo tidak boleh sebelum tanggal biaya.")
        contact = str(data.get("contact_id", ""))
        if not conn.execute("SELECT 1 FROM contacts WHERE id=?", (contact,)).fetchone():
            raise ac.ValidationError("Penerima/pegawai tidak ditemukan.")
        configuration.assert_master_active(conn, "contacts", contact)
        kind = str(data.get("kind", "claim"))
        if kind not in {"claim", "deferred"}:
            raise ac.ValidationError("Jenis biaya tidak valid.")
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        raw = data.get("lines") or [
            {"account_id": data.get("account_id"), "amount": data.get("amount"), "description": description}
        ]
        if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
            raise ac.ValidationError("Biaya memerlukan 1–50 baris.")
        lines = []
        for item in raw:
            if not isinstance(item, dict):
                raise ac.ValidationError("Baris biaya tidak valid.")
            lines.append(
                (
                    ac.account(conn, str(item.get("account_id", "")), "expense")["id"],
                    ac.money(item.get("amount")),
                    ac.text(item.get("description") or description, "Keterangan baris", 500),
                )
            )
        total = sum(x[1] for x in lines)
        if total > ac.MAX_MINOR:
            raise ac.ValidationError("Total biaya melebihi batas nominal.")
        identity = uid()
        seq = conn.execute("SELECT COUNT(*)+1 FROM expense_claims WHERE kind=?", (kind,)).fetchone()[0]
        number = ("CLM-" if kind == "claim" else "DEF-") + f"{seq:05}"
        conn.execute(
            "INSERT INTO expense_claims VALUES(?,?,?,?,?,?,?,?,?,?)",
            (identity, number, kind, contact, effective, due, description, total, actor["id"], now()),
        )
        for index, (account, amount, note) in enumerate(lines):
            conn.execute(
                "INSERT INTO expense_claim_lines VALUES(?,?,?,?,?,?)",
                (uid(), identity, index, account, note, amount),
            )
        audit(
            conn,
            actor["id"],
            "claim.submitted" if kind == "claim" else "expense.deferred.created",
            "expense_claim",
            identity,
            {"kind": kind, "amount_minor": total},
        )
        ac.remember(conn, actor, "claim.submit", key, data, identity)
        return identity


def _approval_post(conn: sqlite3.Connection, actor: sqlite3.Row, claim_id: str, effective: str) -> str:
    claim = conn.execute("SELECT * FROM expense_claims WHERE id=?", (claim_id,)).fetchone()
    if not claim:
        raise ac.ValidationError("Biaya/klaim tidak ditemukan.")
    if conn.execute(
        "SELECT 1 FROM expense_claim_approvals WHERE claim_id=? UNION ALL SELECT 1 FROM expense_claim_rejections WHERE claim_id=?",
        (claim_id, claim_id),
    ).fetchone():
        raise ac.ValidationError("Biaya/klaim sudah diproses.")
    if effective < claim["claim_date"]:
        raise ac.ValidationError("Persetujuan tidak boleh sebelum tanggal biaya.")
    liability = _liability(conn, claim["kind"])
    description = "Pengakuan " + claim["number"] + ": " + claim["description"]
    document = ac.create_document(
        conn, actor, "manual", effective, description, claim["amount_minor"], claim["contact_id"]
    )
    lines = [
        (x["expense_account_id"], x["amount_minor"], 0, x["description"])
        for x in conn.execute(
            "SELECT * FROM expense_claim_lines WHERE claim_id=? ORDER BY sequence", (claim_id,)
        )
    ]
    lines.append((liability, 0, claim["amount_minor"], description))
    ac.post(conn, document, lines)
    conn.execute(
        "INSERT INTO expense_claim_approvals VALUES(?,?,?,?,?,?)",
        (claim_id, document, liability, effective, actor["id"], now()),
    )
    audit(
        conn,
        actor["id"],
        "claim.approved" if claim["kind"] == "claim" else "expense.deferred.posted",
        "expense_claim",
        claim_id,
        {"document_id": document, "amount_minor": claim["amount_minor"]},
    )
    return document


def approve_claim(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "claim.approve", key, data):
            return result
        claim_id = str(data.get("claim_id", ""))
        _approval_post(conn, actor, claim_id, ac.iso_date(data.get("date")))
        ac.remember(conn, actor, "claim.approve", key, data, claim_id)
        return claim_id


def create_deferred_expense(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "expense.deferred", key, data):
            return result
        claim_id = submit_claim(
            conn,
            actor,
            {**data, "kind": "deferred"},
            hashlib.sha256(("deferred:" + key).encode()).hexdigest(),
        )
        _approval_post(conn, actor, claim_id, ac.iso_date(data.get("date")))
        ac.remember(conn, actor, "expense.deferred", key, data, claim_id)
        return claim_id


def reject_claim(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "claim.reject", key, data):
            return result
        claim_id = str(data.get("claim_id", ""))
        claim = conn.execute("SELECT * FROM expense_claims WHERE id=?", (claim_id,)).fetchone()
        if (
            not claim
            or conn.execute(
                "SELECT 1 FROM expense_claim_approvals WHERE claim_id=? UNION ALL SELECT 1 FROM expense_claim_rejections WHERE claim_id=?",
                (claim_id, claim_id),
            ).fetchone()
        ):
            raise ac.ValidationError("Klaim pending tidak ditemukan.")
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < claim["claim_date"]:
            raise ac.ValidationError("Penolakan tidak boleh sebelum tanggal klaim.")
        reason = ac.text(data.get("reason", ""), "Alasan penolakan", 500)
        conn.execute(
            "INSERT INTO expense_claim_rejections VALUES(?,?,?,?,?)",
            (claim_id, effective, reason, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "claim.rejected",
            "expense_claim",
            claim_id,
            {"reason": reason, "date": effective},
        )
        ac.remember(conn, actor, "claim.reject", key, data, claim_id)
        return claim_id


def claim_position(conn: sqlite3.Connection, claim_id: str, as_of: str | None = None) -> dict[str, Any]:
    end = ac.iso_date(as_of) if as_of else "9999-12-31"
    row = conn.execute(
        "SELECT c.*,p.name contact,p.kind contact_kind FROM expense_claims c JOIN contacts p ON p.id=c.contact_id WHERE c.id=?",
        (claim_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Biaya/klaim tidak ditemukan pada perusahaan ini.")
    result = dict(row)
    result["lines"] = [
        dict(x)
        for x in conn.execute(
            "SELECT l.*,a.code,a.name account_name FROM expense_claim_lines l JOIN accounts a ON a.id=l.expense_account_id WHERE claim_id=? ORDER BY sequence",
            (claim_id,),
        )
    ]
    approval = conn.execute("SELECT * FROM expense_claim_approvals WHERE claim_id=?", (claim_id,)).fetchone()
    rejection = conn.execute(
        "SELECT * FROM expense_claim_rejections WHERE claim_id=?", (claim_id,)
    ).fetchone()
    result["approval"] = dict(approval) if approval else None
    result["rejection"] = dict(rejection) if rejection else None
    payments = [
        dict(x)
        for x in conn.execute(
            "SELECT p.*,d.number FROM expense_claim_payments p JOIN documents d ON d.id=p.document_id WHERE p.claim_id=? ORDER BY effective_date,p.rowid",
            (claim_id,),
        )
    ]
    reversals = [
        dict(x)
        for x in conn.execute(
            "SELECT r.*,d.number FROM expense_claim_reversals r JOIN documents d ON d.id=r.document_id WHERE r.claim_id=? ORDER BY effective_date,r.rowid",
            (claim_id,),
        )
    ]
    reversed_sources = {x["source_document_id"] for x in reversals if x["effective_date"] <= end}
    paid = sum(
        x["amount_minor"]
        for x in payments
        if x["effective_date"] <= end and x["document_id"] not in reversed_sources
    )
    recognized = bool(
        approval and approval["effective_date"] <= end and approval["document_id"] not in reversed_sources
    )
    status = (
        "not_yet_submitted"
        if row["claim_date"] > end
        else "void"
        if approval and approval["document_id"] in reversed_sources
        else "paid"
        if recognized and paid == row["amount_minor"]
        else "partial"
        if recognized and paid
        else "approved"
        if recognized
        else "rejected"
        if rejection and rejection["effective_date"] <= end
        else "pending"
    )
    result.update(
        {
            "status": status,
            "recognized_minor": row["amount_minor"] if recognized else 0,
            "paid_minor": paid,
            "open_minor": row["amount_minor"] - paid if recognized else 0,
            "payments": payments,
            "reversals": reversals,
            "as_of": as_of,
        }
    )
    return result


def list_claims(conn: sqlite3.Connection, as_of: str | None = None) -> list[dict[str, Any]]:
    return [
        claim_position(conn, x[0], as_of)
        for x in conn.execute("SELECT id FROM expense_claims ORDER BY claim_date DESC,rowid DESC")
    ]


def _last_claim_date(conn: sqlite3.Connection, claim_id: str) -> str:
    row = conn.execute(
        "SELECT MAX(effective_date) FROM (SELECT effective_date FROM expense_claim_approvals WHERE claim_id=? UNION ALL SELECT effective_date FROM expense_claim_payments WHERE claim_id=? UNION ALL SELECT effective_date FROM expense_claim_reversals WHERE claim_id=?)",
        (claim_id, claim_id, claim_id),
    ).fetchone()
    return str(row[0] or "0001-01-01")


def pay_claim(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "claim.pay", key, data):
            return result
        claim = claim_position(conn, str(data.get("claim_id", "")))
        if claim["status"] not in {"approved", "partial"}:
            raise ac.ValidationError("Klaim/biaya belum disetujui atau sudah selesai.")
        effective = ac.iso_date(data.get("date"))
        if effective < _last_claim_date(conn, claim["id"]):
            raise ac.ValidationError(
                "Pembayaran tidak boleh mendahului histori pembayaran/pembalik terakhir."
            )
        amount = ac.money(data.get("amount"))
        if amount > claim["open_minor"]:
            raise ac.ValidationError("Pembayaran melebihi sisa klaim/biaya.")
        bank = banking._bank(conn, str(data.get("bank_account_id") or ac.system_account(conn, "bank")))
        description = "Pembayaran " + claim["number"]
        document = ac.create_document(
            conn, actor, "manual", effective, description, amount, claim["contact_id"]
        )
        ac.post(
            conn,
            document,
            [
                (claim["approval"]["liability_account_id"], amount, 0, description),
                (bank["id"], 0, amount, description),
            ],
        )
        payment_id = uid()
        conn.execute(
            "INSERT INTO expense_claim_payments VALUES(?,?,?,?,?,?,?,?)",
            (payment_id, claim["id"], document, effective, amount, bank["id"], actor["id"], now()),
        )
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'claim_payment',?)",
            (document, claim["approval"]["document_id"], amount),
        )
        audit(
            conn,
            actor["id"],
            "claim.paid",
            "expense_claim",
            claim["id"],
            {"payment_id": payment_id, "document_id": document, "amount_minor": amount},
        )
        ac.remember(conn, actor, "claim.pay", key, data, payment_id)
        return payment_id


def reverse_claim(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "claim.reverse", key, data):
            return result
        claim = claim_position(conn, str(data.get("claim_id", "")))
        payment_id = data.get("payment_id") or None
        if payment_id:
            source = next((x for x in claim["payments"] if x["id"] == payment_id), None)
            if not source:
                raise ac.ValidationError("Pembayaran klaim tidak ditemukan.")
        else:
            require_role(actor, "admin")
            source = claim["approval"]
            if claim["paid_minor"]:
                raise ac.ValidationError("Balikkan pembayaran aktif sebelum pengakuan biaya.")
        if not source:
            raise ac.ValidationError("Posting sumber tidak ditemukan.")
        document = conn.execute(
            "SELECT * FROM documents WHERE id=? AND status='posted'", (source["document_id"],)
        ).fetchone()
        if not document:
            raise ac.ValidationError("Posting sudah dibalik atau tidak tersedia.")
        if conn.execute(
            "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON c.target_kind='journal' AND c.target_id=l.id JOIN journal_entries e ON e.id=l.entry_id WHERE e.document_id=?",
            (document["id"],),
        ).fetchone():
            raise ac.ValidationError("Batalkan rekonsiliasi bank terlebih dahulu.")
        effective = ac.iso_date(data.get("date"))
        if effective < _last_claim_date(conn, claim["id"]):
            raise ac.ValidationError("Tanggal pembalik mendahului histori klaim terakhir.")
        reason = ac.text(data.get("reason", ""), "Alasan pembalik", 500)
        reverse = ac.create_document(
            conn,
            actor,
            "reversal",
            effective,
            "Pembalik " + claim["number"] + ": " + reason,
            document["total_minor"],
            claim["contact_id"],
        )
        entry = conn.execute(
            "SELECT id FROM journal_entries WHERE document_id=?", (document["id"],)
        ).fetchone()
        lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (entry["id"],)).fetchall()
        ac.post(
            conn,
            reverse,
            [(x["account_id"], x["credit_minor"], x["debit_minor"], reason) for x in lines],
            entry["id"],
        )
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'claim_reversal',?)",
            (reverse, document["id"], document["total_minor"]),
        )
        conn.execute(
            "INSERT INTO expense_claim_reversals VALUES(?,?,?,?,?,?,?,?,?)",
            (uid(), claim["id"], payment_id, document["id"], reverse, effective, reason, actor["id"], now()),
        )
        conn.execute("UPDATE documents SET status='void',reversed_by=? WHERE id=?", (reverse, document["id"]))
        audit(
            conn,
            actor["id"],
            "claim.reversed",
            "expense_claim",
            claim["id"],
            {"document_id": reverse, "source_document_id": document["id"], "reason": reason},
        )
        ac.remember(conn, actor, "claim.reverse", key, data, reverse)
        return reverse


def set_quota(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "quota.set", key, data):
            return result
        product, warehouse = str(data.get("product_id", "")), str(data.get("warehouse_id", ""))
        if not inventory.is_stock(conn, product):
            raise ac.ValidationError("Produk inventori tidak ditemukan.")
        configuration.assert_master_active(conn, "products", product)
        if not conn.execute(
            "SELECT 1 FROM inventory_warehouses WHERE id=? AND active=1", (warehouse,)
        ).fetchone():
            raise ac.ValidationError("Gudang aktif tidak ditemukan.")
        minimum = inventory.parse_quantity(data.get("minimum", "0"), allow_zero=True)
        maximum = (
            inventory.parse_quantity(data["maximum"], allow_zero=True)
            if str(data.get("maximum", "")).strip()
            else None
        )
        if maximum is not None and maximum < minimum:
            raise ac.ValidationError("Maksimum harus lebih besar atau sama dengan minimum.")
        effective = ac.iso_date(data.get("date") or date.today().isoformat())
        ac.assert_open(conn, effective)
        old = conn.execute(
            "SELECT * FROM warehouse_quotas WHERE product_id=? AND warehouse_id=?", (product, warehouse)
        ).fetchone()
        if old and effective < old["effective_date"]:
            raise ac.ValidationError("Perubahan kuota tidak boleh mendahului versi terakhir.")
        if "revision" in data and str(data["revision"]) != str(old["revision"] if old else 0):
            raise ac.ValidationError("Kuota telah berubah. Muat ulang form.")
        revision = old["revision"] + 1 if old else 1
        conn.execute(
            "INSERT INTO warehouse_quotas VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(product_id,warehouse_id) DO UPDATE SET minimum_milli=excluded.minimum_milli,maximum_milli=excluded.maximum_milli,effective_date=excluded.effective_date,revision=excluded.revision,actor_id=excluded.actor_id,updated_at=excluded.updated_at",
            (product, warehouse, minimum, maximum, effective, revision, actor["id"], now()),
        )
        version = uid()
        conn.execute(
            "INSERT INTO warehouse_quota_versions VALUES(?,?,?,?,?,?,?,?,?)",
            (version, product, warehouse, revision, effective, minimum, maximum, actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "quota.updated",
            "product",
            product,
            {
                "warehouse_id": warehouse,
                "minimum_milli": minimum,
                "maximum_milli": maximum,
                "date": effective,
                "revision": revision,
            },
        )
        ac.remember(conn, actor, "quota.set", key, data, version)
        return version


def quota_positions(conn: sqlite3.Connection, end: str) -> list[dict[str, Any]]:
    end = ac.iso_date(end)
    stock = {(x["product_id"], x["warehouse_id"]): x for x in inventory.stock_as_of(conn, end)}
    rows = conn.execute(
        "SELECT v.*,p.sku,p.name,w.name warehouse FROM warehouse_quota_versions v JOIN products p ON p.id=v.product_id JOIN inventory_warehouses w ON w.id=v.warehouse_id WHERE v.effective_date<=? AND v.revision=(SELECT MAX(x.revision) FROM warehouse_quota_versions x WHERE x.product_id=v.product_id AND x.warehouse_id=v.warehouse_id AND x.effective_date<=?) ORDER BY p.name,w.name",
        (end, end),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        position = stock.get(
            (row["product_id"], row["warehouse_id"]), {"quantity_milli": 0, "value_minor": 0}
        )
        item.update(position)
        quantity = position["quantity_milli"]
        item["quota_status"] = (
            "below_minimum"
            if quantity < row["minimum_milli"]
            else "above_maximum"
            if row["maximum_milli"] is not None and quantity > row["maximum_milli"]
            else "within_quota"
        )
        result.append(item)
    return result
