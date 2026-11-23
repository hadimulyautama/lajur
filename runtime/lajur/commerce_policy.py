"""Selected commerce settings become immutable posting snapshots, not live lookups.

Fees mean settlement expenses. Commission is explicitly selected per sales invoice
and excludes tax/shipping. These are documented local policies, not an assertion of
source algorithm equivalence. All services receive one authorized company DB.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
import sqlite3
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import accounting as ac
from . import banking, inventory
from . import configuration as cfg
from .db import audit, now, transaction, uid
from .security import require_role


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _write(conn: sqlite3.Connection) -> None:
    if not conn.in_transaction:
        raise ac.ValidationError("Kebijakan posting harus berada dalam transaksi atomik.")


def _selected(conn: sqlite3.Connection, record_id: str, kind: str) -> dict[str, Any]:
    record = cfg.get_record(conn, record_id)
    if record["kind"] != kind or not record["active"]:
        raise ac.ValidationError("Definisi tidak aktif atau jenisnya tidak sesuai pada perusahaan ini.")
    return {
        "id": record["id"],
        "kind": kind,
        "code": record["code"],
        "name": record["name"],
        "revision": record["revision"],
        "attributes": record["attributes"],
    }


def _default_account(conn: sqlite3.Connection, role: str) -> str:
    _write(conn)
    definitions = {
        "commission_expense": ("6185", "Beban Komisi Penjualan", "expense"),
        "commission_payable": ("2350", "Utang Komisi Sales", "liability"),
    }
    code, name, kind = definitions[role]
    existing = conn.execute("SELECT * FROM accounts WHERE system_role=?", (role,)).fetchone()
    if existing:
        return ac.account(conn, existing["id"], kind)["id"]
    if conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
        code += "-COM"
    if conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
        raise ac.ValidationError("Kode akun komisi bentrok; atur akun secara eksplisit.")
    account_id = uid()
    conn.execute(
        "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
        (account_id, code, name, kind, role, now()),
    )
    return account_id


def line_snapshot(conn: sqlite3.Connection, line_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT snapshot_json FROM commerce_line_policies WHERE line_id=?", (line_id,)
    ).fetchone()
    return json.loads(row[0]) if row else {}


def document_snapshot(conn: sqlite3.Connection, document_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT snapshot_json FROM commerce_document_policies WHERE trade_document_id=?", (document_id,)
    ).fetchone()
    return json.loads(row[0]) if row else {}


def resolve_line_tax(
    conn: sqlite3.Connection, side: str, item: dict[str, Any], data: dict[str, Any], net_minor: int
) -> dict[str, Any] | None:
    """Only called after trade's idempotency replay. Never trust a client-supplied snapshot."""
    selected_id = str(item.get("tax_id") or "")
    inherited = None
    if data.get("source_id") and item.get("source_line_id"):
        source = conn.execute(
            "SELECT 1 FROM trade_lines WHERE id=? AND trade_document_id=?",
            (item["source_line_id"], data["source_id"]),
        ).fetchone()
        if source:
            inherited = line_snapshot(conn, str(item["source_line_id"])).get("tax")
    if inherited:
        if selected_id and selected_id != inherited["configuration"]["id"]:
            raise ac.ValidationError(
                "Konversi mempertahankan pajak sumber; buat dokumen baru untuk kebijakan berbeda."
            )
        snapshot = json.loads(json.dumps(inherited))
    elif selected_id:
        record = _selected(conn, selected_id, "tax")
        attrs = record["attributes"]
        if attrs["scope"] not in {"both", side}:
            raise ac.ValidationError("Lingkup pajak tidak sesuai dengan penjualan/pembelian.")
        expected = "liability" if side == "sale" else "asset"
        account_id = str(
            attrs.get("output_account_id" if side == "sale" else "input_account_id")
            or attrs.get("account_id")
            or ""
        )
        cfg.tax_account(conn, account_id, expected)
        if str(item.get("tax_rate") or "0") not in {"0", "0.0", "0.00"}:
            raw = str(item["tax_rate"])
            if not re.fullmatch(r"\d{1,3}(\.\d{1,4})?", raw) or Decimal(raw) != Decimal(attrs["rate"]):
                raise ac.ValidationError(
                    "Pilih pajak konfigurasi atau tarif manual yang sama, bukan dua tarif berbeda."
                )
        snapshot = {
            "configuration": record,
            "rate": attrs["rate"],
            "account_id": account_id,
            "side": side,
        }
    else:
        return None
    if snapshot["side"] != side:
        raise ac.ValidationError("Pajak sumber berasal dari sisi transaksi berbeda.")
    cfg.tax_account(conn, snapshot["account_id"], "liability" if side == "sale" else "asset")
    rate = Decimal(snapshot["rate"])
    snapshot["tax_minor"] = _round(Decimal(net_minor) * rate / 100)
    snapshot["basis_minor"] = net_minor
    snapshot["basis_points_display"] = _round(rate * 100)
    return snapshot


def save_line_snapshot(conn: sqlite3.Connection, line_id: str, snapshot: dict[str, Any]) -> None:
    _write(conn)
    if snapshot:
        conn.execute(
            "INSERT INTO commerce_line_policies VALUES(?,?,?)",
            (line_id, json.dumps(snapshot, sort_keys=True), now()),
        )


def save_document_snapshot(
    conn: sqlite3.Connection, trade_document_id: str, snapshot: dict[str, Any]
) -> None:
    _write(conn)
    if snapshot:
        conn.execute(
            "INSERT INTO commerce_document_policies VALUES(?,?,?)",
            (trade_document_id, json.dumps(snapshot, sort_keys=True), now()),
        )


def selected_fees(
    conn: sqlite3.Connection, fee_ids: Any, base_minor: int, default_account_id: str
) -> list[dict[str, Any]]:
    if not fee_ids:
        return []
    if (
        not isinstance(fee_ids, list)
        or not 1 <= len(fee_ids) <= 20
        or len(set(str(x) for x in fee_ids)) != len(fee_ids)
    ):
        raise ac.ValidationError("Pilih maksimal 20 biaya konfigurasi unik.")
    result = []
    for fee_id in fee_ids:
        record = _selected(conn, str(fee_id), "fee")
        attrs = record["attributes"]
        amount = (
            _round(Decimal(base_minor) * Decimal(attrs["value"]) / 100)
            if attrs["mode"] == "percentage"
            else ac.money(attrs["value"], positive=False)
        )
        account_id = str(attrs.get("account_id") or default_account_id)
        ac.account(conn, account_id, "expense")
        result.append(
            {
                "configuration": record,
                "amount_minor": amount,
                "base_minor": base_minor,
                "account_id": account_id,
            }
        )
    return result


def select_commission(conn: sqlite3.Connection, side: str, data: dict[str, Any]) -> dict[str, Any] | None:
    selected_id = str(data.get("commission_id") or "")
    inherited = None
    if data.get("source_id"):
        inherited = document_snapshot(conn, str(data["source_id"])).get("commission_selection")
    if inherited:
        if selected_id and selected_id != inherited["configuration"]["id"]:
            raise ac.ValidationError("Konversi mempertahankan kebijakan komisi sumber.")
        result = json.loads(json.dumps(inherited))
    elif selected_id:
        record = _selected(conn, selected_id, "commission")
        beneficiary_id = str(data.get("sales_contact_id") or "")
        cfg.assert_master_active(conn, "contacts", beneficiary_id)
        beneficiary = conn.execute("SELECT * FROM contacts WHERE id=?", (beneficiary_id,)).fetchone()
        expense_id = str(
            record["attributes"].get("account_id") or _default_account(conn, "commission_expense")
        )
        result = {
            "configuration": record,
            "beneficiary_contact_id": beneficiary_id,
            "beneficiary_name": beneficiary["name"],
            "expense_account_id": expense_id,
            "liability_account_id": _default_account(conn, "commission_payable"),
        }
    else:
        if data.get("sales_contact_id"):
            cfg.assert_master_active(conn, "contacts", str(data["sales_contact_id"]))
        return None
    if side != "sale":
        raise ac.ValidationError("Komisi yang diimplementasikan berlaku untuk penjualan saja.")
    cfg.assert_master_active(conn, "contacts", result["beneficiary_contact_id"])
    ac.account(conn, result["expense_account_id"], "expense")
    ac.account(conn, result["liability_account_id"], "liability")
    return result


def accrue_commission(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    trade_id: str,
    ledger_id: str,
    selection: dict[str, Any] | None,
    lines: list[dict[str, Any]],
    journal: list[tuple[str, int, int, str]],
) -> str | None:
    _write(conn)
    if not selection:
        return None
    attrs = selection["configuration"]["attributes"]
    basis = sum(x["net_minor"] - (x["cost_minor"] if attrs["basis"] == "gross_profit" else 0) for x in lines)
    base = max(basis, 0)
    amount = (
        _round(Decimal(base) * Decimal(attrs["value"]) / 100)
        if attrs["mode"] == "percentage"
        else ac.money(attrs["value"], positive=False)
    )
    if amount > ac.MAX_MINOR:
        raise ac.ValidationError("Komisi melebihi batas aplikasi.")
    accrual_id = uid()
    snapshot = {
        **selection,
        "base_minor": base,
        "amount_minor": amount,
        "quantity_milli": sum(x["quantity_milli"] for x in lines),
        "local_policy": "net sales/gross profit excluding tax, shipping and settlement fees",
    }
    conn.execute(
        "INSERT INTO commission_accruals VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            accrual_id,
            trade_id,
            selection["configuration"]["id"],
            selection["beneficiary_contact_id"],
            base,
            amount,
            selection["expense_account_id"],
            selection["liability_account_id"],
            ledger_id,
            json.dumps(snapshot, sort_keys=True),
            actor["id"],
            now(),
        ),
    )
    if amount:
        journal.extend(
            [
                (selection["expense_account_id"], amount, 0, "Akrual komisi penjualan"),
                (selection["liability_account_id"], 0, amount, "Utang komisi sales"),
            ]
        )
    audit(
        conn,
        actor["id"],
        "commission.accrued",
        "commission",
        accrual_id,
        {
            "trade_document_id": trade_id,
            "amount_minor": amount,
            "base_minor": base,
            "configuration_revision": selection["configuration"]["revision"],
        },
    )
    return accrual_id


def adjust_commission_for_return(
    conn: sqlite3.Connection,
    source_invoice_id: str,
    return_id: str,
    ledger_id: str,
    effective: str,
    lines: list[dict[str, Any]],
    journal: list[tuple[str, int, int, str]],
) -> None:
    _write(conn)
    accrual = conn.execute(
        "SELECT * FROM commission_accruals WHERE trade_document_id=?", (source_invoice_id,)
    ).fetchone()
    if not accrual:
        return
    snapshot = json.loads(accrual["snapshot_json"])
    attrs = snapshot["configuration"]["attributes"]
    return_base = sum(
        x["net_minor"] - (x["cost_minor"] if attrs["basis"] == "gross_profit" else 0) for x in lines
    )
    original_base = accrual["base_minor"]
    if original_base == 0:
        original_base = snapshot["quantity_milli"]
        return_base = sum(x["quantity_milli"] for x in lines)
    previous = conn.execute(
        "SELECT COALESCE(SUM(a.base_minor),0),COALESCE(SUM(a.amount_minor),0) FROM commission_adjustments a JOIN trade_documents t ON t.id=a.return_trade_id WHERE a.accrual_id=? AND t.status='posted'",
        (accrual["id"],),
    ).fetchone()
    cumulative = min(max(previous[0] + return_base, 0), original_base)
    target = _round(Decimal(accrual["amount_minor"]) * cumulative / original_base) if original_base else 0
    amount = target - previous[1]
    # Returning an earlier negative-margin line can increase commission entitlement; store the signed basis,
    # but reductions never become negative expenses. Full return still exhausts exactly the original accrual.
    if amount < 0:
        amount = 0
    conn.execute(
        "INSERT INTO commission_adjustments VALUES(?,?,?,?,?,?,?,?)",
        (uid(), accrual["id"], return_id, amount, return_base, ledger_id, effective, now()),
    )
    if amount:
        journal.extend(
            [
                (accrual["liability_account_id"], amount, 0, "Pengurangan komisi retur"),
                (accrual["expense_account_id"], 0, amount, "Pembalik beban komisi retur"),
            ]
        )


def _trade_active(conn: sqlite3.Connection, row: sqlite3.Row, as_of: str | None) -> bool:
    if as_of and row["effective_date"] > as_of:
        return False
    if row["status"] == "posted":
        return True
    if as_of and row["status"] == "void" and row["reversed_by"]:
        reverse = conn.execute(
            "SELECT effective_date FROM trade_documents WHERE id=?", (row["reversed_by"],)
        ).fetchone()
        return bool(reverse and reverse[0] > as_of)
    return False


def commission_balance(conn: sqlite3.Connection, accrual_id: str, as_of: str | None = None) -> dict[str, Any]:
    if as_of:
        ac.iso_date(as_of)
    accrual = conn.execute(
        "SELECT a.*,t.effective_date,t.status,t.reversed_by,t.number,c.name beneficiary_name FROM commission_accruals a JOIN trade_documents t ON t.id=a.trade_document_id JOIN contacts c ON c.id=a.beneficiary_contact_id WHERE a.id=?",
        (accrual_id,),
    ).fetchone()
    if not accrual:
        raise ac.ValidationError("Akrual komisi tidak ditemukan pada perusahaan ini.")
    original = accrual["amount_minor"] if _trade_active(conn, accrual, as_of) else 0
    adjusted = 0
    for item in conn.execute(
        "SELECT a.amount_minor,t.effective_date,t.status,t.reversed_by FROM commission_adjustments a JOIN trade_documents t ON t.id=a.return_trade_id WHERE a.accrual_id=?",
        (accrual_id,),
    ):
        if _trade_active(conn, item, as_of):
            adjusted += item["amount_minor"]
    paid = 0
    for payment in conn.execute(
        "SELECT p.*,r.effective_date reversal_date FROM commission_payments p LEFT JOIN commission_payment_reversals r ON r.payment_id=p.id WHERE p.accrual_id=?",
        (accrual_id,),
    ):
        if (
            as_of
            and payment["effective_date"] > as_of
            or payment["reversal_date"]
            and (not as_of or payment["reversal_date"] <= as_of)
        ):
            continue
        paid += payment["amount_minor"] * (1 if payment["direction"] == "pay" else -1)
    return {
        **dict(accrual),
        "snapshot": json.loads(accrual["snapshot_json"]),
        "active_amount_minor": original,
        "adjusted_minor": adjusted,
        "paid_minor": paid,
        "outstanding_minor": original - adjusted - paid,
    }


def _last_event_date(conn: sqlite3.Connection, accrual_id: str) -> str:
    return str(
        conn.execute(
            """SELECT MAX(effective_date) FROM (
        SELECT t.effective_date FROM commission_accruals a JOIN trade_documents t ON t.id=a.trade_document_id WHERE a.id=?
        UNION ALL SELECT effective_date FROM commission_adjustments WHERE accrual_id=?
        UNION ALL SELECT effective_date FROM commission_payments WHERE accrual_id=?
        UNION ALL SELECT r.effective_date FROM commission_payment_reversals r JOIN commission_payments p ON p.id=r.payment_id WHERE p.accrual_id=?)""",
            (accrual_id,) * 4,
        ).fetchone()[0]
    )


def validate_trade_reversal(conn: sqlite3.Connection, trade_id: str, effective: str) -> None:
    accrual = conn.execute(
        "SELECT id FROM commission_accruals WHERE trade_document_id=?", (trade_id,)
    ).fetchone()
    adjustment = conn.execute(
        "SELECT accrual_id FROM commission_adjustments WHERE return_trade_id=?", (trade_id,)
    ).fetchone()
    if not accrual and not adjustment:
        return
    accrual_id = accrual[0] if accrual else adjustment[0]
    if (
        accrual
        and conn.execute(
            "SELECT 1 FROM commission_payments p LEFT JOIN commission_payment_reversals r ON r.payment_id=p.id WHERE p.accrual_id=? AND r.id IS NULL",
            (accrual_id,),
        ).fetchone()
    ):
        raise ac.ValidationError("Balikkan seluruh pembayaran/refund komisi terlebih dahulu.")
    if effective < _last_event_date(conn, accrual_id):
        raise ac.ValidationError("Pembalik tidak boleh mendahului histori komisi dan pembayarannya.")


def _settle(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str, direction: str
) -> str:
    require_role(actor)
    action = "commission." + direction
    with transaction(conn):
        if previous := ac.replay(conn, actor, action, key, data):
            return previous
        accrual_id = str(data.get("accrual_id", ""))
        state = commission_balance(conn, accrual_id)
        if state["status"] != "posted":
            raise ac.ValidationError("Tagihan sumber komisi tidak aktif.")
        effective = ac.iso_date(data.get("date"))
        if effective < _last_event_date(conn, accrual_id):
            raise ac.ValidationError(
                "Pembayaran komisi mundur sebelum peristiwa terakhir memerlukan restatement eksplisit."
            )
        amount = ac.money(data.get("amount"))
        available = state["outstanding_minor"] * (1 if direction == "pay" else -1)
        if amount > available:
            raise ac.ValidationError("Nominal melebihi komisi terutang/lebih bayar yang tersedia.")
        bank = str(data.get("bank_account_id") or ac.system_account(conn, "bank"))
        banking._bank(conn, bank)
        if bank == state["liability_account_id"]:
            raise ac.ValidationError("Akun bank tidak dapat sama dengan utang komisi.")
        description = ac.text(
            data.get("description")
            or ("Pembayaran komisi" if direction == "pay" else "Pemulihan lebih bayar komisi"),
            "Keterangan",
            500,
        )
        doc_id = ac.create_document(
            conn, actor, "manual", effective, description, amount, state["beneficiary_contact_id"]
        )
        lines = (
            [(state["liability_account_id"], amount, 0, description), (bank, 0, amount, description)]
            if direction == "pay"
            else [(bank, amount, 0, description), (state["liability_account_id"], 0, amount, description)]
        )
        ac.post(conn, doc_id, lines)
        payment_id = uid()
        conn.execute(
            "INSERT INTO commission_payments VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                payment_id,
                accrual_id,
                direction,
                effective,
                amount,
                bank,
                doc_id,
                description,
                actor["id"],
                now(),
            ),
        )
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'commission_settlement',?)",
            (doc_id, state["document_id"], amount),
        )
        audit(
            conn,
            actor["id"],
            action,
            "commission_payment",
            payment_id,
            {"accrual_id": accrual_id, "document_id": doc_id, "amount_minor": amount},
        )
        ac.remember(conn, actor, action, key, data, payment_id)
        return payment_id


def pay_commission(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    return _settle(conn, actor, data, key, "pay")


def refund_commission(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    return _settle(conn, actor, data, key, "refund")


def reverse_commission_payment(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "commission.payment.reverse", key, data):
            return previous
        payment = conn.execute(
            "SELECT * FROM commission_payments WHERE id=?", (data.get("payment_id"),)
        ).fetchone()
        if (
            not payment
            or conn.execute(
                "SELECT 1 FROM commission_payment_reversals WHERE payment_id=?", (payment["id"],)
            ).fetchone()
        ):
            raise ac.ValidationError("Pembayaran komisi aktif tidak ditemukan.")
        effective = ac.iso_date(data.get("date"))
        if effective < _last_event_date(conn, payment["accrual_id"]):
            raise ac.ValidationError("Tanggal pembalik mendahului histori komisi.")
        matched = conn.execute(
            "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON l.id=c.target_id JOIN journal_entries e ON e.id=l.entry_id WHERE c.target_kind='journal' AND e.document_id=?",
            (payment["document_id"],),
        ).fetchone()
        if matched:
            raise ac.ValidationError("Batalkan rekonsiliasi pembayaran lebih dulu.")
        reason = ac.text(data.get("reason", ""), "Alasan pembalik", 500)
        entry = conn.execute(
            "SELECT * FROM journal_entries WHERE document_id=? AND state='posted'", (payment["document_id"],)
        ).fetchone()
        lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (entry["id"],)).fetchall()
        doc_id = ac.create_document(conn, actor, "reversal", effective, reason, payment["amount_minor"], None)
        ac.post(
            conn,
            doc_id,
            [(x["account_id"], x["credit_minor"], x["debit_minor"], reason) for x in lines],
            entry["id"],
        )
        conn.execute(
            "UPDATE documents SET status='void',reversed_by=? WHERE id=?", (doc_id, payment["document_id"])
        )
        reversal_id = uid()
        conn.execute(
            "INSERT INTO commission_payment_reversals VALUES(?,?,?,?,?,?,?)",
            (reversal_id, payment["id"], doc_id, effective, reason, actor["id"], now()),
        )
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'reversal',?)",
            (doc_id, payment["document_id"], payment["amount_minor"]),
        )
        audit(
            conn,
            actor["id"],
            "commission.payment.reversed",
            "commission_payment",
            payment["id"],
            {"reversal_id": reversal_id, "document_id": doc_id, "reason": reason},
        )
        ac.remember(conn, actor, "commission.payment.reverse", key, data, reversal_id)
        return reversal_id


def list_commissions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        commission_balance(conn, x[0])
        for x in conn.execute("SELECT id FROM commission_accruals ORDER BY created_at DESC,id")
    ]


def choices(conn: sqlite3.Connection) -> dict[str, Any]:
    return {kind: cfg.list_records(conn, kind) for kind in ["tax", "fee", "commission", "variant"]} | {
        "sales_contacts": [
            dict(x)
            for x in conn.execute("SELECT id,name,kind FROM contacts ORDER BY name")
            if cfg.master_is_active(conn, "contacts", x["id"])
        ]
    }


def _stock_flag(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, (bool, str, int)):
        raise ac.ValidationError("Pilihan pelacakan stok tidak valid.")
    if value in {True, "true", "1"}:
        return True
    if value in {False, "false", "0"}:
        return False
    raise ac.ValidationError("Pilihan pelacakan stok tidak valid.")


def generate_variants(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "variants.generate", key, data):
            return previous
        parent_id = str(data.get("parent_product_id", ""))
        cfg.assert_master_active(conn, "products", parent_id)
        parent = conn.execute("SELECT * FROM products WHERE id=?", (parent_id,)).fetchone()
        if (
            inventory.is_bundle(conn, parent_id)
            or conn.execute(
                "SELECT 1 FROM product_variant_products WHERE product_id=?", (parent_id,)
            ).fetchone()
        ):
            raise ac.ValidationError("Induk varian harus produk reguler, bukan paket atau anak varian.")
        definition_ids = data.get("variant_ids")
        if (
            not isinstance(definition_ids, list)
            or not 1 <= len(definition_ids) <= 3
            or len(set(str(x) for x in definition_ids)) != len(definition_ids)
        ):
            raise ac.ValidationError("Pilih 1–3 definisi varian unik.")
        definitions = sorted(
            (_selected(conn, str(x), "variant") for x in definition_ids), key=lambda record: record["id"]
        )
        count = 1
        for definition in definitions:
            count *= len(definition["attributes"]["options"])
        if count > 200:
            raise ac.ValidationError("Satu generasi dibatasi 200 kombinasi; kurangi pilihan varian.")
        fingerprint = ac.canonical({"definitions": definitions})
        if conn.execute(
            "SELECT 1 FROM product_variant_groups WHERE parent_product_id=? AND fingerprint=?",
            (parent_id, fingerprint),
        ).fetchone():
            raise ac.ValidationError("Kombinasi versi definisi ini sudah digenerasikan.")
        prefix = ac.text(data.get("sku_prefix") or parent["sku"][:16], "Awalan SKU", 16)
        if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
            raise ac.ValidationError("Awalan SKU harus huruf/angka/_/-.")
        price = (
            ac.money(data["price"], positive=False)
            if data.get("price") is not None and data.get("price") != ""
            else parent["price_minor"]
        )
        stock = _stock_flag(data.get("stock"), inventory.is_stock(conn, parent_id))
        group_id = uid()
        conn.execute(
            "INSERT INTO product_variant_groups VALUES(?,?,?,?,?,?)",
            (group_id, parent_id, json.dumps(definitions, sort_keys=True), fingerprint, actor["id"], now()),
        )
        for selected_values in itertools.product(*(x["attributes"]["options"] for x in definitions)):
            option_snapshot = [
                {
                    "definition_id": definition["id"],
                    "revision": definition["revision"],
                    "name": definition["name"],
                    "value": value,
                }
                for definition, value in zip(definitions, selected_values, strict=True)
            ]
            identity = [
                {"id": d["id"], "value": value} for d, value in zip(definitions, selected_values, strict=True)
            ]
            combination_key = ac.canonical({"values": identity})
            existing = conn.execute(
                "SELECT product_id FROM product_variant_products WHERE parent_product_id=? AND combination_key=?",
                (parent_id, combination_key),
            ).fetchone()
            if existing:
                product_id = existing[0]
                if (
                    not cfg.master_is_active(conn, "products", product_id)
                    or inventory.is_stock(conn, product_id) != stock
                ):
                    raise ac.ValidationError(
                        "Varian lama diarsipkan atau jenis stok berbeda; buat induk/opsi baru tanpa mengubah histori."
                    )
            else:
                option_name = " / ".join(selected_values)
                token = (
                    re.sub(
                        r"[^A-Z0-9]+",
                        "-",
                        unicodedata.normalize("NFKD", "-".join(selected_values))
                        .encode("ascii", "ignore")
                        .decode()
                        .upper(),
                    ).strip("-")[:10]
                    or "OPT"
                )
                suffix = hashlib.sha256((parent_id + combination_key).encode()).hexdigest()[:12].upper()
                sku = prefix + "-" + token + "-" + suffix
                product_id = ac.create_master(
                    conn,
                    actor,
                    "products",
                    {
                        "code": sku,
                        "name": parent["name"][:120] + " / " + option_name[:70],
                        "unit": parent["unit"],
                        "price": f"{price // 100}.{price % 100:02}",
                        "revenue_account_id": parent["revenue_account_id"],
                        # The variant-specific choice/inheritance is applied
                        # below, independent of the generic new-product default.
                        "track_stock": False,
                    },
                    uid(),
                )
                conn.execute(
                    "INSERT INTO product_variant_products VALUES(?,?,?,?,?)",
                    (
                        product_id,
                        parent_id,
                        combination_key,
                        json.dumps(option_snapshot, sort_keys=True),
                        now(),
                    ),
                )
                if stock:
                    stock_data = {"product_id": product_id}
                    if inventory.is_stock(conn, parent_id):
                        stock_data.update(
                            {
                                "inventory_account_id": inventory.inventory_account(conn, parent_id),
                                "cogs_account_id": inventory.cost_account(conn, parent_id),
                            }
                        )
                    inventory.create_stock_item(conn, actor, stock_data, uid())
            conn.execute("INSERT INTO product_variant_members VALUES(?,?)", (group_id, product_id))
        audit(
            conn,
            actor["id"],
            "variants.generated",
            "variant_group",
            group_id,
            {
                "parent_product_id": parent_id,
                "combination_count": count,
                "stock": stock,
                "fingerprint": fingerprint,
            },
        )
        ac.remember(conn, actor, "variants.generate", key, data, group_id)
        return group_id


def get_variant_group(conn: sqlite3.Connection, group_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT g.*,p.name parent_name,p.sku parent_sku FROM product_variant_groups g JOIN products p ON p.id=g.parent_product_id WHERE g.id=?",
        (group_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Grup varian tidak ditemukan pada perusahaan ini.")
    return {
        **dict(row),
        "definitions": json.loads(row["definitions_json"]),
        "products": [
            dict(x)
            | {"options": json.loads(x["option_snapshot_json"]), "stock": inventory.is_stock(conn, x["id"])}
            for x in conn.execute(
                "SELECT p.*,v.option_snapshot_json FROM product_variant_members m JOIN product_variant_products v ON v.product_id=m.product_id JOIN products p ON p.id=v.product_id WHERE m.group_id=? ORDER BY p.sku",
                (group_id,),
            )
        ],
    }


def list_variant_groups(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        get_variant_group(conn, x[0])
        for x in conn.execute("SELECT id FROM product_variant_groups ORDER BY created_at DESC,id")
    ]
