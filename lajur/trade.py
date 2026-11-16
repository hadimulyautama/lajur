"""Synthetic trade subledger with explicit delivery/invoice posting ownership.

Public services always enforce role + lock + idempotency within one SQLite write
transaction. Actual source replay or imported history is deliberately absent.
"""

from __future__ import annotations

import calendar
import json
import re
import sqlite3
from contextvars import ContextVar
from copy import deepcopy
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import accounting as ac
from . import banking, business_policy, commerce_policy, configuration, contact_controls, inventory
from .db import audit, now, transaction, uid
from .security import require_role

KINDS = {
    "quote": "Penawaran",
    "order": "Pemesanan",
    "delivery": "Pengiriman",
    "invoice": "Tagihan",
    "return": "Retur",
    "payment": "Pembayaran",
    "advance": "Uang muka",
    "memo": "Memo",
}
SIDES = {"sale": "Penjualan", "purchase": "Pembelian"}

# Only an in-process contract service may set this connection-bound context.
# HTTP payloads and ordinary trade callers cannot supply a tax override.
ContractTaxOverride = tuple[str, int, int, int, dict[str, Any] | None]
_contract_tax: ContextVar[tuple[sqlite3.Connection, tuple[ContractTaxOverride, ...]] | None] = ContextVar(
    "contract_tax", default=None
)


def _round(numerator: int, denominator: int = 1) -> int:
    return int((Decimal(numerator) / denominator).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _rate(value: Any) -> int:
    raw = str(value or "0")
    if not re.fullmatch(r"\d{1,3}(\.\d{1,2})?", raw) or not 0 <= Decimal(raw) <= 100:
        raise ac.ValidationError("Tarif pajak harus 0–100%, maksimal dua desimal.")
    return int(Decimal(raw) * 100)


def _account(conn: sqlite3.Connection, role: str, code: str, name: str, kind: str) -> str:
    existing = conn.execute("SELECT id,kind FROM accounts WHERE system_role=?", (role,)).fetchone()
    if existing:
        ac.account(conn, existing["id"], kind)
        return str(existing["id"])
    if conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
        code += "-TR"
    account_id = uid()
    conn.execute(
        "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
        (account_id, code, name, kind, role, now()),
    )
    return account_id


def _special(conn: sqlite3.Connection, role: str) -> str:
    config = {
        "grni": ("2150", "Barang Diterima Belum Ditagih", "liability"),
        "tax_output": ("2200", "Pajak Keluaran", "liability"),
        "tax_input": ("1250", "Pajak Masukan", "asset"),
        "withholding_receivable": ("1260", "Pajak Dipotong Pelanggan", "asset"),
        "withholding_payable": ("2250", "Pajak Potongan Terutang", "liability"),
        "sales_shipping": ("4200", "Pendapatan Pengiriman", "revenue"),
        "purchase_shipping": ("6150", "Beban Pengiriman Pembelian", "expense"),
        "bank_fee": ("6160", "Beban Administrasi Bank", "expense"),
        "sales_discount": ("6170", "Potongan Pelunasan Penjualan", "expense"),
        "purchase_discount": ("4250", "Potongan Pelunasan Pembelian", "revenue"),
        "purchase_variance": ("6180", "Selisih Nilai Retur Pembelian", "expense"),
        "customer_advance": ("2300", "Uang Muka Pelanggan", "liability"),
        "supplier_advance": ("1270", "Uang Muka Vendor", "asset"),
    }
    code, name, kind = config[role]
    return _account(conn, role, code, name, kind)


def _check_side(side: Any) -> str:
    if side not in SIDES:
        raise ac.ValidationError("Pilih sisi penjualan atau pembelian.")
    return str(side)


def _contact(conn: sqlite3.Connection, contact_id: Any, side: str) -> sqlite3.Row:
    contact = conn.execute("SELECT * FROM contacts WHERE id=?", (contact_id,)).fetchone()
    expected = "customer" if side == "sale" else "vendor"
    if not contact or contact["kind"] != expected:
        raise ac.ValidationError("Kontak tidak sesuai dengan sisi transaksi.")
    configuration.assert_master_active(conn, "contacts", contact["id"])
    return contact


def _settlement_bank(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    if "bank_account_id" in data and not data["bank_account_id"]:
        raise ac.ValidationError("Pilih rekening kas/bank untuk transaksi ini.")
    identity = str(data["bank_account_id"]) if "bank_account_id" in data else ac.system_account(conn, "bank")
    bank = banking._bank(conn, identity)
    configuration.assert_master_active(conn, "accounts", identity)
    if identity in ac.subledger_control_accounts(conn):
        raise ac.ValidationError("Akun kontrol tidak dapat dipakai sebagai rekening kas/bank.")
    registered = conn.execute(
        "SELECT bank_name FROM bank_accounts WHERE account_id=?", (identity,)
    ).fetchone()
    return {
        "id": identity,
        "code": bank["code"],
        "name": bank["name"],
        "bank_name": registered[0] if registered else "",
        "configuration_revision": configuration.get_master(conn, "accounts", identity)["revision"],
        "selection": "explicit" if "bank_account_id" in data else "system_default",
    }


def _number(conn: sqlite3.Connection, side: str, kind: str) -> str:
    prefix = {
        "quote": "QUO",
        "order": "ORD",
        "delivery": "DLV",
        "invoice": "BILL",
        "return": "RET",
        "payment": "SET",
        "advance": "ADV",
        "memo": "MEM",
    }[kind]
    default = f"{'S' if side == 'sale' else 'P'}-{prefix}"
    for _ in range(10000):
        number = configuration.next_document_number(conn, f"{side}_{kind}", default)
        if not conn.execute("SELECT 1 FROM trade_documents WHERE number=?", (number,)).fetchone():
            return number
    raise ac.ValidationError("Rentang penomoran berbenturan; periksa pengaturan penomoran.")


def _insert(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    side: str,
    kind: str,
    effective: str,
    contact_id: str,
    description: str,
    subtotal: int,
    tax: int,
    shipping: int,
    withholding: int,
    total: int,
    ledger_id: str | None,
    due: str | None = None,
    source_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    result = uid()
    conn.execute(
        """INSERT INTO trade_documents(id,side,kind,number,effective_date,due_date,contact_id,description,status,
      subtotal_minor,tax_minor,shipping_minor,withholding_minor,total_minor,ledger_document_id,source_id,created_by,created_at,metadata_json)
      VALUES(?,?,?,?,?,?,?,?,'draft',?,?,?,?,?,?,?,?,?,?)""",
        (
            result,
            side,
            kind,
            _number(conn, side, kind),
            effective,
            due,
            contact_id,
            description,
            subtotal,
            tax,
            shipping,
            withholding,
            total,
            ledger_id,
            source_id,
            actor["id"],
            now(),
            json.dumps(metadata or {}, ensure_ascii=False),
        ),
    )
    from .document_snapshots import _freeze_created

    _freeze_created(conn, "trade", result, contact_id)
    return result


def _lines(conn: sqlite3.Connection, side: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = data.get("lines")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise ac.ValidationError("Dokumen memerlukan 1–50 baris produk.")
    result = []
    for line_index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ac.ValidationError("Baris produk tidak valid.")
        product = conn.execute("SELECT * FROM products WHERE id=?", (item.get("product_id"),)).fetchone()
        if not product:
            raise ac.ValidationError("Produk tidak ditemukan.")
        configuration.assert_master_active(conn, "products", product["id"])
        from .product_availability import require as require_product_side

        require_product_side(conn, product["id"], side)
        quantity = inventory.parse_quantity(item.get("quantity"))
        price = ac.money(item.get("price"), positive=False)
        gross = _round(quantity * price, 1000)
        discount = ac.money(item.get("discount", "0"), positive=False)
        if discount > gross:
            raise ac.ValidationError("Diskon baris melebihi jumlah baris.")
        net = gross - discount
        tax_snapshot = commerce_policy.resolve_line_tax(conn, side, item, data, net)
        basis_points = (
            tax_snapshot["basis_points_display"] if tax_snapshot else _rate(item.get("tax_rate", "0"))
        )
        tax = tax_snapshot["tax_minor"] if tax_snapshot else _round(net * basis_points, 10000)
        if data.get("tax_inclusive"):
            inclusive_gross = net
            rate_scaled = int(Decimal(tax_snapshot["rate"]) * 10000) if tax_snapshot else basis_points * 100
            net = _round(inclusive_gross * 1000000, 1000000 + rate_scaled)
            tax = inclusive_gross - net
            if tax_snapshot:
                tax_snapshot.update(
                    {
                        "tax_minor": tax,
                        "basis_minor": net,
                        "price_includes_tax": True,
                        "inclusive_gross_minor": inclusive_gross,
                    }
                )
        contract_tax = _contract_tax.get()
        if contract_tax is not None:
            bound, overrides = contract_tax
            if len(raw) != len(overrides):
                raise ac.ValidationError("Jumlah rincian invoice tahap berubah.")
            selected, expected_net, expected_rate, exact_tax, frozen_tax = overrides[line_index]
            if (
                bound is not conn
                or side != "sale"
                or product["id"] != selected
                or net != expected_net
                or basis_points != expected_rate
                or data.get("tax_inclusive")
                or tax_snapshot
            ):
                raise ac.ValidationError("Basis invoice tahap berubah; muat ulang kontrak.")
            tax = exact_tax
            if frozen_tax:
                if frozen_tax["side"] != "sale":
                    raise ac.ValidationError("Pajak kontrak harus berasal dari penjualan.")
                configuration.tax_account(conn, frozen_tax["account_id"], "liability")
                tax_snapshot = deepcopy(frozen_tax)
                tax_snapshot.update(tax_minor=exact_tax, basis_minor=net, basis_points_display=expected_rate)
        from . import goods_invoice_policy

        goods_basis = goods_invoice_policy.line(
            conn, side, data, item, line_index, len(raw), product["id"], quantity, price
        )
        if goods_basis is not None:
            if contract_tax is not None:
                raise ac.ValidationError("Konteks invoice jasa dan barang tidak boleh digabung.")
            net, tax, basis_points = goods_basis.net_minor, goods_basis.tax_minor, goods_basis.rate
            discount = max(0, gross - net)
            tax_snapshot = goods_invoice_policy.tax_snapshot(goods_basis)
        tracked = inventory.is_stock(conn, product["id"])
        bundle = inventory.is_bundle(conn, product["id"])
        warehouse_id = item.get("warehouse_id") or data.get("warehouse_id") or None
        if (
            warehouse_id
            and not conn.execute(
                "SELECT 1 FROM inventory_warehouses WHERE id=? AND active=1", (warehouse_id,)
            ).fetchone()
        ):
            raise ac.ValidationError("Gudang aktif tidak ditemukan pada perusahaan ini.")
        if bundle and side == "purchase":
            raise ac.ValidationError(
                "Paket penjualan diterima melalui komponen barangnya, bukan sebagai persediaan induk paket."
            )
        if side == "sale":
            account_id = product["revenue_account_id"]
            ac.account(conn, account_id, "revenue")
        elif tracked:
            account_id = inventory.inventory_account(conn, product["id"])
        else:
            account_id = str(item.get("account_id") or ac.system_account(conn, "expense"))
            ac.account(conn, account_id, "expense")
        result.append(
            {
                "id": uid(),
                "product_id": product["id"],
                "description": ac.text(item.get("description") or product["name"], "Deskripsi", 300),
                "warehouse_id": warehouse_id,
                "account_id": account_id,
                "quantity_milli": quantity,
                "unit_price_minor": price,
                "discount_minor": discount,
                "tax_basis_points": basis_points,
                "net_minor": net,
                "tax_minor": tax,
                "total_minor": net + tax,
                "cost_minor": 0,
                "tracked": tracked,
                "bundle": bundle,
                "source_line_id": item.get("source_line_id"),
                "commerce_policy": ({"tax": tax_snapshot} if tax_snapshot else {})
                | (
                    {
                        "goods_allocation": {
                            "source_line_id": goods_basis.delivery_line_id,
                            "rounding_adjustment_minor": net - (gross - discount),
                        }
                    }
                    if goods_basis
                    else {}
                ),
                **({"_goods_cost_minor": goods_basis.cost_minor} if goods_basis else {}),
            }
        )
    return result


def _save_line(conn: sqlite3.Connection, trade_id: str, sequence: int, line: dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO trade_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            line["id"],
            trade_id,
            sequence,
            line["product_id"],
            line["description"],
            line["warehouse_id"],
            line["account_id"],
            line["quantity_milli"],
            line["unit_price_minor"],
            line["discount_minor"],
            line["tax_basis_points"],
            line["net_minor"],
            line["tax_minor"],
            line["total_minor"],
            line["cost_minor"],
        ),
    )
    commerce_policy.save_line_snapshot(conn, line["id"], line.get("commerce_policy") or {})
    if line.get("bundle_snapshot"):
        snapshot = line["bundle_snapshot"]
        conn.execute(
            "INSERT INTO trade_bundle_links VALUES(?,?,?,?)",
            (line["id"], snapshot["issue_id"], snapshot["bundle_version_id"], snapshot.get("return_id")),
        )


def _bundle_snapshot(conn: sqlite3.Connection, line_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM trade_bundle_links WHERE line_id=?", (line_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    issue = conn.execute(
        "SELECT quantity_milli,total_cost_minor,effective_date FROM inventory_bundle_issues WHERE id=?",
        (row["issue_id"],),
    ).fetchone()
    result["source_quantity_milli"] = issue["quantity_milli"]
    result["source_cost_minor"] = issue["total_cost_minor"]
    result["source_date"] = issue["effective_date"]
    result["allocation_scope"] = "return" if row["return_id"] else "original_issue"
    if row["return_id"]:
        rows = conn.execute(
            "SELECT l.*,p.name product_name,p.sku FROM inventory_bundle_return_lines l JOIN products p ON p.id=l.product_id WHERE l.return_id=? ORDER BY l.product_id",
            (row["return_id"],),
        )
    else:
        rows = conn.execute(
            "SELECT l.*,p.name product_name,p.sku FROM inventory_bundle_issue_lines l JOIN products p ON p.id=l.product_id WHERE l.issue_id=? ORDER BY l.product_id",
            (row["issue_id"],),
        )
    result["allocations"] = [dict(item) for item in rows]
    return result


def _signed(
    lines: list[tuple[str, int, int, str]], account_id: str, signed_debit: int, description: str
) -> None:
    if signed_debit:
        lines.append((account_id, max(signed_debit, 0), max(-signed_debit, 0), description))


def _consumed(conn: sqlite3.Connection, line_id: str, relation: str = "conversion") -> int:
    return int(
        conn.execute(
            """SELECT COALESCE(SUM(l.quantity_milli),0) FROM trade_line_links l
       JOIN trade_lines t ON t.id=l.target_line_id JOIN trade_documents d ON d.id=t.trade_document_id
       WHERE l.source_line_id=? AND l.relation=? AND d.status NOT IN ('void','cancelled','rejected')""",
            (line_id, relation),
        ).fetchone()[0]
    )


def create_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.create", key, data):
            return previous
        request = data
        side = _check_side(data.get("side"))
        kind = str(data.get("kind", "invoice"))
        if kind not in {"quote", "order", "delivery", "invoice"}:
            raise ac.ValidationError("Jenis dokumen perdagangan tidak tersedia.")
        data = business_policy.prepare_trade_data(conn, side, kind, data)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        metadata = {
            "business_policy": data["_business_policy"],
            "tax_inclusive": data["tax_inclusive"],
            "reference": ac.text(data.get("reference", ""), "Referensi", 200, False),
            "tag_ids": data.get("tag_ids") or [],
            "sales_person": ac.text(data.get("sales_person", ""), "Sales", 200, False),
            "custom_fields": configuration.validate_custom_fields(
                conn, kind if side == "sale" else "purchase", data.get("custom_fields") or {}
            ),
        }
        configuration.enforce_business_rules(conn, side, {**data, **metadata})
        if data.get("term_id"):
            due = configuration.term_due_date(conn, str(data["term_id"]), effective)
            metadata["term_id"] = str(data["term_id"])
        else:
            due = ac.iso_date(data["due_date"]) if data.get("due_date") else effective
        if due < effective:
            raise ac.ValidationError("Jatuh tempo tidak boleh sebelum tanggal transaksi.")
        if data.get("fee_ids"):
            raise ac.ValidationError(
                "Biaya konfigurasi dipilih pada pembayaran, bukan surcharge tagihan; gunakan ongkos kirim/produk biaya eksplisit."
            )
        commission_selection = commerce_policy.select_commission(conn, side, data)
        if commission_selection:
            metadata["commission_id"] = commission_selection["configuration"]["id"]
            metadata["sales_contact_id"] = commission_selection["beneficiary_contact_id"]
            metadata["sales_person"] = metadata["sales_person"] or commission_selection["beneficiary_name"]
        contact = _contact(conn, data.get("contact_id"), side)
        control_selection = (
            contact_controls.selection(conn, contact["id"], side) if kind == "invoice" else None
        )
        if control_selection:
            metadata["contact_control"] = control_selection
        description = ac.text(data.get("description") or KINDS[kind], "Keterangan", 500)
        lines = _lines(conn, side, data)
        subtotal = sum(line["net_minor"] for line in lines)
        tax = sum(line["tax_minor"] for line in lines)
        shipping = ac.money(data.get("shipping", "0"), positive=False)
        withholding = ac.money(data.get("withholding", "0"), positive=False)
        total = subtotal + tax + shipping - withholding
        if not 1 <= total <= ac.MAX_MINOR:
            raise ac.ValidationError("Total dokumen harus positif dan tidak melebihi batas.")
        source = None
        source_id = data.get("source_id")
        if source_id == "":
            source_id = None
        if source_id:
            source = conn.execute("SELECT * FROM trade_documents WHERE id=?", (source_id,)).fetchone()
            if (
                not source
                or source["side"] != side
                or source["contact_id"] != contact["id"]
                or source["status"] in {"void", "cancelled", "rejected"}
            ):
                raise ac.ValidationError("Dokumen sumber tidak sesuai atau tidak aktif.")
            allowed = {
                "quote": {"order", "invoice"},
                "order": {"delivery", "invoice"},
                "delivery": {"invoice"},
            }
            if kind not in allowed.get(source["kind"], set()) or effective < source["effective_date"]:
                raise ac.ValidationError("Alur atau tanggal konversi tidak valid.")
            reserved: dict[str, int] = {}
            for line in lines:
                original = conn.execute(
                    "SELECT * FROM trade_lines WHERE id=? AND trade_document_id=?",
                    (line["source_line_id"], source_id),
                ).fetchone()
                if (
                    not original
                    or original["product_id"] != line["product_id"]
                    or line["quantity_milli"]
                    > original["quantity_milli"]
                    - _consumed(conn, original["id"])
                    - reserved.get(original["id"], 0)
                ):
                    raise ac.ValidationError("Kuantitas konversi melebihi sisa dokumen sumber.")
                reserved[original["id"]] = reserved.get(original["id"], 0) + line["quantity_milli"]
        stock_owned_by_delivery = bool(source and source["kind"] == "delivery")
        has_stock = any(line["tracked"] or line["bundle"] for line in lines)
        posting = kind == "invoice" or (kind == "delivery" and has_stock)
        ledger_id = (
            ac.create_document(
                conn,
                actor,
                "manual",
                effective,
                f"{SIDES[side]} · {KINDS[kind]} · {description}",
                total,
                contact["id"],
                due,
            )
            if posting
            else None
        )
        trade_id = _insert(
            conn,
            actor,
            side,
            kind,
            effective,
            contact["id"],
            description,
            subtotal,
            tax,
            shipping,
            withholding,
            total,
            ledger_id,
            due,
            source_id,
            metadata,
        )
        journal: list[tuple[str, int, int, str]] = []
        for sequence, line in enumerate(lines):
            if line["bundle"] and kind in {"invoice", "delivery"} and not stock_owned_by_delivery:
                if not line["warehouse_id"]:
                    raise ac.ValidationError("Paket dengan komposisi stok memerlukan gudang.")
                bundle = inventory.issue_bundle(
                    conn,
                    line["product_id"],
                    line["warehouse_id"],
                    line["quantity_milli"],
                    effective,
                    str(ledger_id),
                    line["id"],
                )
                line["bundle_snapshot"] = bundle
                line["cost_minor"] = bundle["total_cost_minor"]
                for component in bundle["allocations"]:
                    _signed(
                        journal,
                        component["cogs_account_id"],
                        component["cost_minor"],
                        "HPP komponen " + line["description"],
                    )
                    _signed(
                        journal,
                        component["inventory_account_id"],
                        -component["cost_minor"],
                        "Persediaan komponen " + line["description"],
                    )
            if line["tracked"] and kind in {"invoice", "delivery"} and not stock_owned_by_delivery:
                if not line["warehouse_id"]:
                    raise ac.ValidationError("Produk stok memerlukan gudang.")
                if side == "purchase":
                    inventory.receive_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        line["net_minor"],
                        effective,
                        str(ledger_id),
                        line["id"],
                    )
                    line["cost_minor"] = line["net_minor"]
                else:
                    line["cost_minor"] = inventory.issue_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        effective,
                        str(ledger_id),
                        line["id"],
                    )
            elif stock_owned_by_delivery and (line["tracked"] or line["bundle"]):
                original = conn.execute(
                    "SELECT * FROM trade_lines WHERE id=?", (line["source_line_id"],)
                ).fetchone()
                line["warehouse_id"] = original["warehouse_id"]
                used = _consumed(conn, original["id"])
                line["cost_minor"] = _round(
                    original["cost_minor"] * (used + line["quantity_milli"]), original["quantity_milli"]
                ) - _round(original["cost_minor"] * used, original["quantity_milli"])
                if "_goods_cost_minor" in line:
                    line["cost_minor"] = line["_goods_cost_minor"]
                if line["bundle"]:
                    line["bundle_snapshot"] = _bundle_snapshot(conn, original["id"])
            _save_line(conn, trade_id, sequence, line)
            if source:
                conn.execute(
                    "INSERT INTO trade_line_links VALUES(?,?,?,'conversion')",
                    (line["source_line_id"], line["id"], line["quantity_milli"]),
                )
            if kind == "invoice":
                if side == "sale":
                    _signed(journal, line["account_id"], -line["net_minor"], line["description"])
                elif stock_owned_by_delivery and line["tracked"]:
                    _signed(journal, _special(conn, "grni"), line["cost_minor"], line["description"])
                    _signed(
                        journal,
                        _special(conn, "purchase_variance"),
                        line["net_minor"] - line["cost_minor"],
                        "Selisih harga pengiriman/tagihan",
                    )
                else:
                    _signed(journal, line["account_id"], line["net_minor"], line["description"])
                tax_account = line.get("commerce_policy", {}).get("tax", {}).get("account_id") or _special(
                    conn, "tax_output" if side == "sale" else "tax_input"
                )
                configuration.tax_account(conn, tax_account, "liability" if side == "sale" else "asset")
                _signed(
                    journal,
                    tax_account,
                    -line["tax_minor"] if side == "sale" else line["tax_minor"],
                    "Pajak baris " + line["description"],
                )
            if line["tracked"] and kind in {"invoice", "delivery"} and not stock_owned_by_delivery:
                inv_account = inventory.inventory_account(conn, line["product_id"])
                if side == "sale":
                    _signed(
                        journal,
                        inventory.cost_account(conn, line["product_id"]),
                        line["cost_minor"],
                        "HPP " + line["description"],
                    )
                    _signed(journal, inv_account, -line["cost_minor"], "Persediaan " + line["description"])
                elif kind == "delivery":
                    _signed(journal, inv_account, line["net_minor"], line["description"])
                    _signed(journal, _special(conn, "grni"), -line["net_minor"], "Penerimaan belum ditagih")
        if kind == "invoice":
            if control_selection is None:
                raise ac.ValidationError("Snapshot akun kontrol tagihan belum tersedia.")
            if side == "sale":
                _signed(journal, control_selection["account_id"], total, description)
                _signed(journal, _special(conn, "sales_shipping"), -shipping, "Ongkos kirim")
                _signed(
                    journal, _special(conn, "withholding_receivable"), withholding, "Pajak dipotong pelanggan"
                )
            else:
                _signed(journal, control_selection["account_id"], -total, description)
                _signed(journal, _special(conn, "purchase_shipping"), shipping, "Ongkos kirim pembelian")
                _signed(journal, _special(conn, "withholding_payable"), -withholding, "Pajak potongan")
        accrual_id = None
        if kind == "invoice" and side == "sale":
            accrual_id = commerce_policy.accrue_commission(
                conn, actor, trade_id, str(ledger_id), commission_selection, lines, journal
            )
        commerce_policy.save_document_snapshot(
            conn,
            trade_id,
            {"commission_selection": commission_selection, "commission_accrual_id": accrual_id}
            if commission_selection
            else {},
        )
        if control_selection:
            contact_controls.save_entry(
                conn,
                trade_id,
                control_selection["account_id"],
                control_selection["role"],
                total if side == "sale" else -total,
                revision=control_selection["mapping_revision"],
            )
        if ledger_id and journal:
            ac.post(conn, ledger_id, journal)
        elif ledger_id:
            raise ac.ValidationError(
                "Pengiriman stok bernilai nol belum dapat diposting; gunakan penerimaan bernilai positif."
            )
        conn.execute(
            "UPDATE trade_documents SET status=? WHERE id=?",
            ("posted" if kind in {"invoice", "delivery"} else "open", trade_id),
        )
        if side == "purchase" and kind in {"invoice", "quote", "order"}:
            from .purchase_price_defaults import apply_new_document

            apply_new_document(conn, actor, trade_id)
        if side == "sale" and kind in {"invoice", "quote", "order"}:
            from .sale_price_defaults import apply_new_document as apply_sale_default

            apply_sale_default(conn, actor, trade_id)
        if side == "purchase" and kind == "order":
            from .budgets import check_order

            check_order(conn, trade_id, actor)
        audit(
            conn,
            actor["id"],
            f"trade.{side}.{kind}.created",
            "trade_document",
            trade_id,
            {"total_minor": total, "ledger_document_id": ledger_id, "source_id": source_id},
        )
        ac.remember(conn, actor, "trade.create", key, request, trade_id)
        return trade_id


def create_invoice(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    return create_document(conn, actor, {**data, "kind": "invoice"}, key)


def convert_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.convert", key, data):
            return previous
        original = get_document(conn, str(data.get("source_id", "")))
        requested = data.get("quantities")
        if requested is not None and (
            not isinstance(requested, dict) or set(requested) - {line["id"] for line in original["lines"]}
        ):
            raise ac.ValidationError("Pilihan kuantitas konversi tidak valid.")
        lines = []
        for line in original["lines"]:
            consumed = _consumed(conn, line["id"])
            remaining = line["quantity_milli"] - consumed
            if remaining <= 0:
                continue
            if requested is not None:
                raw_quantity = requested.get(line["id"], "0")
                if str(raw_quantity) in {"", "0", "0.0", "0.00", "0.000"}:
                    continue
                remaining = inventory.parse_quantity(raw_quantity)
            lines.append(
                {
                    "product_id": line["product_id"],
                    "quantity": _quantity(remaining),
                    "price": _money(line["unit_price_minor"]),
                    "discount": _money(
                        _round(line["discount_minor"] * (consumed + remaining), line["quantity_milli"])
                        - _round(line["discount_minor"] * consumed, line["quantity_milli"])
                    ),
                    "tax_rate": _money(line["tax_basis_points"]),
                    "warehouse_id": line["warehouse_id"],
                    "account_id": line["account_id"],
                    "source_line_id": line["id"],
                }
            )
        if not lines:
            raise ac.ValidationError("Seluruh kuantitas dokumen sumber sudah dikonversi.")
        source_weight = sum(line["net_minor"] + line["tax_minor"] for line in original["lines"])
        use_quantity_weight = source_weight == 0
        if use_quantity_weight:
            source_weight = sum(line["quantity_milli"] for line in original["lines"])
        selected_quantities = {
            line["source_line_id"]: inventory.parse_quantity(line["quantity"]) for line in lines
        }
        before_weight, after_weight = 0, 0
        for source_line in original["lines"]:
            consumed_qty = _consumed(conn, source_line["id"])
            added_qty = selected_quantities.get(source_line["id"], 0)
            weight = (
                source_line["quantity_milli"]
                if use_quantity_weight
                else source_line["net_minor"] + source_line["tax_minor"]
            )
            before_weight += _round(weight * consumed_qty, source_line["quantity_milli"])
            after_weight += _round(weight * (consumed_qty + added_qty), source_line["quantity_milli"])
        shipping = _round(original["shipping_minor"] * after_weight, source_weight) - _round(
            original["shipping_minor"] * before_weight, source_weight
        )
        withholding = _round(original["withholding_minor"] * after_weight, source_weight) - _round(
            original["withholding_minor"] * before_weight, source_weight
        )
        target_entity = str(data.get("target_kind")) if original["side"] == "sale" else "purchase"
        target_fields = {
            field["id"]
            for field in configuration.list_records(conn, "custom_field")
            if field["attributes"]["entity"] == target_entity
        }
        inherited_fields = {
            field_id: value
            for field_id, value in original["metadata"].get("custom_fields", {}).items()
            if field_id in target_fields
        }
        payload = {
            "side": original["side"],
            "kind": data.get("target_kind"),
            "source_id": original["id"],
            "date": data.get("date"),
            "due_date": data.get("due_date") or data.get("date"),
            "contact_id": original["contact_id"],
            "description": data.get("description") or original["description"],
            "lines": lines,
            "warehouse_id": data.get("warehouse_id"),
            "shipping": _money(shipping),
            "withholding": _money(withholding),
            "reference": original["metadata"].get("reference", ""),
            "tag_ids": original["metadata"].get("tag_ids", []),
            "sales_person": original["metadata"].get("sales_person", ""),
            "custom_fields": data.get("custom_fields", inherited_fields),
            "tax_inclusive": original["metadata"].get("tax_inclusive", False),
        }
        result = create_document(conn, actor, payload, uid())
        audit(conn, actor["id"], "trade.converted", "trade_document", original["id"], {"target_id": result})
        ac.remember(conn, actor, "trade.convert", key, data, result)
        return result


def _money(value: int) -> str:
    return f"{value // 100}.{value % 100:02}"


def _quantity(value: int) -> str:
    return f"{value // 1000}.{value % 1000:03}"


def _in_force(conn: sqlite3.Connection, document: sqlite3.Row, as_of: str | None) -> bool:
    if as_of and document["effective_date"] > as_of:
        return False
    if document["status"] == "posted":
        return True
    if document["status"] == "void" and as_of and document["reversed_by"]:
        reversal = conn.execute(
            "SELECT effective_date FROM trade_documents WHERE id=?", (document["reversed_by"],)
        ).fetchone()
        return bool(reversal and reversal["effective_date"] > as_of)
    return False


def open_amount(conn: sqlite3.Connection, invoice_id: str, as_of: str | None = None) -> int:
    """AR/AP at an effective date; future reversal never erases an earlier-period balance."""
    if as_of:
        ac.iso_date(as_of)
    invoice = conn.execute(
        "SELECT * FROM trade_documents WHERE id=? AND kind='invoice'", (invoice_id,)
    ).fetchone()
    if not invoice or not _in_force(conn, invoice, as_of):
        return 0
    payments = conn.execute(
        """SELECT p.*,a.amount_minor allocated_minor FROM trade_allocations a
       JOIN trade_documents p ON p.id=a.payment_id WHERE a.invoice_id=?""",
        (invoice_id,),
    ).fetchall()
    credits = conn.execute(
        "SELECT * FROM trade_documents WHERE source_id=? AND kind IN ('return','memo')",
        (invoice_id,),
    ).fetchall()
    refunds = conn.execute(
        "SELECT d.*,r.amount_minor refunded_minor FROM trade_refunds r JOIN trade_documents d ON d.id=r.refund_id WHERE r.invoice_id=?",
        (invoice_id,),
    ).fetchall()
    return int(
        invoice["total_minor"]
        - sum(p["allocated_minor"] for p in payments if _in_force(conn, p, as_of))
        - sum(p["total_minor"] for p in credits if _in_force(conn, p, as_of))
        + sum(p["refunded_minor"] for p in refunds if _in_force(conn, p, as_of))
    )


def _invoice_balance_envelope(
    conn: sqlite3.Connection, invoice: sqlite3.Row, effective: str
) -> tuple[int, int]:
    """Min/max open balance from a new persistent use through recorded dates.

    Match open_amount's allocation/credit/refund signs. Posted future entries
    reserve capacity; a void entry remains effective until its dated contra.
    Same-day effects are grouped, consistently with date-granular reports.
    The caller holds the existing company writer transaction and validates the
    active invoice and command date. No recorded journal or state is rewritten.
    """
    rows = conn.execute(
        """SELECT -a.amount_minor delta,d.effective_date,d.status,r.effective_date reversal_date
        FROM trade_allocations a JOIN trade_documents d ON d.id=a.payment_id
        LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE a.invoice_id=?
        UNION ALL
        SELECT -d.total_minor,d.effective_date,d.status,r.effective_date reversal_date
        FROM trade_documents d LEFT JOIN trade_documents r ON r.id=d.reversed_by
        WHERE d.source_id=? AND d.kind IN ('return','memo')
        UNION ALL
        SELECT a.amount_minor,d.effective_date,d.status,r.effective_date reversal_date
        FROM trade_refunds a JOIN trade_documents d ON d.id=a.refund_id
        LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE a.invoice_id=?""",
        (invoice["id"], invoice["id"], invoice["id"]),
    ).fetchall()
    events = {invoice["effective_date"]: int(invoice["total_minor"])}
    for row in rows:
        if row["status"] == "posted" or row["status"] == "void" and row["reversal_date"]:
            day = row["effective_date"]
            events[day] = events.get(day, 0) + row["delta"]
            if row["status"] == "void":
                day = row["reversal_date"]
                events[day] = events.get(day, 0) - row["delta"]
    balance = sum(delta for day, delta in events.items() if day <= effective)
    minimum = maximum = balance
    for day in sorted(day for day in events if day > effective):
        balance += events[day]
        minimum, maximum = min(minimum, balance), max(maximum, balance)
    return minimum, maximum


def create_payment(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.payment", key, data):
            return previous
        side = _check_side(data.get("side"))
        effective = ac.iso_date(data.get("date"))
        contact = _contact(conn, data.get("contact_id"), side)
        allocations = data.get("allocations", [])
        if not isinstance(allocations, list) or not 1 <= len(allocations) <= 50:
            raise ac.ValidationError("Pilih 1–50 tagihan untuk pembayaran.")
        seen = set()
        amounts = []
        for item in allocations:
            if not isinstance(item, dict):
                raise ac.ValidationError("Baris alokasi pembayaran tidak valid.")
            invoice_id = str(item.get("invoice_id", ""))
            invoice = conn.execute(
                "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted'",
                (invoice_id,),
            ).fetchone()
            if (
                not invoice
                or invoice["side"] != side
                or invoice["contact_id"] != contact["id"]
                or invoice_id in seen
            ):
                raise ac.ValidationError(
                    "Tagihan pembayaran harus aktif, unik dan milik kontak/sisi yang sama."
                )
            if effective < invoice["effective_date"]:
                raise ac.ValidationError("Pembayaran tidak boleh sebelum tanggal tagihan.")
            amount = ac.money(item.get("amount"))
            if amount > open_amount(conn, invoice_id):
                raise ac.ValidationError("Pembayaran melebihi sisa tagihan.")
            if amount > _invoice_balance_envelope(conn, invoice, effective)[0]:
                raise ac.ValidationError(
                    "Pembayaran melebihi sisa tagihan sepanjang histori dan transaksi mendatang."
                )
            amounts.append((invoice_id, amount))
            seen.add(invoice_id)
        settlement = sum(amount for _, amount in amounts)
        raw_fee = ac.money(data.get("fee", "0"), positive=False)
        fee_snapshots = commerce_policy.selected_fees(
            conn, data.get("fee_ids"), settlement, _special(conn, "bank_fee")
        )
        fee = raw_fee + sum(item["amount_minor"] for item in fee_snapshots)
        discount = ac.money(data.get("discount", "0"), positive=False)
        if discount >= settlement or settlement + fee > ac.MAX_MINOR:
            raise ac.ValidationError("Potongan atau total pembayaran tidak valid.")
        bank_amount = settlement - discount - fee if side == "sale" else settlement - discount + fee
        if bank_amount <= 0:
            raise ac.ValidationError("Nominal bank harus positif.")
        bank = _settlement_bank(conn, data)
        description = ac.text(data.get("description") or "Pelunasan gabungan", "Keterangan", 500)
        ledger_id = ac.create_document(
            conn, actor, "manual", effective, description, settlement, contact["id"]
        )
        payment_id = _insert(
            conn,
            actor,
            side,
            "payment",
            effective,
            contact["id"],
            description,
            settlement,
            0,
            0,
            0,
            settlement,
            ledger_id,
            metadata={
                "fee_minor": fee,
                "raw_fee_minor": raw_fee,
                "fee_snapshots": fee_snapshots,
                "discount_minor": discount,
                "bank_minor": bank_amount,
                "bank_account_id": bank["id"],
                "bank_account": bank,
            },
        )
        journal: list[tuple[str, int, int, str]] = []
        direction = 1 if side == "sale" else -1
        _signed(journal, bank["id"], direction * bank_amount, description)
        grouped_controls: dict[str, int] = {}
        for invoice_id, allocated in amounts:
            control_account = contact_controls.document_control(conn, invoice_id)
            grouped_controls[control_account] = grouped_controls.get(control_account, 0) + allocated
            contact_controls.save_entry(
                conn,
                payment_id,
                control_account,
                "receivable" if side == "sale" else "payable",
                -direction * allocated,
                invoice_id,
            )
        for control_account, allocated in grouped_controls.items():
            _signed(journal, control_account, -direction * allocated, description)
        _signed(journal, _special(conn, "bank_fee"), raw_fee, "Biaya administrasi")
        for fee_snapshot in fee_snapshots:
            _signed(
                journal,
                fee_snapshot["account_id"],
                fee_snapshot["amount_minor"],
                fee_snapshot["configuration"]["name"],
            )
        _signed(
            journal,
            _special(conn, "sales_discount" if side == "sale" else "purchase_discount"),
            direction * discount,
            "Potongan pelunasan",
        )
        ac.post(conn, ledger_id, journal)
        commerce_policy.save_document_snapshot(
            conn,
            payment_id,
            {"fee_snapshots": fee_snapshots, "raw_fee_minor": raw_fee} if fee_snapshots else {},
        )
        for invoice_id, amount in amounts:
            conn.execute(
                "INSERT INTO trade_allocations VALUES(?,?,?,?)", (uid(), payment_id, invoice_id, amount)
            )
            invoice = conn.execute(
                "SELECT ledger_document_id FROM trade_documents WHERE id=?", (invoice_id,)
            ).fetchone()
            conn.execute(
                "INSERT INTO document_links VALUES(?,?,'trade_payment',?)", (ledger_id, invoice[0], amount)
            )
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (payment_id,))
        audit(
            conn,
            actor["id"],
            "trade.payment.posted",
            "trade_document",
            payment_id,
            {"allocations": amounts, "bank_minor": bank_amount, "fee_minor": fee, "discount_minor": discount},
        )
        ac.remember(conn, actor, "trade.payment", key, data, payment_id)
        return payment_id


def create_return(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.return", key, data):
            return previous
        original = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted'",
            (data.get("invoice_id"),),
        ).fetchone()
        if not original:
            raise ac.ValidationError("Tagihan aktif untuk retur tidak ditemukan.")
        effective = ac.iso_date(data.get("date"))
        if effective < original["effective_date"]:
            raise ac.ValidationError("Tanggal retur tidak boleh sebelum tagihan.")
        reason = ac.text(data.get("reason"), "Alasan retur", 500)
        raw = data.get("lines")
        if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
            raise ac.ValidationError("Pilih 1–50 baris retur.")
        lines = []
        seen = set()
        for item in raw:
            source = conn.execute(
                "SELECT * FROM trade_lines WHERE id=? AND trade_document_id=?",
                (item.get("line_id"), original["id"]),
            ).fetchone()
            if not source or source["id"] in seen:
                raise ac.ValidationError("Baris retur harus unik dan berasal dari tagihan tersebut.")
            quantity = inventory.parse_quantity(item.get("quantity"))
            consumed = _consumed(conn, source["id"], "return")
            if quantity > source["quantity_milli"] - consumed:
                raise ac.ValidationError("Kuantitas retur melebihi sisa yang belum diretur.")

            # Cumulative allocation makes any split of the final quantity exhaust the exact source cents.
            def share(
                value: int,
                before: int = consumed,
                qty: int = quantity,
                original_qty: int = source["quantity_milli"],
            ) -> int:
                return _round(value * (before + qty), original_qty) - _round(value * before, original_qty)

            line = dict(source)
            line.update(
                {
                    "id": uid(),
                    "source_line_id": source["id"],
                    "quantity_milli": quantity,
                    "net_minor": share(source["net_minor"]),
                    "tax_minor": share(source["tax_minor"]),
                    "discount_minor": share(source["discount_minor"]),
                    "cost_minor": share(source["cost_minor"]),
                    "tracked": inventory.is_stock(conn, source["product_id"]),
                    "warehouse_id": data.get("warehouse_id") or source["warehouse_id"],
                    "bundle_snapshot": _bundle_snapshot(conn, source["id"]),
                }
            )
            line["total_minor"] = line["net_minor"] + line["tax_minor"]
            line["commerce_policy"] = commerce_policy.line_snapshot(conn, source["id"])
            if line["commerce_policy"].get("tax"):
                line["commerce_policy"]["tax"].update(
                    {"tax_minor": line["tax_minor"], "basis_minor": line["net_minor"]}
                )
            lines.append(line)
            seen.add(source["id"])
        subtotal, tax = sum(x["net_minor"] for x in lines), sum(x["tax_minor"] for x in lines)
        shipping = ac.money(data.get("shipping", "0"), positive=False)
        previous_returns = conn.execute(
            "SELECT COALESCE(SUM(shipping_minor),0),COALESCE(SUM(withholding_minor),0) FROM trade_documents WHERE source_id=? AND kind='return' AND status='posted'",
            (original["id"],),
        ).fetchone()
        if shipping > original["shipping_minor"] - previous_returns[0]:
            raise ac.ValidationError("Retur ongkos kirim melebihi ongkos kirim asal.")
        original_gross = original["subtotal_minor"] + original["tax_minor"] + original["shipping_minor"]
        prior_gross = conn.execute(
            "SELECT COALESCE(SUM(subtotal_minor+tax_minor+shipping_minor),0) FROM trade_documents WHERE source_id=? AND kind='return' AND status='posted'",
            (original["id"],),
        ).fetchone()[0]
        withholding = (
            _round(original["withholding_minor"] * (prior_gross + subtotal + tax + shipping), original_gross)
            - previous_returns[1]
        )
        total = subtotal + tax + shipping - withholding
        if total <= 0:
            raise ac.ValidationError("Retur harus bernilai positif.")
        ledger_id = ac.create_document(
            conn,
            actor,
            "manual",
            effective,
            f"Retur {original['number']}: {reason}",
            total,
            original["contact_id"],
        )
        result = _insert(
            conn,
            actor,
            original["side"],
            "return",
            effective,
            original["contact_id"],
            reason,
            subtotal,
            tax,
            shipping,
            withholding,
            total,
            ledger_id,
            source_id=original["id"],
        )
        journal: list[tuple[str, int, int, str]] = []
        for sequence, line in enumerate(lines):
            if line.get("bundle_snapshot"):
                snapshot = line["bundle_snapshot"]
                returned_bundle = inventory.return_bundle(
                    conn, snapshot["issue_id"], line["quantity_milli"], effective, ledger_id, line["id"]
                )
                line["cost_minor"] = returned_bundle["total_cost_minor"]
                line["bundle_snapshot"] = {**snapshot, "return_id": returned_bundle["return_id"]}
                for component in returned_bundle["allocations"]:
                    _signed(journal, component["inventory_account_id"], component["cost_minor"], reason)
                    _signed(journal, component["cogs_account_id"], -component["cost_minor"], reason)
            if line["tracked"]:
                if original["side"] == "sale":
                    inventory.receive_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        line["cost_minor"],
                        effective,
                        ledger_id,
                        line["id"],
                    )
                    _signed(
                        journal,
                        inventory.inventory_account(conn, line["product_id"]),
                        line["cost_minor"],
                        reason,
                    )
                    _signed(
                        journal, inventory.cost_account(conn, line["product_id"]), -line["cost_minor"], reason
                    )
                else:
                    line["cost_minor"] = inventory.issue_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        effective,
                        ledger_id,
                        line["id"],
                    )
                    _signed(
                        journal,
                        inventory.inventory_account(conn, line["product_id"]),
                        -line["cost_minor"],
                        reason,
                    )
                    _signed(
                        journal,
                        _special(conn, "purchase_variance"),
                        line["cost_minor"] - line["net_minor"],
                        "Selisih averaging retur",
                    )
            if original["side"] == "sale":
                _signed(journal, line["account_id"], line["net_minor"], reason)
            elif not line["tracked"]:
                _signed(journal, line["account_id"], -line["net_minor"], reason)
            _save_line(conn, result, sequence, line)
            tax_account = line.get("commerce_policy", {}).get("tax", {}).get("account_id") or _special(
                conn, "tax_output" if original["side"] == "sale" else "tax_input"
            )
            configuration.tax_account(
                conn, tax_account, "liability" if original["side"] == "sale" else "asset"
            )
            _signed(
                journal,
                tax_account,
                line["tax_minor"] if original["side"] == "sale" else -line["tax_minor"],
                "Pajak retur " + line["description"],
            )
            conn.execute(
                "INSERT INTO trade_line_links VALUES(?,?,?,'return')",
                (line["source_line_id"], line["id"], line["quantity_milli"]),
            )
        sign = 1 if original["side"] == "sale" else -1
        source_control = contact_controls.document_control(conn, original["id"])
        _signed(journal, source_control, -sign * total, reason)
        contact_controls.save_entry(
            conn,
            result,
            source_control,
            "receivable" if sign == 1 else "payable",
            -sign * total,
            original["id"],
        )
        _signed(
            journal,
            _special(conn, "sales_shipping" if sign == 1 else "purchase_shipping"),
            sign * shipping,
            reason,
        )
        _signed(
            journal,
            _special(conn, "withholding_receivable" if sign == 1 else "withholding_payable"),
            -sign * withholding,
            reason,
        )
        if original["side"] == "sale":
            commerce_policy.adjust_commission_for_return(
                conn, original["id"], result, ledger_id, effective, lines, journal
            )
        ac.post(conn, ledger_id, journal)
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'trade_return',?)",
            (ledger_id, original["ledger_document_id"], total),
        )
        audit(
            conn,
            actor["id"],
            "trade.return.posted",
            "trade_document",
            result,
            {"invoice_id": original["id"], "total_minor": total},
        )
        ac.remember(conn, actor, "trade.return", key, data, result)
        return result


def create_refund(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.refund", key, data):
            return previous
        invoice = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted'",
            (data.get("invoice_id"),),
        ).fetchone()
        if not invoice:
            raise ac.ValidationError("Tagihan aktif tidak ditemukan.")
        amount = ac.money(data.get("amount"))
        if amount > -open_amount(conn, invoice["id"]):
            raise ac.ValidationError("Pengembalian dana melebihi saldo kredit tagihan.")
        effective = ac.iso_date(data.get("date"))
        if amount > -open_amount(conn, invoice["id"], effective):
            raise ac.ValidationError("Saldo kredit belum tersedia pada tanggal refund tersebut.")
        if amount > -_invoice_balance_envelope(conn, invoice, effective)[1]:
            raise ac.ValidationError(
                "Refund melebihi saldo kredit sepanjang histori dan transaksi mendatang."
            )
        last = conn.execute(
            "SELECT MAX(effective_date) FROM trade_documents WHERE source_id=? AND status='posted'",
            (invoice["id"],),
        ).fetchone()[0]
        if effective < max(invoice["effective_date"], last or invoice["effective_date"]):
            raise ac.ValidationError("Refund tidak boleh sebelum transaksi kredit asal.")
        description = ac.text(
            data.get("description") or f"Pengembalian dana {invoice['number']}", "Keterangan", 500
        )
        bank = _settlement_bank(conn, data)
        ledger_id = ac.create_document(
            conn, actor, "manual", effective, description, amount, invoice["contact_id"]
        )
        result = _insert(
            conn,
            actor,
            invoice["side"],
            "payment",
            effective,
            invoice["contact_id"],
            description,
            amount,
            0,
            0,
            0,
            amount,
            ledger_id,
            source_id=invoice["id"],
            metadata={"refund": True, "bank_account_id": bank["id"], "bank_account": bank},
        )
        sign = 1 if invoice["side"] == "sale" else -1
        journal = [
            (
                contact_controls.document_control(conn, invoice["id"]),
                amount if sign == 1 else 0,
                amount if sign == -1 else 0,
                description,
            ),
            (
                bank["id"],
                amount if sign == -1 else 0,
                amount if sign == 1 else 0,
                description,
            ),
        ]
        contact_controls.save_entry(
            conn,
            result,
            contact_controls.document_control(conn, invoice["id"]),
            "receivable" if sign == 1 else "payable",
            sign * amount,
            invoice["id"],
        )
        ac.post(conn, ledger_id, journal)
        conn.execute("INSERT INTO trade_refunds VALUES(?,?,?,?)", (uid(), result, invoice["id"], amount))
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        audit(
            conn,
            actor["id"],
            "trade.refund.posted",
            "trade_document",
            result,
            {"invoice_id": invoice["id"], "amount_minor": amount},
        )
        ac.remember(conn, actor, "trade.refund", key, data, result)
        return result


def create_advance(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.advance", key, data):
            return previous
        side = _check_side(data.get("side"))
        effective = ac.iso_date(data.get("date"))
        contact = _contact(conn, data.get("contact_id"), side)
        amount = ac.money(data.get("amount"))
        bank = _settlement_bank(conn, data)
        description = ac.text(data.get("description") or "Uang muka", "Keterangan", 500)
        # Optional HTML selects submit an empty string. Store absence as NULL,
        # while preserving the submitted payload for idempotency comparison.
        source_id = data.get("source_id")
        if source_id == "":
            source_id = None
        if source_id:
            original = conn.execute(
                "SELECT * FROM trade_documents WHERE id=? AND kind='order'", (source_id,)
            ).fetchone()
            if (
                not original
                or original["side"] != side
                or original["contact_id"] != contact["id"]
                or original["status"] in {"cancelled", "rejected"}
                or effective < original["effective_date"]
            ):
                raise ac.ValidationError("Pemesanan sumber uang muka tidak sesuai.")
        ledger_id = ac.create_document(conn, actor, "manual", effective, description, amount, contact["id"])
        result = _insert(
            conn,
            actor,
            side,
            "advance",
            effective,
            contact["id"],
            description,
            amount,
            0,
            0,
            0,
            amount,
            ledger_id,
            source_id=source_id,
            metadata={"bank_account_id": bank["id"], "bank_account": bank},
        )
        sign = 1 if side == "sale" else -1
        journal: list[tuple[str, int, int, str]] = []
        _signed(journal, bank["id"], sign * amount, description)
        advance_role = "customer_advance" if side == "sale" else "supplier_advance"
        advance_control = _special(conn, advance_role)
        _signed(journal, advance_control, -sign * amount, description)
        contact_controls.save_entry(conn, result, advance_control, advance_role, -sign * amount)
        ac.post(conn, ledger_id, journal)
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        audit(conn, actor["id"], "trade.advance.posted", "trade_document", result, {"amount_minor": amount})
        ac.remember(conn, actor, "trade.advance", key, data, result)
        return result


def advance_refunded(conn: sqlite3.Connection, identity: str) -> int:
    return int(
        conn.execute(
            "SELECT COALESCE(SUM(r.amount_minor),0) FROM trade_advance_refunds r JOIN trade_documents d ON d.id=r.refund_id WHERE r.advance_id=? AND d.status='posted'",
            (identity,),
        ).fetchone()[0]
    )


def _advance_capacity(conn: sqlite3.Connection, advance: sqlite3.Row, effective: str) -> int:
    """Capacity for a new persistent use from its date through all recorded events.

    An active future application/refund already reserves funds. A void use still
    consumes funds until its dated contra takes effect. Checking only current
    status or only the new use's date misses one of these two constraints.
    """
    rows = conn.execute(
        """SELECT a.amount_minor,d.effective_date,d.status,r.effective_date reversal_date
        FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id
        LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE a.advance_id=?
        UNION ALL
        SELECT a.amount_minor,d.effective_date,d.status,r.effective_date reversal_date
        FROM trade_advance_refunds a JOIN trade_documents d ON d.id=a.refund_id
        LEFT JOIN trade_documents r ON r.id=d.reversed_by WHERE a.advance_id=?""",
        (advance["id"], advance["id"]),
    ).fetchall()
    events: dict[str, int] = {}
    for row in rows:
        if row["status"] == "posted" or row["status"] == "void" and row["reversal_date"]:
            date = row["effective_date"]
            events[date] = events.get(date, 0) + row["amount_minor"]
            if row["status"] == "void":
                date = row["reversal_date"]
                events[date] = events.get(date, 0) - row["amount_minor"]
    # Group same-day effects: a use and its same-day contra consume zero net
    # daily capacity, consistent with date-granular journal reporting.
    usage = sum(amount for date, amount in events.items() if date <= effective)
    peak = usage
    for date in sorted(date for date in events if date > effective):
        usage += events[date]
        peak = max(peak, usage)
    return int(advance["total_minor"]) - max(0, peak)


def refund_advance(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    if set(data) - {"advance_id", "date", "amount", "reason", "bank_account_id"}:
        raise ac.ValidationError("Field refund DP tidak didukung.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.advance_refund", key, data):
            return previous
        advance = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='advance' AND status='posted'",
            (data.get("advance_id"),),
        ).fetchone()
        if not advance:
            raise ac.ValidationError("DP aktif tidak ditemukan pada perusahaan ini.")
        used = conn.execute(
            "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
            (advance["id"],),
        ).fetchone()[0]
        amount = ac.money(data.get("amount"))
        effective = ac.iso_date(data.get("date"))
        latest = conn.execute(
            "SELECT MAX(effective_date) FROM trade_documents WHERE status='posted' AND (id=? OR source_id=? OR id IN (SELECT document_id FROM trade_advance_applications WHERE advance_id=?))",
            (advance["id"], advance["id"], advance["id"]),
        ).fetchone()[0]
        if (
            amount > advance["total_minor"] - used - advance_refunded(conn, advance["id"])
            or amount > _advance_capacity(conn, advance, effective)
            or effective < latest
        ):
            raise ac.ValidationError("Refund melebihi DP belum terpakai atau mendahului histori alokasinya.")
        reason = ac.text(data.get("reason"), "Alasan refund DP", 500)
        bank = _settlement_bank(conn, data)
        ledger = ac.create_document(conn, actor, "manual", effective, reason, amount, advance["contact_id"])
        identity = _insert(
            conn,
            actor,
            advance["side"],
            "memo",
            effective,
            advance["contact_id"],
            reason,
            amount,
            0,
            0,
            0,
            amount,
            ledger,
            source_id=advance["id"],
            metadata={"advance_refund": True, "bank_account_id": bank["id"], "bank_account": bank},
        )
        role = "customer_advance" if advance["side"] == "sale" else "supplier_advance"
        control = contact_controls.document_control(conn, advance["id"], role)
        sign = 1 if advance["side"] == "sale" else -1
        journal: list[tuple[str, int, int, str]] = []
        _signed(journal, control, sign * amount, reason)
        _signed(journal, bank["id"], -sign * amount, reason)
        contact_controls.save_entry(conn, identity, control, role, sign * amount, advance["id"])
        ac.post(conn, ledger, journal)
        conn.execute("INSERT INTO trade_advance_refunds VALUES(?,?,?)", (advance["id"], identity, amount))
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (identity,))
        audit(
            conn,
            actor["id"],
            "trade.advance.refunded",
            "trade_document",
            identity,
            {"advance_id": advance["id"], "amount_minor": amount},
        )
        ac.remember(conn, actor, "trade.advance_refund", key, data, identity)
        return identity


def apply_advance(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.apply_advance", key, data):
            return previous
        advance = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='advance' AND status='posted'",
            (data.get("advance_id"),),
        ).fetchone()
        invoice = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted'",
            (data.get("invoice_id"),),
        ).fetchone()
        if (
            not advance
            or not invoice
            or advance["side"] != invoice["side"]
            or advance["contact_id"] != invoice["contact_id"]
        ):
            raise ac.ValidationError("Uang muka dan tagihan harus aktif serta dari kontak/sisi yang sama.")
        from .progress_billing import validate_application

        validate_application(conn, advance["id"], invoice["id"])
        from .goods_guards import validate_application as validate_goods_application

        validate_goods_application(conn, advance["id"], invoice["id"])
        used = conn.execute(
            "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
            (advance["id"],),
        ).fetchone()[0]
        refunded = advance_refunded(conn, advance["id"])
        amount = ac.money(data.get("amount"))
        if amount > advance["total_minor"] - used - refunded or amount > open_amount(conn, invoice["id"]):
            raise ac.ValidationError("Alokasi melebihi sisa uang muka atau tagihan.")
        effective = ac.iso_date(data.get("date"))
        if effective < max(advance["effective_date"], invoice["effective_date"]):
            raise ac.ValidationError("Tanggal alokasi sebelum uang muka atau tagihan.")
        if amount > _advance_capacity(conn, advance, effective):
            raise ac.ValidationError(
                "Alokasi melebihi DP tersedia sepanjang histori dan transaksi mendatang."
            )
        if amount > _invoice_balance_envelope(conn, invoice, effective)[0]:
            raise ac.ValidationError(
                "Alokasi melebihi sisa tagihan sepanjang histori dan transaksi mendatang."
            )
        description = f"Alokasi {advance['number']} ke {invoice['number']}"
        ledger_id = ac.create_document(
            conn, actor, "manual", effective, description, amount, invoice["contact_id"]
        )
        result = _insert(
            conn,
            actor,
            invoice["side"],
            "memo",
            effective,
            invoice["contact_id"],
            description,
            amount,
            0,
            0,
            0,
            amount,
            ledger_id,
            source_id=invoice["id"],
            metadata={"advance_id": advance["id"]},
        )
        sign = 1 if invoice["side"] == "sale" else -1
        journal: list[tuple[str, int, int, str]] = []
        _signed(
            journal,
            contact_controls.document_control(
                conn, advance["id"], "customer_advance" if sign == 1 else "supplier_advance"
            ),
            sign * amount,
            description,
        )
        _signed(
            journal,
            contact_controls.document_control(conn, invoice["id"]),
            -sign * amount,
            description,
        )
        contact_controls.save_entry(
            conn,
            result,
            contact_controls.document_control(
                conn, advance["id"], "customer_advance" if sign == 1 else "supplier_advance"
            ),
            "customer_advance" if sign == 1 else "supplier_advance",
            sign * amount,
            advance["id"],
        )
        contact_controls.save_entry(
            conn,
            result,
            contact_controls.document_control(conn, invoice["id"]),
            "receivable" if sign == 1 else "payable",
            -sign * amount,
            invoice["id"],
        )
        ac.post(conn, ledger_id, journal)
        conn.execute(
            "INSERT INTO trade_advance_applications VALUES(?,?,?,?,?)",
            (uid(), advance["id"], invoice["id"], result, amount),
        )
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        audit(
            conn,
            actor["id"],
            "trade.advance.applied",
            "trade_document",
            result,
            {"advance_id": advance["id"], "invoice_id": invoice["id"], "amount_minor": amount},
        )
        ac.remember(conn, actor, "trade.apply_advance", key, data, result)
        return result


def create_memo(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.memo", key, data):
            return previous
        invoice = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND kind='invoice' AND status='posted'",
            (data.get("invoice_id"),),
        ).fetchone()
        if not invoice:
            raise ac.ValidationError("Tagihan aktif untuk memo tidak ditemukan.")
        amount = ac.money(data.get("amount"))
        if amount > open_amount(conn, invoice["id"]):
            raise ac.ValidationError("Memo melebihi sisa tagihan; retur barang menggunakan fungsi retur.")
        effective = ac.iso_date(data.get("date"))
        if effective < invoice["effective_date"]:
            raise ac.ValidationError("Memo tidak boleh sebelum tanggal tagihan.")
        description = ac.text(data.get("reason"), "Alasan memo", 500)
        ledger_id = ac.create_document(
            conn, actor, "manual", effective, description, amount, invoice["contact_id"]
        )
        result = _insert(
            conn,
            actor,
            invoice["side"],
            "memo",
            effective,
            invoice["contact_id"],
            description,
            amount,
            0,
            0,
            0,
            amount,
            ledger_id,
            source_id=invoice["id"],
            metadata={"memo_type": "credit" if invoice["side"] == "sale" else "debit"},
        )
        sign = 1 if invoice["side"] == "sale" else -1
        journal: list[tuple[str, int, int, str]] = []
        _signed(
            journal,
            _special(conn, "sales_discount" if sign == 1 else "purchase_discount"),
            sign * amount,
            description,
        )
        _signed(
            journal,
            contact_controls.document_control(conn, invoice["id"]),
            -sign * amount,
            description,
        )
        contact_controls.save_entry(
            conn,
            result,
            contact_controls.document_control(conn, invoice["id"]),
            "receivable" if sign == 1 else "payable",
            -sign * amount,
            invoice["id"],
        )
        ac.post(conn, ledger_id, journal)
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        audit(
            conn,
            actor["id"],
            "trade.memo.posted",
            "trade_document",
            result,
            {"invoice_id": invoice["id"], "amount_minor": amount},
        )
        ac.remember(conn, actor, "trade.memo", key, data, result)
        return result


def transition_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.transition", key, data):
            return previous
        document = get_document(conn, str(data.get("document_id", "")))
        target = str(data.get("status", ""))
        if (
            document["kind"] not in {"quote", "order"}
            or target not in {"accepted", "rejected", "cancelled"}
            or document["status"] not in {"open", "accepted"}
        ):
            raise ac.ValidationError("Perubahan status tidak tersedia untuk dokumen ini.")
        if document["kind"] == "order" and target in {"rejected", "cancelled"}:
            from .goods_guards import assert_order_unbound

            assert_order_unbound(conn, document["id"])
        ac.assert_open(conn, document["effective_date"])
        if any(_consumed(conn, line["id"]) for line in document["lines"]):
            raise ac.ValidationError("Dokumen yang sudah dikonversi tidak dapat diubah statusnya.")
        conn.execute("UPDATE trade_documents SET status=? WHERE id=?", (target, document["id"]))
        conn.execute(
            "INSERT INTO trade_revisions VALUES(?,?,?,?,?,?)",
            (
                uid(),
                document["id"],
                actor["id"],
                "status",
                json.dumps({"from": document["status"], "to": target}),
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "trade.status.changed",
            "trade_document",
            document["id"],
            {"from": document["status"], "to": target},
        )
        ac.remember(conn, actor, "trade.transition", key, data, document["id"])
        return str(document["id"])


def reverse_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.reverse", key, data):
            return previous
        original = get_document(conn, str(data.get("document_id", "")))
        from .progress_billing import validate_reversal

        validate_reversal(conn, original["id"], ac.iso_date(data.get("date")))
        from .goods_guards import validate_reversal as validate_goods_reversal

        validate_goods_reversal(conn, original["id"])
        if (
            original["status"] != "posted"
            or not original["ledger_document_id"]
            or original["metadata"].get("reversal")
        ):
            raise ac.ValidationError("Dokumen ini tidak memiliki posting aktif untuk dibalik.")
        if conn.execute(
            "SELECT 1 FROM trade_documents WHERE source_id=? AND status NOT IN ('void','cancelled','rejected')",
            (original["id"],),
        ).fetchone():
            raise ac.ValidationError("Balikkan dokumen turunan aktif terlebih dahulu.")
        if conn.execute(
            "SELECT 1 FROM trade_allocations a JOIN trade_documents p ON p.id=a.payment_id WHERE a.invoice_id=? AND p.status='posted'",
            (original["id"],),
        ).fetchone():
            raise ac.ValidationError("Balikkan pembayaran tagihan terlebih dahulu.")
        if conn.execute(
            "SELECT 1 FROM trade_advance_applications a JOIN trade_documents p ON p.id=a.document_id WHERE (a.advance_id=? OR a.invoice_id=?) AND p.status='posted'",
            (original["id"], original["id"]),
        ).fetchone():
            raise ac.ValidationError("Balikkan alokasi uang muka terlebih dahulu.")
        if conn.execute(
            "SELECT 1 FROM trade_lines l JOIN trade_line_links x ON x.source_line_id=l.id JOIN trade_lines t ON t.id=x.target_line_id JOIN trade_documents d ON d.id=t.trade_document_id WHERE l.trade_document_id=? AND d.status NOT IN ('void','cancelled','rejected')",
            (original["id"],),
        ).fetchone():
            raise ac.ValidationError("Balikkan dokumen konversi/retur terlebih dahulu.")
        effective = ac.iso_date(data.get("date"))
        if effective < original["effective_date"]:
            raise ac.ValidationError("Tanggal pembalik sebelum dokumen asal.")
        commerce_policy.validate_trade_reversal(conn, original["id"], effective)
        historical_dependants = conn.execute(
            """SELECT DISTINCT d.effective_date,r.effective_date reversal_date
            FROM trade_documents d LEFT JOIN trade_documents r ON r.id=d.reversed_by
            WHERE d.source_id=? OR d.id IN (SELECT payment_id FROM trade_allocations WHERE invoice_id=?)
            OR d.id IN (SELECT document_id FROM trade_advance_applications WHERE invoice_id=? OR advance_id=?)
            OR d.id IN (SELECT t.trade_document_id FROM trade_lines s JOIN trade_line_links x ON x.source_line_id=s.id
                       JOIN trade_lines t ON t.id=x.target_line_id WHERE s.trade_document_id=?)""",
            (original["id"], original["id"], original["id"], original["id"], original["id"]),
        ).fetchall()
        latest_history = max(
            [
                original["effective_date"],
                *[item["reversal_date"] or item["effective_date"] for item in historical_dependants],
            ]
        )
        if effective < latest_history:
            raise ac.ValidationError(
                "Tanggal pembalik tidak boleh mendahului histori dokumen turunan dan pembaliknya."
            )
        reason = ac.text(data.get("reason"), "Alasan pembalik", 500)
        ledger_id = ac.create_document(
            conn,
            actor,
            "reversal",
            effective,
            f"Pembalik {original['number']}: {reason}",
            original["total_minor"],
            original["contact_id"],
        )
        result = _insert(
            conn,
            actor,
            original["side"],
            "memo",
            effective,
            original["contact_id"],
            reason,
            original["subtotal_minor"],
            original["tax_minor"],
            original["shipping_minor"],
            original["withholding_minor"],
            original["total_minor"],
            ledger_id,
            source_id=original["id"],
            metadata={"reversal": True},
        )
        source = (
            conn.execute("SELECT kind FROM trade_documents WHERE id=?", (original["source_id"],)).fetchone()
            if original["source_id"]
            else None
        )
        movement = original["kind"] in {"invoice", "delivery", "return"} and not (
            original["kind"] == "invoice" and source and source["kind"] == "delivery"
        )
        if movement:
            for line in original["lines"]:
                snapshot = _bundle_snapshot(conn, line["id"])
                if snapshot:
                    if original["kind"] == "return":
                        inventory.reverse_bundle_return(
                            conn, snapshot["return_id"], effective, ledger_id, line["id"]
                        )
                    else:
                        inventory.return_bundle(
                            conn,
                            snapshot["issue_id"],
                            line["quantity_milli"],
                            effective,
                            ledger_id,
                            line["id"],
                        )
                    continue
                if not inventory.is_stock(conn, line["product_id"]):
                    continue
                was_out = (original["side"] == "sale") != (original["kind"] == "return")
                if was_out:
                    inventory.receive_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        line["cost_minor"],
                        effective,
                        ledger_id,
                        line["id"],
                    )
                else:
                    actual = inventory.issue_stock(
                        conn,
                        line["product_id"],
                        line["warehouse_id"],
                        line["quantity_milli"],
                        effective,
                        ledger_id,
                        line["id"],
                    )
                    if actual != line["cost_minor"]:
                        raise ac.ValidationError(
                            "Pembalik mengubah HPP averaging sesudah mutasi berikutnya; gunakan retur/penyesuaian dengan selisih eksplisit."
                        )
        entry = conn.execute(
            "SELECT id FROM journal_entries WHERE document_id=? AND state='posted'",
            (original["ledger_document_id"],),
        ).fetchone()
        lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (entry["id"],)).fetchall()
        ac.post(
            conn,
            ledger_id,
            [(line["account_id"], line["credit_minor"], line["debit_minor"], reason) for line in lines],
            entry["id"],
        )
        contact_controls.reverse_entries(conn, original["id"], result)
        conn.execute(
            "UPDATE documents SET status='void',reversed_by=? WHERE id=?",
            (ledger_id, original["ledger_document_id"]),
        )
        conn.execute("UPDATE trade_documents SET status='posted' WHERE id=?", (result,))
        conn.execute(
            "UPDATE trade_documents SET status='void',reversed_by=? WHERE id=?", (result, original["id"])
        )
        conn.execute(
            "INSERT INTO document_links VALUES(?,?,'trade_reversal',?)",
            (ledger_id, original["ledger_document_id"], original["total_minor"]),
        )
        audit(
            conn,
            actor["id"],
            "trade.reversed",
            "trade_document",
            original["id"],
            {"reversal_id": result, "reason": reason},
        )
        ac.remember(conn, actor, "trade.reverse", key, data, result)
        return result


def edit_document(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    """Correct by a replacement and explicit reversal, preserving every prior snapshot."""
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.edit", key, data):
            return previous
        original = get_document(conn, str(data.get("document_id", "")))
        if original["kind"] == "order":
            from .goods_guards import assert_order_unbound

            assert_order_unbound(conn, original["id"])
        if conn.execute("SELECT 1 FROM progress_issues WHERE invoice_id=?", (original["id"],)).fetchone():
            raise ac.ValidationError(
                "Invoice kontrak dikoreksi melalui pembalik dan pembatalan tahap; perubahan langsung akan memutus batas kontrak."
            )
        replacement = data.get("document")
        if not isinstance(replacement, dict):
            raise ac.ValidationError("Isi dokumen pengganti wajib diberikan.")
        if original["kind"] not in {"quote", "order", "delivery", "invoice"}:
            raise ac.ValidationError("Jenis dokumen ini dikoreksi melalui pembalik tersendiri.")
        reason = ac.text(data.get("reason"), "Alasan koreksi", 500)
        payload = {
            **deepcopy(replacement),
            "side": original["side"],
            "kind": original["kind"],
            "contact_id": replacement.get("contact_id") or original["contact_id"],
        }
        if original["status"] in {"open", "accepted"}:
            transition_document(conn, actor, {"document_id": original["id"], "status": "cancelled"}, uid())
        elif original["status"] == "posted":
            reverse_document(
                conn,
                actor,
                {
                    "document_id": original["id"],
                    "date": data.get("reversal_date") or payload.get("date"),
                    "reason": reason,
                },
                uid(),
            )
        else:
            raise ac.ValidationError("Dokumen yang sudah dibatalkan tidak dapat dikoreksi lagi.")
        if original["source_id"]:
            payload["source_id"] = original["source_id"]
            raw = payload.get("lines")
            if not isinstance(raw, list):
                raise ac.ValidationError("Baris pengganti tidak valid.")
            original_links = {
                line["product_id"]: conn.execute(
                    "SELECT source_line_id FROM trade_line_links WHERE target_line_id=? AND relation='conversion'",
                    (line["id"],),
                ).fetchone()
                for line in original["lines"]
            }
            for line in raw:
                provenance = original_links.get(line.get("product_id"))
                if provenance and not line.get("source_line_id"):
                    line["source_line_id"] = provenance["source_line_id"]
        result = create_document(conn, actor, payload, uid())
        snapshot = {"reason": reason, "replacement_id": result, "before": original}
        conn.execute(
            "INSERT INTO trade_revisions VALUES(?,?,?,?,?,?)",
            (
                uid(),
                original["id"],
                actor["id"],
                "replacement",
                json.dumps(snapshot, ensure_ascii=False),
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "trade.corrected",
            "trade_document",
            original["id"],
            {"replacement_id": result, "reason": reason},
        )
        audit(
            conn,
            actor["id"],
            "trade.replacement.created",
            "trade_document",
            result,
            {"original_id": original["id"], "reason": reason},
        )
        ac.remember(conn, actor, "trade.edit", key, data, result)
        return result


def _schedule_date(start: str, frequency: str, interval: int, sequence: int) -> str:
    anchor = date.fromisoformat(start)
    if frequency == "week":
        return (anchor + timedelta(weeks=interval * sequence)).isoformat()
    month_index = anchor.year * 12 + anchor.month - 1 + interval * sequence
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    return date(year, month, min(anchor.day, calendar.monthrange(year, month)[1])).isoformat()


def create_schedule(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    """Purchase recurring is observed; sales schedule eligibility is deliberately not inferred."""
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.schedule.create", key, data):
            return previous
        template = data.get("template")
        if (
            not isinstance(template, dict)
            or template.get("side") != "purchase"
            or template.get("kind", "invoice") != "invoice"
        ):
            raise ac.ValidationError(
                "Jadwal tersedia untuk tagihan pembelian; kelayakan jadwal penjualan belum terbukti."
            )
        _contact(conn, template.get("contact_id"), "purchase")
        _lines(conn, "purchase", template)
        frequency = str(data.get("frequency", ""))
        if frequency not in {"week", "month"}:
            raise ac.ValidationError("Frekuensi harus Minggu atau Bulan.")
        interval_raw = str(data.get("interval", "1"))
        count_raw = str(data.get("count", ""))
        if not re.fullmatch(r"\d{1,2}", interval_raw) or not 1 <= int(interval_raw) <= 52:
            raise ac.ValidationError("Interval harus 1–52.")
        if count_raw and (not re.fullmatch(r"\d{1,5}", count_raw) or not 1 <= int(count_raw) <= 10000):
            raise ac.ValidationError("Jumlah kejadian harus 1–10000 atau kosong.")
        start = ac.iso_date(data.get("start_date"))
        end = ac.iso_date(data["end_date"]) if data.get("end_date") else None
        if end and end < start:
            raise ac.ValidationError("Akhir jadwal tidak boleh sebelum awal.")
        ac.assert_open(conn, start)
        body = deepcopy(template)
        body["kind"] = "invoice"
        body.pop("source_id", None)
        if body.get("date") and body.get("due_date"):
            days = (
                date.fromisoformat(ac.iso_date(body["due_date"]))
                - date.fromisoformat(ac.iso_date(body["date"]))
            ).days
            if days < 0:
                raise ac.ValidationError("Jatuh tempo template sebelum tanggalnya.")
        else:
            days = 0
        body["schedule_due_days"] = days
        result = uid()
        conn.execute(
            "INSERT INTO trade_schedules VALUES(?,?,?,?,?,?,?,0,?,1,?,?,?)",
            (
                result,
                ac.text(data.get("name"), "Nama jadwal", 200),
                frequency,
                int(interval_raw),
                start,
                end,
                int(count_raw) if count_raw else None,
                start,
                json.dumps(body, ensure_ascii=False),
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "trade.schedule.created",
            "trade_schedule",
            result,
            {"frequency": frequency, "start_date": start},
        )
        ac.remember(conn, actor, "trade.schedule.create", key, data, result)
        return result


def run_schedule(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.schedule.run", key, data):
            return previous
        schedule = conn.execute(
            "SELECT * FROM trade_schedules WHERE id=?", (data.get("schedule_id"),)
        ).fetchone()
        if not schedule or not schedule["active"]:
            raise ac.ValidationError("Jadwal aktif tidak ditemukan.")
        as_of = ac.iso_date(data.get("as_of"))
        raw_limit = str(data.get("max_runs", "12"))
        if not re.fullmatch(r"\d{1,2}", raw_limit) or not 1 <= int(raw_limit) <= 24:
            raise ac.ValidationError("Batas satu eksekusi harus 1–24 kejadian.")
        completed, next_due = schedule["runs_completed"], schedule["next_due_date"]
        generated: list[str] = []
        while next_due <= as_of and len(generated) < int(raw_limit):
            if (
                schedule["end_date"]
                and next_due > schedule["end_date"]
                or schedule["maximum_runs"]
                and completed >= schedule["maximum_runs"]
            ):
                break
            body = json.loads(schedule["template_json"])
            due_days = int(body.pop("schedule_due_days"))
            body["date"] = next_due
            body["due_date"] = (date.fromisoformat(next_due) + timedelta(days=due_days)).isoformat()
            document_id = create_document(conn, actor, body, uid())
            conn.execute(
                "INSERT INTO trade_schedule_runs VALUES(?,?,?,?)",
                (schedule["id"], next_due, document_id, now()),
            )
            generated.append(document_id)
            completed += 1
            next_due = _schedule_date(
                schedule["start_date"], schedule["frequency"], schedule["interval_count"], completed
            )
        active = not (
            schedule["end_date"]
            and next_due > schedule["end_date"]
            or schedule["maximum_runs"]
            and completed >= schedule["maximum_runs"]
        )
        conn.execute(
            "UPDATE trade_schedules SET runs_completed=?,next_due_date=?,active=? WHERE id=?",
            (completed, next_due, int(active), schedule["id"]),
        )
        audit(
            conn,
            actor["id"],
            "trade.schedule.executed",
            "trade_schedule",
            schedule["id"],
            {"generated_ids": generated, "next_due_date": next_due},
        )
        ac.remember(conn, actor, "trade.schedule.run", key, data, schedule["id"])
        return str(schedule["id"])


def set_schedule_active(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "trade.schedule.active", key, data):
            return previous
        schedule = conn.execute(
            "SELECT * FROM trade_schedules WHERE id=?", (data.get("schedule_id"),)
        ).fetchone()
        if not schedule or str(data.get("active")) not in {"0", "1"}:
            raise ac.ValidationError("Jadwal atau status aktif tidak valid.")
        if str(data["active"]) == "1" and (
            schedule["maximum_runs"]
            and schedule["runs_completed"] >= schedule["maximum_runs"]
            or schedule["end_date"]
            and schedule["next_due_date"] > schedule["end_date"]
        ):
            raise ac.ValidationError("Jadwal telah selesai; buat jadwal baru untuk rentang berikutnya.")
        conn.execute(
            "UPDATE trade_schedules SET active=? WHERE id=?", (int(str(data["active"])), schedule["id"])
        )
        audit(
            conn,
            actor["id"],
            "trade.schedule.active",
            "trade_schedule",
            schedule["id"],
            {"active": str(data["active"]) == "1"},
        )
        ac.remember(conn, actor, "trade.schedule.active", key, data, schedule["id"])
        return str(schedule["id"])


def list_schedules(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute("SELECT * FROM trade_schedules ORDER BY next_due_date,id")]


def get_schedule(conn: sqlite3.Connection, schedule_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM trade_schedules WHERE id=?", (schedule_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Jadwal tidak ditemukan.")
    result = dict(row)
    result["template"] = json.loads(row["template_json"])
    result["runs"] = [
        dict(item)
        for item in conn.execute(
            "SELECT r.*,d.number FROM trade_schedule_runs r JOIN trade_documents d ON d.id=r.document_id WHERE r.schedule_id=? ORDER BY r.due_date",
            (schedule_id,),
        )
    ]
    return result


def list_documents(
    conn: sqlite3.Connection, side: str | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    if side and side not in SIDES or kind and kind not in KINDS:
        raise ac.ValidationError("Filter perdagangan tidak valid.")
    rows = conn.execute(
        """SELECT d.*,c.name contact_name FROM trade_documents d JOIN contacts c ON c.id=d.contact_id
      WHERE (? IS NULL OR d.side=?) AND (? IS NULL OR d.kind=?) ORDER BY d.effective_date DESC,d.created_at DESC,d.id DESC""",
        (side, side, kind, kind),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        if row["kind"] == "invoice":
            item["open_minor"] = open_amount(conn, row["id"])
        result.append(item)
    return result


def get_document(conn: sqlite3.Connection, document_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT d.*,c.name contact_name FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE d.id=?",
        (document_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Dokumen perdagangan tidak ditemukan.")
    result = dict(row)
    from .document_snapshots import identity_for

    result["identity_snapshot"] = identity_for(conn, "trade", document_id)
    result["contact_name"] = (result["identity_snapshot"]["contact"] or {}).get("name", "Internal")
    result["metadata"] = json.loads(row["metadata_json"])
    result["control_entries"] = contact_controls.entries(conn, document_id)
    result["commerce_policy"] = commerce_policy.document_snapshot(conn, document_id)
    result["lines"] = [
        dict(line)
        for line in conn.execute(
            "SELECT l.*,p.name product_name,p.sku FROM trade_lines l JOIN products p ON p.id=l.product_id WHERE trade_document_id=? ORDER BY sequence",
            (document_id,),
        )
    ]
    for line in result["lines"]:
        line["commerce_policy"] = commerce_policy.line_snapshot(conn, line["id"])
        line["converted_quantity_milli"] = _consumed(conn, line["id"])
        line["returned_quantity_milli"] = _consumed(conn, line["id"], "return")
        line["bundle_snapshot"] = _bundle_snapshot(conn, line["id"])
    result["allocations"] = [
        dict(x)
        for x in conn.execute(
            "SELECT a.*,d.number invoice_number FROM trade_allocations a JOIN trade_documents d ON d.id=a.invoice_id WHERE a.payment_id=?",
            (document_id,),
        )
    ]
    result["related"] = [
        dict(x)
        for x in conn.execute(
            "SELECT * FROM trade_documents WHERE source_id=? OR id=? OR id IN (SELECT payment_id FROM trade_allocations WHERE invoice_id=?) OR id IN (SELECT invoice_id FROM trade_allocations WHERE payment_id=?) ORDER BY effective_date,created_at",
            (document_id, row["source_id"], document_id, document_id),
        )
    ]
    result["open_minor"] = open_amount(conn, document_id) if row["kind"] == "invoice" else 0
    result["settlement_status"] = (
        "void"
        if row["status"] == "void"
        else "credit"
        if result["open_minor"] < 0
        else "paid"
        if row["kind"] == "invoice" and result["open_minor"] == 0
        else "partial"
        if row["kind"] == "invoice" and result["open_minor"] < row["total_minor"]
        else row["status"]
    )
    if row["kind"] in {"quote", "order", "delivery"} and result["lines"]:
        consumed = sum(line["converted_quantity_milli"] for line in result["lines"])
        quantity = sum(line["quantity_milli"] for line in result["lines"])
        result["fulfilment_status"] = (
            "complete" if consumed == quantity else "partial" if consumed else "open"
        )
    return result
