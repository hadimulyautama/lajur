from __future__ import annotations

import os

import secrets
import sqlite3
from pathlib import Path

from .accounting import create_document, create_expense, create_invoice, create_payment, post
from .db import audit, now, transaction, uid
from .security import create_user

DEMO_EMAIL = "lihat@demo.local"
DEMO_PASSWORD = os.environ.get("LAJUR_SYNTHETIC_DEMO_PASSWORD", "")


def seed(conn: sqlite3.Connection, credentials_path: Path | None = None) -> bool:
    if conn.execute("SELECT 1 FROM company").fetchone():
        return False
    if not DEMO_PASSWORD:
        raise RuntimeError("Synthetic demo password must be supplied explicitly")
    owner_password = secrets.token_urlsafe(24)
    with transaction(conn):
        conn.execute(
            "INSERT INTO company VALUES(1,?,'IDR','AVERAGING',NULL,NULL,?)",
            ("Studio Contoh Nusantara", now()),
        )
        owner_id = create_user(conn, "pemilik@demo.local", "Pemilik Lokal", owner_password, "owner")
        create_user(conn, DEMO_EMAIL, "Peninjau Demo", DEMO_PASSWORD, "viewer")
        accounts = [
            ("1100", "Bank Operasional", "asset", "bank"),
            ("1200", "Piutang Usaha", "asset", "receivable"),
            ("1500", "Peralatan", "asset", None),
            ("1590", "Akumulasi Penyusutan", "asset", None),
            ("2100", "Utang Usaha", "liability", "payable"),
            ("3100", "Modal Pemilik", "equity", "capital"),
            ("4100", "Pendapatan Jasa", "revenue", "revenue"),
            ("6100", "Beban Operasional", "expense", "expense"),
            ("6200", "Beban Penyusutan", "expense", None),
        ]
        mapping = {}
        for code, name, kind, role in accounts:
            account_id = uid()
            mapping[role or code] = account_id
            conn.execute(
                "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
                (account_id, code, name, kind, role, now()),
            )
        for code, name, kind in [
            ("C-001", "PT Pelanggan Contoh", "customer"),
            ("V-001", "Rekan Operasional Contoh", "vendor"),
        ]:
            conn.execute(
                "INSERT INTO contacts VALUES(?,?,?,?,?,?,?)",
                (uid(), code, name, kind, "", "Alamat sintetis", now()),
            )
        conn.execute(
            "INSERT INTO products VALUES(?,?,?,?,?,0,?,?)",
            (uid(), "JS-001", "Jasa Konsultasi", "sesi", 125000000, mapping["revenue"], now()),
        )
        conn.execute(
            "INSERT INTO products VALUES(?,?,?,?,?,0,?,?)",
            (uid(), "JS-002", "Jasa Administrasi", "paket", 75000000, mapping["revenue"], now()),
        )
        actor = conn.execute("SELECT * FROM users WHERE id=?", (owner_id,)).fetchone()
        opening = create_document(
            conn, actor, "opening", "2020-12-31", "Modal awal sintetis — bukan saldo sumber", 1000000000
        )
        post(
            conn,
            opening,
            [
                (mapping["bank"], 1000000000, 0, "Modal sintetis"),
                (mapping["capital"], 0, 1000000000, "Modal sintetis"),
            ],
        )
        audit(
            conn, owner_id, "demo.initialized", "company", "1", {"synthetic": True, "source_imported": False}
        )
        customer = conn.execute("SELECT id FROM contacts WHERE kind='customer'").fetchone()[0]
        vendor = conn.execute("SELECT id FROM contacts WHERE kind='vendor'").fetchone()[0]
        product = conn.execute("SELECT id FROM products WHERE sku='JS-001'").fetchone()[0]
        invoice = create_invoice(
            conn,
            actor,
            {
                "date": "2026-10-01",
                "due_date": "2026-10-31",
                "contact_id": customer,
                "description": "Pendampingan pembukuan — contoh sintetis",
                "lines": [{"product_id": product, "quantity": "2", "price": "1250000"}],
            },
            "seed-invoice-00000001",
        )
        create_payment(
            conn,
            actor,
            {"invoice_id": invoice, "date": "2026-10-05", "amount": "1000000"},
            "seed-payment-00000001",
        )
        create_expense(
            conn,
            actor,
            {
                "date": "2026-10-07",
                "amount": "350000",
                "account_id": mapping["expense"],
                "contact_id": vendor,
                "description": "Perlengkapan operasional sintetis",
            },
            "seed-expense-00000001",
        )
    if credentials_path:
        credentials_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Generated once; never tracked or transmitted. Regenerate via CLI if this file is lost.
        with credentials_path.open("x") as handle:
            handle.write(
                f"Akun pemilik lokal, data sintetis saja\nEmail: pemilik@demo.local\nKata sandi: {owner_password}\n"
            )
        credentials_path.chmod(0o600)
    return True
