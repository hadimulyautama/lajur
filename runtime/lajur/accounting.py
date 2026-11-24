from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from .db import audit, now, transaction, uid
from .security import require_role

MAX_MINOR = 100_000_000_000_000
KINDS = {
    "asset": "Aset",
    "liability": "Liabilitas",
    "equity": "Ekuitas",
    "revenue": "Pendapatan",
    "expense": "Beban",
}


class ValidationError(Exception):
    pass


def text(value: Any, label: str, limit: int = 200, required: bool = True) -> str:
    result = str(value).strip()
    if (required and not result) or len(result) > limit:
        raise ValidationError(f"{label} wajib diisi, maksimal {limit} karakter.")
    return result


def money(value: Any, *, positive: bool = True) -> int:
    if isinstance(value, (float, bool)):
        raise ValidationError("Nominal harus desimal presisi; float/boolean tidak diterima.")
    raw = str(value).strip()
    if not re.fullmatch(r"\d{1,13}(\.\d{1,2})?", raw):
        raise ValidationError("Nominal harus angka desimal tanpa pemisah ribuan, maksimal 2 angka pecahan.")
    try:
        minor = int(Decimal(raw) * 100)
    except (InvalidOperation, ValueError):
        raise ValidationError("Nominal tidak valid.") from None
    if minor > MAX_MINOR or minor < (1 if positive else 0):
        raise ValidationError("Nominal di luar batas yang diizinkan.")
    return minor


def amount_display(value: int) -> str:
    sign = "−" if value < 0 else ""
    major, minor = divmod(abs(value), 100)
    return f"{sign}Rp{major:,}".replace(",", ".") + (f",{minor:02}" if minor else "")


def iso_date(value: Any) -> str:
    try:
        raw = str(value)
        parsed = date.fromisoformat(raw)
        if parsed.isoformat() != raw:
            raise ValueError()
        return raw
    except (ValueError, TypeError):
        raise ValidationError("Tanggal harus valid dalam format YYYY-MM-DD.") from None


def assert_open(conn: sqlite3.Connection, effective: str) -> None:
    lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
    if lock and effective <= lock:
        raise ValidationError(f"Periode sampai {lock} sudah terkunci.")


def account(conn: sqlite3.Connection, account_id: str, kind: str | None = None) -> sqlite3.Row:
    result = conn.execute("SELECT * FROM accounts WHERE id=? AND active=1", (account_id,)).fetchone()
    if not result or (kind and result["kind"] != kind):
        raise ValidationError("Akun tidak tersedia atau kategori akun tidak sesuai.")
    return result


def account_for_reporting(conn: sqlite3.Connection, account_id: str) -> sqlite3.Row:
    """Read preserved local account history, including archived identities.

    Posting/mapping services must continue using account(), which requires an
    active account. The caller's connection already selects the trusted company.
    """
    result = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    if not result:
        raise ValidationError("Akun laporan tidak ditemukan pada perusahaan ini.")
    return result


def system_account(conn: sqlite3.Connection, role: str) -> str:
    row = conn.execute("SELECT id FROM accounts WHERE system_role=? AND active=1", (role,)).fetchone()
    if not row:
        raise ValidationError(f"Mapping akun {role} belum tersedia.")
    return str(row[0])


def canonical(data: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def replay(
    conn: sqlite3.Connection, actor: sqlite3.Row, action: str, key: str, data: dict[str, Any]
) -> str | None:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", key):
        raise ValidationError("Kunci idempotensi tidak valid. Muat ulang form.")
    row = conn.execute("SELECT * FROM idempotency_keys WHERE key=?", (key,)).fetchone()
    if row:
        if (
            row["actor_id"] != actor["id"]
            or row["action"] != action
            or row["request_hash"] != canonical(data)
        ):
            raise ValidationError("Kunci tindakan sudah digunakan dengan isi berbeda. Muat ulang form.")
        return str(row["result_id"])
    return None


def remember(
    conn: sqlite3.Connection, actor: sqlite3.Row, action: str, key: str, data: dict[str, Any], result: str
) -> None:
    conn.execute(
        "INSERT INTO idempotency_keys VALUES(?,?,?,?,?,?)",
        (key, actor["id"], action, canonical(data), result, now()),
    )


def create_document(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    effective: str,
    description: str,
    total: int,
    contact_id: str | None = None,
    due: str | None = None,
    *,
    identity_policy: str = "local_creation",
) -> str:
    if identity_policy not in {"local_creation", "legacy_unknown"}:
        raise ValidationError("Kebijakan identitas dokumen tidak valid.")
    assert_open(conn, effective)
    doc_id = uid()
    prefix = {
        "invoice": "INV",
        "payment": "PAY",
        "expense": "EXP",
        "manual": "JRN",
        "reversal": "REV",
        "opening": "OPN",
    }[kind]
    # Sequence is allocated while holding the SQLite write transaction, never from UI state.
    from .configuration import next_document_number

    number = next_document_number(conn, kind, prefix)
    conn.execute(
        """INSERT INTO documents(id,kind,number,effective_date,contact_id,description,total_minor,status,
                 created_at,created_by,due_date) VALUES(?,?,?,?,?,?,?,'posted',?,?,?)""",
        (doc_id, kind, number, effective, contact_id, description, total, now(), actor["id"], due),
    )
    from .document_snapshots import _freeze_created

    _freeze_created(conn, "financial", doc_id, contact_id, identity_policy)
    return doc_id


def post(
    conn: sqlite3.Connection,
    document_id: str,
    lines: list[tuple[str, int, int, str]],
    reversal_of: str | None = None,
) -> str:
    doc = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
    if not doc:
        raise ValidationError("Dokumen tidak ditemukan.")
    if len(lines) < 2 or sum(x[1] for x in lines) != sum(x[2] for x in lines):
        raise ValidationError("Jurnal harus seimbang: total debit = total kredit.")
    entry_id = uid()
    conn.execute(
        "INSERT INTO journal_entries VALUES(?,?,?,'draft',?,?,?)",
        (entry_id, document_id, doc["effective_date"], doc["description"], reversal_of, now()),
    )
    for account_id, debit, credit, description in lines:
        account(conn, account_id)
        if debit < 0 or credit < 0 or bool(debit) == bool(credit):
            raise ValidationError("Setiap baris jurnal hanya boleh memiliki debit atau kredit positif.")
        conn.execute(
            "INSERT INTO journal_lines VALUES(?,?,?,?,?,?)",
            (uid(), entry_id, account_id, debit, credit, description),
        )
    conn.execute("UPDATE journal_entries SET state='posted' WHERE id=?", (entry_id,))
    return entry_id


def create_invoice(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := replay(conn, actor, "invoice", key, data):
            return result
        from . import business_policy, configuration, inventory

        business_policy.guard_legacy_invoice(conn, str(data.get("contact_id") or ""))

        configuration.enforce_business_rules(conn, "sale", data)
        effective = iso_date(data.get("date"))
        due = iso_date(data.get("due_date"))
        if due < effective:
            raise ValidationError("Jatuh tempo tidak boleh sebelum tanggal tagihan.")
        customer = conn.execute(
            "SELECT * FROM contacts WHERE id=? AND kind='customer'", (data.get("contact_id"),)
        ).fetchone()
        if not customer:
            raise ValidationError("Pilih kontak pelanggan.")
        configuration.assert_master_active(conn, "contacts", customer["id"])
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 50:
            raise ValidationError("Tagihan memerlukan 1–50 baris jasa/nonstok.")
        lines: list[tuple[str, str, int, int, int, str]] = []
        for item in raw_lines:
            product = conn.execute(
                "SELECT * FROM products WHERE id=? AND inventory_tracked=0", (item.get("product_id"),)
            ).fetchone()
            if not product:
                raise ValidationError("Pilih produk jasa/nonstok yang tersedia.")
            configuration.assert_master_active(conn, "products", product["id"])
            from .product_availability import require as require_product_side

            require_product_side(conn, product["id"], "sale")
            if inventory.is_stock(conn, product["id"]) or (
                hasattr(inventory, "is_bundle") and inventory.is_bundle(conn, product["id"])
            ):
                raise ValidationError(
                    "Produk stok/paket harus memakai Dokumen penjualan agar stok dan HPP ikut terposting."
                )
            raw_qty = str(item.get("quantity", ""))
            if not re.fullmatch(r"\d{1,6}(\.\d{1,3})?", raw_qty) or Decimal(raw_qty) <= 0:
                raise ValidationError("Kuantitas harus positif, maksimal 3 angka pecahan.")
            qty = int(Decimal(raw_qty) * 1000)
            price = money(item.get("price"))
            amount = int((Decimal(qty) * price / 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            if not 1 <= amount <= MAX_MINOR:
                raise ValidationError("Jumlah baris di luar batas.")
            lines.append((product["id"], product["name"], qty, price, amount, product["revenue_account_id"]))
        total = sum(x[4] for x in lines)
        if total > MAX_MINOR:
            raise ValidationError("Total tagihan melebihi batas.")
        description = text(data.get("description", "Tagihan jasa"), "Keterangan", 500)
        doc_id = create_document(conn, actor, "invoice", effective, description, total, customer["id"], due)
        journal = [(system_account(conn, "receivable"), total, 0, description)]
        for index, (product_id, name, qty, price, amount, revenue_id) in enumerate(lines):
            conn.execute(
                "INSERT INTO document_lines VALUES(?,?,?,?,?,?,?,?,?)",
                (uid(), doc_id, index, product_id, name, qty, price, amount, revenue_id),
            )
            journal.append((revenue_id, 0, amount, name))
        post(conn, doc_id, journal)
        audit(conn, actor["id"], "invoice.posted", "document", doc_id, {"total_minor": total})
        remember(conn, actor, "invoice", key, data, doc_id)
        return doc_id


def paid_amount(conn: sqlite3.Connection, invoice_id: str) -> int:
    return int(
        conn.execute(
            """SELECT COALESCE(SUM(l.amount_minor),0) FROM document_links l
         JOIN documents p ON p.id=l.source_document_id WHERE l.target_document_id=? AND l.relation='payment'
         AND p.status='posted'""",
            (invoice_id,),
        ).fetchone()[0]
    )


def create_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := replay(conn, actor, "payment", key, data):
            return result
        invoice = conn.execute(
            "SELECT * FROM documents WHERE id=? AND kind='invoice' AND status='posted'",
            (data.get("invoice_id"),),
        ).fetchone()
        if not invoice:
            raise ValidationError("Tagihan aktif tidak ditemukan.")
        amount = money(data.get("amount"))
        effective = iso_date(data.get("date"))
        if effective < invoice["effective_date"]:
            raise ValidationError("Pembayaran tidak boleh sebelum tanggal tagihan.")
        if amount > invoice["total_minor"] - paid_amount(conn, invoice["id"]):
            raise ValidationError("Pembayaran melebihi sisa tagihan.")
        bank = system_account(conn, "bank")
        description = f"Penerimaan {invoice['number']}"
        doc_id = create_document(
            conn, actor, "payment", effective, description, amount, invoice["contact_id"]
        )
        conn.execute("INSERT INTO document_links VALUES(?,?,'payment',?)", (doc_id, invoice["id"], amount))
        post(
            conn,
            doc_id,
            [(bank, amount, 0, description), (system_account(conn, "receivable"), 0, amount, description)],
        )
        audit(
            conn,
            actor["id"],
            "payment.posted",
            "document",
            doc_id,
            {"invoice_id": invoice["id"], "amount_minor": amount},
        )
        remember(conn, actor, "payment", key, data, doc_id)
        return doc_id


def create_expense(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    from .expenses import create

    return create(conn, actor, data, key)


def subledger_control_accounts(conn: sqlite3.Connection) -> set[str]:
    """Accounts whose balances must follow their domain allocation/event ledger."""
    return {
        str(row[0])
        for row in conn.execute(
            """SELECT inventory_account_id FROM inventory_items
            UNION SELECT id FROM accounts WHERE system_role IN
              ('inventory','receivable','payable','grni','customer_advance','supplier_advance',
               'commission_payable','employee_claims','expense_payable','provider_mock_suspense')
            UNION SELECT asset_account_id FROM asset_profiles
            UNION SELECT accumulated_account_id FROM asset_profiles
            UNION SELECT account_id FROM contact_control_accounts"""
        )
    }


def create_manual(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        # Only the isolated standalone adapter exposes this property. Legacy
        # and SQLite connections retain their existing domain implementation.
        if getattr(conn, "uses_standalone_manual_writer", False) is True:
            return conn.post_manual_standalone(actor, data, key)
        if result := replay(conn, actor, "manual", key, data):
            return result
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 50:
            raise ValidationError("Jurnal memerlukan 2–50 baris.")
        lines = [
            (
                str(item.get("account_id", "")),
                money(item.get("debit", "0"), positive=False),
                money(item.get("credit", "0"), positive=False),
                text(item.get("description", "Jurnal umum"), "Deskripsi", 300),
            )
            for item in raw_lines
        ]
        protected = subledger_control_accounts(conn)
        if any(item[0] in protected for item in lines):
            raise ValidationError(
                "Akun kontrol subledger harus diposting lewat modul asal agar saldo piutang/utang/uang muka/stok/aset/klaim/komisi tetap cocok."
            )
        total = sum(x[1] for x in lines)
        if not 1 <= total <= MAX_MINOR:
            raise ValidationError("Total jurnal di luar batas.")
        description = text(data.get("description", ""), "Keterangan", 500)
        doc_id = create_document(conn, actor, "manual", iso_date(data.get("date")), description, total)
        post(conn, doc_id, lines)
        audit(conn, actor["id"], "manual.posted", "document", doc_id, {"total_minor": total})
        remember(conn, actor, "manual", key, data, doc_id)
        return doc_id


def reverse_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := replay(conn, actor, "reverse", key, data):
            return result
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (data.get("document_id"),)).fetchone()
        if not doc or doc["status"] != "posted" or doc["kind"] not in {"invoice", "expense", "manual"}:
            raise ValidationError("Dokumen tidak dapat dibatalkan.")
        managed = conn.execute(
            """SELECT 1 FROM trade_documents WHERE ledger_document_id=?
          UNION ALL SELECT 1 FROM asset_events WHERE document_id=?
          UNION ALL SELECT 1 FROM asset_corrections WHERE document_id=?
          UNION ALL SELECT 1 FROM inventory_movements WHERE document_id=?
          UNION ALL SELECT 1 FROM inventory_operations WHERE journal_document_id=?
          UNION ALL SELECT 1 FROM period_closings WHERE closing_document_id=?
          UNION ALL SELECT 1 FROM period_reopenings WHERE document_id=?
          UNION ALL SELECT 1 FROM expense_claim_approvals WHERE document_id=?
          UNION ALL SELECT 1 FROM expense_claim_payments WHERE document_id=?
          UNION ALL SELECT 1 FROM expense_claim_reversals WHERE document_id=?
          UNION ALL SELECT 1 FROM commission_payments WHERE document_id=?
          UNION ALL SELECT 1 FROM commission_payment_reversals WHERE document_id=?
          UNION ALL SELECT 1 FROM provider_settlements WHERE ledger_document_id=?
          UNION ALL SELECT 1 FROM provider_settlement_reversals WHERE ledger_document_id=? LIMIT 1""",
            (doc["id"],) * 14,
        ).fetchone()
        matched = conn.execute(
            """SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON l.id=c.target_id
          JOIN journal_entries e ON e.id=l.entry_id WHERE c.target_kind='journal' AND e.document_id=? LIMIT 1""",
            (doc["id"],),
        ).fetchone()
        from . import banking

        cash_managed = conn.execute(
            "SELECT 1 FROM bank_operations WHERE document_id=? UNION ALL SELECT 1 FROM bank_cash_documents WHERE document_id=? LIMIT 1",
            (doc["id"], doc["id"]),
        ).fetchone()
        if managed or matched or (cash_managed and not banking._cash_reverse_authorized(conn, doc["id"])):
            raise ValidationError(
                "Gunakan alur pembalik modul asal; jurnal terkait kas/bank/stok/aset/perdagangan/rekonsiliasi tidak boleh dibalik sendiri."
            )
        if doc["kind"] == "invoice" and paid_amount(conn, doc["id"]):
            raise ValidationError("Tagihan dengan pembayaran belum dapat dibatalkan pada versi ini.")
        effective = iso_date(data.get("date"))
        if effective < doc["effective_date"]:
            raise ValidationError("Tanggal pembalik tidak boleh sebelum dokumen asal.")
        reason = text(data.get("reason", ""), "Alasan pembatalan", 500)
        original = conn.execute("SELECT * FROM journal_entries WHERE document_id=?", (doc["id"],)).fetchone()
        reversal = create_document(
            conn,
            actor,
            "reversal",
            effective,
            f"Pembalik {doc['number']}: {reason}",
            doc["total_minor"],
            doc["contact_id"],
        )
        lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (original["id"],)).fetchall()
        post(
            conn,
            reversal,
            [(line["account_id"], line["credit_minor"], line["debit_minor"], reason) for line in lines],
            original["id"],
        )
        conn.execute("UPDATE documents SET status='void',reversed_by=? WHERE id=?", (reversal, doc["id"]))
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'reversal',?)", (reversal, doc["id"], doc["total_minor"])
        )
        audit(
            conn,
            actor["id"],
            "document.reversed",
            "document",
            doc["id"],
            {"reversal_id": reversal, "reason": reason},
        )
        remember(conn, actor, "reverse", key, data, reversal)
        return reversal


def create_master(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    data: dict[str, Any],
    key: str,
    *,
    authorize_module: Callable[[str], None] | None = None,
) -> str:
    require_role(actor)
    if kind not in {"accounts", "contacts", "products"}:
        raise ValidationError("Jenis master tidak tersedia.")
    with transaction(conn):
        tracking = None
        if kind == "products":
            from .product_policy import tracking_decision

            tracking = tracking_decision(conn, data)
        if authorize_module:
            authorize_module("masters")
        if tracking and tracking["effective"]:
            # Base role alone cannot grant inventory access. HTTP callers bind
            # this callback to current company membership, never submitted flags.
            from .security import AccessDenied

            if authorize_module is None:
                raise AccessDenied("Pelacakan stok memerlukan pemeriksaan izin inventori perusahaan.")
            authorize_module("inventory")
        if result := replay(conn, actor, kind, key, data):
            return result
        record_id = uid()
        name = text(data.get("name", ""), "Nama")
        code = text(data.get("code", ""), "Kode", 40)
        if kind == "accounts":
            category = str(data.get("kind", ""))
            if category not in KINDS:
                raise ValidationError("Kategori akun tidak valid.")
            conn.execute(
                "INSERT INTO accounts(id,code,name,kind,created_at) VALUES(?,?,?,?,?)",
                (record_id, code, name, category, now()),
            )
        elif kind == "contacts":
            category = str(data.get("kind", ""))
            if category not in {"customer", "vendor", "other"}:
                raise ValidationError("Jenis kontak tidak valid.")
            email = text(data.get("email", ""), "Email", 254, False)
            address = text(data.get("address", ""), "Alamat", 500, False)
            conn.execute(
                "INSERT INTO contacts VALUES(?,?,?,?,?,?,?)",
                (record_id, code, name, category, email, address, now()),
            )
        else:
            from .product_policy import new_price_decision
            from .product_profiles import create_metadata

            metadata = create_metadata(conn, data)
            sale_price = money(data.get("price"), positive=False)
            price_decision = new_price_decision(conn, sale_price, metadata.get("purchase_price_minor"))
            revenue = account(conn, str(data.get("revenue_account_id", "")), "revenue")
            conn.execute(
                "INSERT INTO products VALUES(?,?,?,?,?,0,?,?)",
                (
                    record_id,
                    code,
                    name,
                    text(data.get("unit", ""), "Satuan", 30),
                    sale_price,
                    revenue["id"],
                    now(),
                ),
            )
        if kind == "products":
            from .product_policy import enforce

            enforce(conn, record_id, name)
            if metadata:
                from .configuration import _master_snapshot

                _master_snapshot(conn, actor, "products", record_id, metadata, True)
        payload: dict[str, Any] = {"name": name, "code": code}
        if kind == "products":
            payload["new_product_price_decision"] = price_decision
        if tracking:
            if tracking["effective"]:
                from .inventory import create_stock_item

                create_stock_item(conn, actor, {"product_id": record_id}, "master_stock_" + record_id)
                profile = conn.execute(
                    "SELECT inventory_account_id,cogs_account_id FROM inventory_items WHERE product_id=?",
                    (record_id,),
                ).fetchone()
                tracking = {**tracking, **dict(profile)}
            payload["tracking_decision"] = tracking
        audit(conn, actor["id"], f"{kind}.created", kind, record_id, payload)
        remember(conn, actor, kind, key, data, record_id)
        return record_id


def update_settings(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := replay(conn, actor, "settings", key, data):
            return result
        name = text(data.get("name", ""), "Nama entitas")
        lock = iso_date(data["lock_date"]) if data.get("lock_date") else None
        old = conn.execute("SELECT * FROM company WHERE id=1").fetchone()
        if old["lock_date"] and (not lock or lock < old["lock_date"]):
            raise ValidationError(
                "Tanggal kunci hanya dapat dimajukan lewat pengaturan ini. Gunakan pembukaan kembali pada Periode & pembukaan untuk tutup buku yang memenuhi syarat."
            )
        if lock and lock > date.today().isoformat():
            raise ValidationError("Tanggal kunci tidak boleh di masa depan.")
        conn.execute("UPDATE company SET name=?,lock_date=? WHERE id=1", (name, lock))
        version = uid()
        conn.execute(
            "INSERT INTO settings_versions VALUES(?,?,?,?)",
            (version, actor["id"], json.dumps({"name": name, "lock_date": lock}), now()),
        )
        audit(
            conn,
            actor["id"],
            "settings.updated",
            "company",
            "1",
            {"old_name": old["name"], "old_lock": old["lock_date"], "name": name, "lock_date": lock},
        )
        remember(conn, actor, "settings", key, data, version)
        return version


def trial_balance(conn: sqlite3.Connection, start: str, end: str) -> list[dict[str, Any]]:
    iso_date(start)
    iso_date(end)
    if start > end:
        raise ValidationError("Awal periode harus sebelum akhir periode.")
    rows = conn.execute(
        """WITH movements AS (
       SELECT l.*,e.effective_date FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id
       WHERE e.state='posted' AND e.effective_date<=?
       ) SELECT a.id,a.code,a.name,a.kind,
       COALESCE(SUM(CASE WHEN m.effective_date<? THEN m.debit_minor-m.credit_minor ELSE 0 END),0) opening,
       COALESCE(SUM(CASE WHEN m.effective_date>=? THEN m.debit_minor ELSE 0 END),0) debit,
       COALESCE(SUM(CASE WHEN m.effective_date>=? THEN m.credit_minor ELSE 0 END),0) credit
       FROM accounts a LEFT JOIN movements m ON m.account_id=a.id
       GROUP BY a.id ORDER BY a.code""",
        (end, start, start, start),
    ).fetchall()
    result = [dict(row) for row in rows]
    for row in result:
        row["closing"] = row["opening"] + row["debit"] - row["credit"]
    return result


def ledger(
    conn: sqlite3.Connection, account_id: str, start: str, end: str
) -> tuple[int, list[dict[str, Any]]]:
    iso_date(start)
    iso_date(end)
    account_for_reporting(conn, account_id)
    if start > end:
        raise ValidationError("Awal periode harus sebelum akhir periode.")
    opening = conn.execute(
        """SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l
           JOIN journal_entries e ON e.id=l.entry_id WHERE l.account_id=? AND e.state='posted' AND e.effective_date<?""",
        (account_id, start),
    ).fetchone()[0]
    rows = conn.execute(
        """SELECT l.*,e.effective_date,e.document_id,d.number FROM journal_lines l
           JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id
           WHERE l.account_id=? AND e.state='posted' AND e.effective_date BETWEEN ? AND ?
           ORDER BY e.effective_date,e.created_at,e.id,l.id""",
        (account_id, start, end),
    ).fetchall()
    balance = int(opening)
    result = []
    for row in rows:
        item = dict(row)
        balance += row["debit_minor"] - row["credit_minor"]
        item["balance"] = balance
        result.append(item)
    return int(opening), result
