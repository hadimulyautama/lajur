"""Exact, immutable per-warehouse moving weighted average for synthetic operations.

Historical restatement before an already recorded movement is explicitly rejected.
The source UI indicates Averaging; equivalence with Kledo's backend is not claimed.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from math import gcd
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import require_role

MAX_QUANTITY = 999_999_999_999


def parse_quantity(value: Any, *, allow_zero: bool = False) -> int:
    if type(value) not in {str, int}:
        raise ac.ValidationError("Kuantitas harus teks desimal atau integer tepat, bukan float.")
    raw = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,3})?", raw):
        raise ac.ValidationError("Kuantitas harus angka desimal tanpa pemisah ribuan, maksimal 3 pecahan.")
    result = int(Decimal(raw) * 1000)
    if result < (0 if allow_zero else 1):
        raise ac.ValidationError("Kuantitas harus positif.")
    return result


def _integer(value: int, label: str, maximum: int, zero: bool = False) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < (0 if zero else 1) or value > maximum:
        raise ac.ValidationError(f"{label} di luar batas atau bukan integer presisi.")


def _write_transaction(conn: sqlite3.Connection) -> None:
    if not conn.in_transaction:
        raise ac.ValidationError("Mutasi stok wajib berada dalam transaksi database atomik.")


def is_stock(conn: sqlite3.Connection, product_id: str) -> bool:
    return (
        conn.execute("SELECT 1 FROM inventory_items WHERE product_id=?", (product_id,)).fetchone() is not None
    )


def _profile(conn: sqlite3.Connection, product_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM inventory_items WHERE product_id=?", (product_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Produk belum diaktifkan sebagai inventori.")
    return row


def inventory_account(conn: sqlite3.Connection, product_id: str) -> str:
    return str(_profile(conn, product_id)["inventory_account_id"])


def cost_account(conn: sqlite3.Connection, product_id: str) -> str:
    return str(_profile(conn, product_id)["cogs_account_id"])


def _prior_nonstock_activity(conn: sqlite3.Connection, product_id: str) -> bool:
    if conn.execute("SELECT 1 FROM document_lines WHERE product_id=?", (product_id,)).fetchone():
        return True
    if (
        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='trade_lines'").fetchone()
        and conn.execute("SELECT 1 FROM trade_lines WHERE product_id=?", (product_id,)).fetchone()
    ):
        return True
    return (
        conn.execute(
            """SELECT 1 FROM inventory_bundle_components c JOIN inventory_bundle_issue_versions v
        ON v.version_id=c.version_id WHERE c.product_id=?""",
            (product_id,),
        ).fetchone()
        is not None
    )


def _default_account(conn: sqlite3.Connection, role: str) -> str:
    definitions = {
        "inventory": ("1300", "Persediaan Barang", "asset"),
        "cogs": ("5100", "Harga Pokok Penjualan", "expense"),
        "stock_adjustment": ("6190", "Selisih Penyesuaian Persediaan", "expense"),
        "work_in_progress": ("1400", "Barang Dalam Proses", "asset"),
    }
    existing = conn.execute("SELECT * FROM accounts WHERE system_role=?", (role,)).fetchone()
    code, name, kind = definitions[role]
    if existing:
        return ac.account(conn, existing["id"], kind)["id"]
    conflict = conn.execute("SELECT id FROM accounts WHERE code=?", (code,)).fetchone()
    if conflict:
        # Never hijack an existing business account by code or name.
        code = f"{code}-SYS"
        if conn.execute("SELECT 1 FROM accounts WHERE code=?", (code,)).fetchone():
            raise ac.ValidationError("Kode akun sistem persediaan berbenturan; pilih mapping akun eksplisit.")
    account_id = uid()
    conn.execute(
        "INSERT INTO accounts(id,code,name,kind,system_role,created_at) VALUES(?,?,?,?,?,?)",
        (account_id, code, name, kind, role, now()),
    )
    return account_id


def _warehouse(conn: sqlite3.Connection, warehouse_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM inventory_warehouses WHERE id=? AND active=1", (warehouse_id,)
    ).fetchone()
    if not row:
        raise ac.ValidationError("Gudang aktif tidak ditemukan.")
    return row


def balance(conn: sqlite3.Connection, product_id: str, warehouse_id: str) -> dict[str, Any]:
    _profile(conn, product_id)
    _warehouse(conn, warehouse_id)
    row = conn.execute(
        "SELECT * FROM inventory_balances WHERE product_id=? AND warehouse_id=?", (product_id, warehouse_id)
    ).fetchone()
    return (
        dict(row)
        if row
        else {
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity_milli": 0,
            "value_minor": 0,
            "last_effective_date": None,
        }
    )


def _source(conn: sqlite3.Connection, source_id: str) -> tuple[str | None, str | None]:
    if conn.execute("SELECT 1 FROM documents WHERE id=? AND status='posted'", (source_id,)).fetchone():
        return source_id, None
    if conn.execute("SELECT 1 FROM inventory_operations WHERE id=?", (source_id,)).fetchone():
        return None, source_id
    raise ac.ValidationError("Sumber mutasi stok tidak tersedia.")


def _existing(
    conn: sqlite3.Connection,
    source_id: str,
    line_key: str,
    direction: str,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    effective_date: str,
    value_minor: int | None = None,
) -> sqlite3.Row | None:
    row = conn.execute(
        "SELECT * FROM inventory_movements WHERE (document_id=? OR operation_id=?) AND line_key=? AND direction=?",
        (source_id, source_id, line_key, direction),
    ).fetchone()
    if row and (
        row["product_id"] != product_id
        or row["warehouse_id"] != warehouse_id
        or row["quantity_milli"] != quantity_milli
        or row["effective_date"] != effective_date
        or (value_minor is not None and row["value_minor"] != value_minor)
    ):
        raise ac.ValidationError("Identitas baris mutasi stok telah dipakai dengan isi berbeda.")
    return row


def _prepare(
    conn: sqlite3.Connection,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    effective_date: str,
    source_id: str,
    line_key: str,
) -> tuple[dict[str, Any], str | None, str | None]:
    _write_transaction(conn)
    _integer(quantity_milli, "Kuantitas", MAX_QUANTITY)
    effective_date = ac.iso_date(effective_date)
    ac.assert_open(conn, effective_date)
    ac.text(line_key, "Identitas baris", 150)
    document_id, operation_id = _source(conn, source_id)
    source_date = conn.execute(
        "SELECT effective_date FROM documents WHERE id=? UNION ALL SELECT effective_date FROM inventory_operations WHERE id=?",
        (document_id, operation_id),
    ).fetchone()[0]
    if source_date != effective_date:
        raise ac.ValidationError("Tanggal mutasi wajib sama dengan tanggal dokumen sumber.")
    state = balance(conn, product_id, warehouse_id)
    if state["last_effective_date"] and effective_date < state["last_effective_date"]:
        raise ac.ValidationError(
            "Tanggal mutasi mendahului histori stok terbaru. Restatement Averaging historis belum tersedia; tanggal tidak boleh diam-diam diubah."
        )
    return state, document_id, operation_id


def _record(
    conn: sqlite3.Connection,
    state: dict[str, Any],
    direction: str,
    quantity_milli: int,
    value_minor: int,
    effective_date: str,
    document_id: str | None,
    operation_id: str | None,
    line_key: str,
) -> str:
    _integer(value_minor, "Nilai stok", ac.MAX_MINOR, True)
    sign = 1 if direction == "in" else -1
    quantity_after = state["quantity_milli"] + sign * quantity_milli
    value_after = state["value_minor"] + sign * value_minor
    _integer(quantity_after, "Saldo kuantitas", MAX_QUANTITY, True)
    _integer(value_after, "Saldo nilai stok", ac.MAX_MINOR, True)
    if quantity_after == 0 and value_after != 0:
        raise ac.ValidationError("Stok habis wajib menyisakan nilai nol.")
    movement_id = uid()
    conn.execute(
        """INSERT INTO inventory_movements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            movement_id,
            state["product_id"],
            state["warehouse_id"],
            document_id,
            operation_id,
            direction,
            quantity_milli,
            value_minor,
            quantity_after,
            value_after,
            effective_date,
            line_key,
            now(),
        ),
    )
    conn.execute(
        """INSERT INTO inventory_balances VALUES(?,?,?,?,?)
          ON CONFLICT(product_id,warehouse_id) DO UPDATE SET quantity_milli=excluded.quantity_milli,
          value_minor=excluded.value_minor,last_effective_date=excluded.last_effective_date""",
        (state["product_id"], state["warehouse_id"], quantity_after, value_after, effective_date),
    )
    return movement_id


def receive_stock(
    conn: sqlite3.Connection,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    value_minor: int,
    effective_date: str,
    document_id: str,
    line_key: str,
) -> str:
    _write_transaction(conn)
    _integer(quantity_milli, "Kuantitas", MAX_QUANTITY)
    _integer(value_minor, "Nilai stok", ac.MAX_MINOR, True)
    effective_date = ac.iso_date(effective_date)
    if previous := _existing(
        conn,
        document_id,
        line_key,
        "in",
        product_id,
        warehouse_id,
        quantity_milli,
        effective_date,
        value_minor,
    ):
        return str(previous["id"])
    state, source_doc, operation = _prepare(
        conn, product_id, warehouse_id, quantity_milli, effective_date, document_id, line_key
    )
    return _record(
        conn, state, "in", quantity_milli, value_minor, effective_date, source_doc, operation, line_key
    )


def _issue_value(state: dict[str, Any], quantity_milli: int) -> int:
    if quantity_milli > state["quantity_milli"]:
        raise ac.ValidationError("Stok gudang tidak mencukupi; stok negatif tidak diizinkan.")
    if quantity_milli == state["quantity_milli"]:
        return int(state["value_minor"])
    return int(
        (Decimal(state["value_minor"]) * quantity_milli / state["quantity_milli"]).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def issue_stock(
    conn: sqlite3.Connection,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    effective_date: str,
    document_id: str,
    line_key: str,
) -> int:
    _write_transaction(conn)
    _integer(quantity_milli, "Kuantitas", MAX_QUANTITY)
    effective_date = ac.iso_date(effective_date)
    if previous := _existing(
        conn, document_id, line_key, "out", product_id, warehouse_id, quantity_milli, effective_date
    ):
        return int(previous["value_minor"])
    state, source_doc, operation = _prepare(
        conn, product_id, warehouse_id, quantity_milli, effective_date, document_id, line_key
    )
    value = _issue_value(state, quantity_milli)
    _record(conn, state, "out", quantity_milli, value, effective_date, source_doc, operation, line_key)
    return value


def _operation(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    effective_date: str,
    description: str,
    journal_id: str | None = None,
    reversal_of: str | None = None,
) -> str:
    operation_id = uid()
    conn.execute(
        "INSERT INTO inventory_operations VALUES(?,?,?,?,?,'draft',?,?,?)",
        (operation_id, kind, effective_date, description, journal_id, reversal_of, actor["id"], now()),
    )
    return operation_id


def _complete(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    action: str,
    key: str,
    data: dict[str, Any],
    operation_id: str,
    journal_id: str | None = None,
) -> str:
    conn.execute(
        "UPDATE inventory_operations SET state='posted',journal_document_id=COALESCE(?,journal_document_id) WHERE id=?",
        (journal_id, operation_id),
    )
    audit(conn, actor["id"], action, "inventory_operation", operation_id, data)
    ac.remember(conn, actor, action, key, data, operation_id)
    return operation_id


def _warehouse_description(value: Any) -> str:
    if not isinstance(value, str):
        raise ac.ValidationError("Deskripsi gudang harus berupa teks.")
    return ac.text(value, "Deskripsi gudang", 2000, False)


def warehouse_description(conn: sqlite3.Connection, warehouse_id: str) -> str:
    row = conn.execute(
        "SELECT description FROM inventory_warehouse_descriptions WHERE warehouse_id=?", (warehouse_id,)
    ).fetchone()
    return row["description"] if row else ""


def create_warehouse(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.warehouse", key, data):
            return result
        description = _warehouse_description(data.get("description", ""))
        warehouse_id = uid()
        conn.execute(
            "INSERT INTO inventory_warehouses VALUES(?,?,?,?,1,?)",
            (
                warehouse_id,
                ac.text(data.get("code", ""), "Kode gudang", 40),
                ac.text(data.get("name", ""), "Nama gudang"),
                ac.text(data.get("address", ""), "Alamat", 500, False),
                now(),
            ),
        )
        conn.execute("INSERT INTO inventory_warehouse_descriptions VALUES(?,?)", (warehouse_id, description))
        audit(
            conn,
            actor["id"],
            "inventory.warehouse",
            "warehouse",
            warehouse_id,
            {**data, "description": description},
        )
        ac.remember(conn, actor, "inventory.warehouse", key, data, warehouse_id)
        return warehouse_id


def create_rack(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.rack", key, data):
            return result
        warehouse_id = str(data.get("warehouse_id", ""))
        _warehouse(conn, warehouse_id)
        description = data.get("description", "")
        if not isinstance(description, str):
            raise ac.ValidationError("Keterangan rak harus berupa teks.")
        description = ac.text(description, "Keterangan", 2000, False)
        rack_id = uid()
        conn.execute(
            "INSERT INTO inventory_racks VALUES(?,?,?,?,?)",
            (
                rack_id,
                warehouse_id,
                ac.text(data.get("code", ""), "Kode rak", 40),
                ac.text(data.get("name", ""), "Nama rak"),
                now(),
            ),
        )
        from . import master_workflows

        master_workflows._save(
            conn,
            actor,
            master_workflows.get_profile(conn, "rack", rack_id),
            {"active": True, "description": description},
        )
        audit(conn, actor["id"], "inventory.rack", "rack", rack_id, data)
        ac.remember(conn, actor, "inventory.rack", key, data, rack_id)
        return rack_id


def _validate_control_mapping(conn: sqlite3.Connection, inventory_id: str, cost_id: str) -> None:
    control = ac.account(conn, inventory_id, "asset")
    ac.account(conn, cost_id, "expense")
    if (
        control["system_role"] not in {None, "inventory"}
        or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (inventory_id,)).fetchone()
    ):
        raise ac.ValidationError(
            "Akun persediaan tidak boleh memakai rekening kas/bank atau kontrol subledger lain."
        )
    if conn.execute(
        "SELECT 1 FROM asset_profiles WHERE asset_account_id=? OR accumulated_account_id=?",
        (inventory_id, inventory_id),
    ).fetchone():
        raise ac.ValidationError("Akun persediaan tidak boleh memakai mapping aset tetap/akumulasi.")
    if not conn.execute(
        "SELECT 1 FROM inventory_items WHERE inventory_account_id=?", (inventory_id,)
    ).fetchone():
        balance = conn.execute(
            "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id WHERE e.state='posted' AND l.account_id=?",
            (inventory_id,),
        ).fetchone()[0]
        if balance:
            raise ac.ValidationError(
                "Akun persediaan sudah memiliki saldo tanpa subledger; gunakan akun kosong atau proses saldo stok yang direkonsiliasi."
            )


def create_stock_item(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.item", key, data):
            return result
        product_id = str(data.get("product_id", ""))
        from .configuration import assert_master_active

        assert_master_active(conn, "products", product_id)
        if not conn.execute("SELECT 1 FROM products WHERE id=?", (product_id,)).fetchone():
            raise ac.ValidationError("Produk tidak ditemukan.")
        if _prior_nonstock_activity(conn, product_id):
            raise ac.ValidationError(
                "Produk yang telah digunakan sebagai jasa/nonstok tidak boleh diam-diam diubah menjadi stok; buat produk inventori terpisah."
            )
        if is_bundle(conn, product_id):
            raise ac.ValidationError("Produk induk paket tidak boleh sekaligus menjadi inventori tersendiri.")
        inventory_id = str(data.get("inventory_account_id") or _default_account(conn, "inventory"))
        cost_id = str(data.get("cogs_account_id") or _default_account(conn, "cogs"))
        _validate_control_mapping(conn, inventory_id, cost_id)
        minimum = parse_quantity(data.get("minimum_quantity") or "0", allow_zero=True)
        conn.execute(
            "INSERT INTO inventory_items VALUES(?,?,?,?,?)",
            (product_id, inventory_id, cost_id, minimum, now()),
        )
        audit(conn, actor["id"], "inventory.item", "product", product_id, data)
        ac.remember(conn, actor, "inventory.item", key, data, product_id)
        return product_id


def adjust_stock(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.adjustment", key, data):
            return result
        from . import inventory_metadata

        metadata = inventory_metadata.prepare(conn, data)
        product_id, warehouse_id = str(data.get("product_id", "")), str(data.get("warehouse_id", ""))
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        quantity = parse_quantity(data.get("quantity"))
        direction = str(data.get("direction", ""))
        if direction not in {"in", "out"}:
            raise ac.ValidationError("Arah penyesuaian harus in atau out.")
        description = ac.text(data.get("description", ""), "Keterangan", 500)
        state = balance(conn, product_id, warehouse_id)
        amount = ac.money(data.get("value")) if direction == "in" else _issue_value(state, quantity)
        offset = str(data.get("offset_account_id") or _default_account(conn, "stock_adjustment"))
        ac.account(conn, offset)
        inventory_id = inventory_account(conn, product_id)
        if offset in ac.subledger_control_accounts(conn):
            raise ac.ValidationError(
                "Akun lawan penyesuaian tidak boleh memakai kontrol stok/piutang/utang/aset/klaim atau subledger lain."
            )
        journal_id = None
        if amount:
            journal_id = ac.create_document(conn, actor, "manual", effective, description, amount)
            journal = (
                [(inventory_id, amount, 0, description), (offset, 0, amount, description)]
                if direction == "in"
                else [(offset, amount, 0, description), (inventory_id, 0, amount, description)]
            )
            ac.post(conn, journal_id, journal)
        operation_id = _operation(conn, actor, "adjustment", effective, description, journal_id)
        if direction == "in":
            receive_stock(
                conn, product_id, warehouse_id, quantity, amount, effective, operation_id, "adjustment"
            )
        else:
            issue_stock(conn, product_id, warehouse_id, quantity, effective, operation_id, "adjustment")
        inventory_metadata.record(conn, operation_id, metadata)
        return _complete(conn, actor, "inventory.adjustment", key, data, operation_id)


def transfer_stock(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.transfer", key, data):
            return result
        product_id = str(data.get("product_id", ""))
        source, target = str(data.get("from_warehouse_id", "")), str(data.get("to_warehouse_id", ""))
        if source == target:
            raise ac.ValidationError("Gudang asal dan tujuan harus berbeda.")
        _warehouse(conn, source)
        _warehouse(conn, target)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        quantity = parse_quantity(data.get("quantity"))
        description = ac.text(data.get("description", "Transfer gudang"), "Keterangan", 500)
        operation_id = _operation(conn, actor, "transfer", effective, description)
        value = issue_stock(conn, product_id, source, quantity, effective, operation_id, "transfer")
        receive_stock(conn, product_id, target, quantity, value, effective, operation_id, "transfer")
        return _complete(conn, actor, "inventory.transfer", key, data, operation_id)


def reverse_operation(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    data: dict[str, Any],
    key: str,
    *,
    batch_id: str | None = None,
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.reversal", key, data):
            return result
        original_id = str(data.get("operation_id", ""))
        from .adjustment_batches import parent

        group = parent(conn, original_id)
        if (group is not None and group != batch_id) or (batch_id is not None and group != batch_id):
            raise ac.ValidationError("Mutasi ini bagian kelompok; gunakan koreksi seluruh kelompok.")
        original = conn.execute(
            "SELECT * FROM inventory_operations WHERE id=? AND state='posted'", (original_id,)
        ).fetchone()
        if not original or original["kind"] not in {
            "adjustment",
            "transfer",
            "manufacture",
            "conversion",
            "material_issue",
            "material_return",
        }:
            raise ac.ValidationError("Operasi stok tidak dapat dibalik.")
        if conn.execute("SELECT 1 FROM inventory_operations WHERE reversal_of=?", (original_id,)).fetchone():
            raise ac.ValidationError("Operasi stok sudah dibalik.")
        if (
            original["kind"] == "material_issue"
            and conn.execute(
                """SELECT 1 FROM inventory_material_returns r
            WHERE r.issue_operation_id=? AND NOT EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=r.operation_id)""",
                (original_id,),
            ).fetchone()
        ):
            raise ac.ValidationError(
                "Balikkan pengembalian material aktif sebelum membalik pengeluaran asal."
            )
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < original["effective_date"]:
            raise ac.ValidationError("Tanggal pembalik tidak boleh mendahului operasi asal.")
        reason = ac.text(data.get("reason", ""), "Alasan", 500)
        rows = conn.execute(
            "SELECT rowid,* FROM inventory_movements WHERE operation_id=? ORDER BY rowid DESC", (original_id,)
        ).fetchall()
        affected = {(row["product_id"], row["warehouse_id"]) for row in rows}
        for product, warehouse in affected:
            latest = conn.execute(
                "SELECT operation_id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
                (product, warehouse),
            ).fetchone()
            if not latest or latest[0] != original_id:
                raise ac.ValidationError(
                    "Ada mutasi sesudah operasi ini; pembalik langsung memerlukan restatement historis yang belum tersedia."
                )
        journal_id = None
        if original["journal_document_id"]:
            if conn.execute(
                "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON l.id=c.target_id JOIN journal_entries e ON e.id=l.entry_id WHERE c.target_kind='journal' AND e.document_id=? LIMIT 1",
                (original["journal_document_id"],),
            ).fetchone():
                raise ac.ValidationError(
                    "Lepaskan rekonsiliasi bank aktif sebelum membalik operasi stok ini."
                )
            original_journal = conn.execute(
                "SELECT * FROM journal_entries WHERE document_id=?", (original["journal_document_id"],)
            ).fetchone()
            lines = conn.execute(
                "SELECT * FROM journal_lines WHERE entry_id=?", (original_journal["id"],)
            ).fetchall()
            total = sum(row["credit_minor"] for row in lines)
            journal_id = ac.create_document(conn, actor, "reversal", effective, reason, total)
            ac.post(
                conn,
                journal_id,
                [(row["account_id"], row["credit_minor"], row["debit_minor"], reason) for row in lines],
                original_journal["id"],
            )
            conn.execute(
                "UPDATE documents SET status='void',reversed_by=? WHERE id=?",
                (journal_id, original["journal_document_id"]),
            )
            conn.execute(
                "INSERT INTO document_links VALUES(?,?,'reversal',?)",
                (journal_id, original["journal_document_id"], total),
            )
        operation_id = _operation(conn, actor, "reversal", effective, reason, journal_id, original_id)
        for index, row in enumerate(rows):
            direction = "out" if row["direction"] == "in" else "in"
            state, source_doc, operation = _prepare(
                conn,
                row["product_id"],
                row["warehouse_id"],
                row["quantity_milli"],
                effective,
                operation_id,
                str(index),
            )
            _record(
                conn,
                state,
                direction,
                row["quantity_milli"],
                row["value_minor"],
                effective,
                source_doc,
                operation,
                str(index),
            )
        return _complete(conn, actor, "inventory.reversal", key, data, operation_id)


def stock_summary(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute("""SELECT i.*,p.sku,p.name,p.unit,b.warehouse_id,w.name warehouse,
          COALESCE(b.quantity_milli,0) quantity_milli,COALESCE(b.value_minor,0) value_minor,b.last_effective_date
          FROM inventory_items i JOIN products p ON p.id=i.product_id
          LEFT JOIN inventory_balances b ON b.product_id=i.product_id LEFT JOIN inventory_warehouses w ON w.id=b.warehouse_id
          ORDER BY p.name,w.name""")
    ]


def movements(
    conn: sqlite3.Connection, product_id: str | None = None, warehouse_id: str | None = None
) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            """SELECT m.*,p.sku,p.name,w.name warehouse,d.number document_number
         FROM inventory_movements m JOIN products p ON p.id=m.product_id JOIN inventory_warehouses w ON w.id=m.warehouse_id
         LEFT JOIN documents d ON d.id=m.document_id WHERE (? IS NULL OR m.product_id=?) AND (? IS NULL OR m.warehouse_id=?)
         ORDER BY m.effective_date DESC,m.rowid DESC""",
            (product_id, product_id, warehouse_id, warehouse_id),
        )
    ]


def operation_detail(conn: sqlite3.Connection, operation_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM inventory_operations WHERE id=? AND state='posted'", (operation_id,)
    ).fetchone()
    if not row:
        raise ac.ValidationError("Operasi stok tidak ditemukan.")
    result = dict(row)
    result["movements"] = [
        dict(item)
        for item in conn.execute(
            "SELECT m.*,p.sku,p.name,w.name warehouse FROM inventory_movements m JOIN products p ON p.id=m.product_id JOIN inventory_warehouses w ON w.id=m.warehouse_id WHERE operation_id=? ORDER BY m.rowid",
            (operation_id,),
        )
    ]
    result["reversal"] = conn.execute(
        "SELECT id FROM inventory_operations WHERE reversal_of=?", (operation_id,)
    ).fetchone()
    from . import inventory_metadata

    result["metadata"] = inventory_metadata.get(conn, operation_id)
    from .adjustment_batches import parent

    result["batch_id"] = parent(conn, operation_id)
    if row["kind"] == "conversion":
        snapshot = conn.execute(
            "SELECT payload_json FROM audit_events WHERE action='inventory.conversion.tags' AND entity_type='inventory_operation' AND entity_id=? ORDER BY sequence LIMIT 1",
            (operation_id,),
        ).fetchone()
        result["conversion_tags"] = json.loads(snapshot["payload_json"]) if snapshot else None
    return result


def create_unit_conversion(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.unit", key, data):
            return result
        product_id = str(data.get("product_id", ""))
        product = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not product:
            raise ac.ValidationError("Produk tidak ditemukan.")
        from .configuration import assert_master_active

        assert_master_active(conn, "products", product_id)
        if not isinstance(data.get("unit_name"), str):
            raise ac.ValidationError("Nama satuan harus teks.")
        unit_name = ac.text(data["unit_name"], "Nama satuan", 40)
        if unit_name.casefold() == product["unit"].casefold():
            raise ac.ValidationError("Satuan dasar sudah tersedia dengan faktor 1.")
        if any(
            row["unit_name"].casefold() == unit_name.casefold()
            for row in conn.execute(
                "SELECT unit_name FROM inventory_unit_conversions WHERE product_id=?", (product_id,)
            )
        ):
            raise ac.ValidationError(
                "Nama satuan harus unik tanpa membedakan huruf besar/kecil pada produk ini."
            )
        if type(data.get("factor")) not in {str, int}:
            raise ac.ValidationError("Faktor satuan harus teks desimal atau integer tepat, bukan float.")
        raw_factor = str(data["factor"]).strip()
        if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,6})?", raw_factor) or Decimal(raw_factor) <= 0:
            raise ac.ValidationError("Faktor satuan harus positif, maksimal 6 pecahan.")
        numerator, denominator = int(Decimal(raw_factor) * 1_000_000), 1_000_000
        divisor = gcd(numerator, denominator)
        conversion_id = uid()
        conn.execute(
            "INSERT INTO inventory_unit_conversions VALUES(?,?,?,?,?,?)",
            (conversion_id, product_id, unit_name, numerator // divisor, denominator // divisor, now()),
        )
        audit(conn, actor["id"], "inventory.unit", "unit_conversion", conversion_id, data)
        ac.remember(conn, actor, "inventory.unit", key, data, conversion_id)
        return conversion_id


def quantity_in_base(
    conn: sqlite3.Connection,
    product_id: str,
    quantity: Any,
    unit_name: str | None = None,
    *,
    allow_zero: bool = False,
) -> int:
    quantity_milli = parse_quantity(quantity, allow_zero=allow_zero)
    product = conn.execute("SELECT unit FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        raise ac.ValidationError("Produk tidak ditemukan.")
    if unit_name is not None and not isinstance(unit_name, str):
        raise ac.ValidationError("Satuan harus teks atau kosong untuk satuan dasar.")
    if not unit_name:
        return quantity_milli
    requested = ac.text(unit_name, "Satuan", 40).casefold()
    is_base = requested == product["unit"].casefold()
    # Use the same explicit local comparator as creation and stocktake snapshots.
    # SQLite NOCASE is ASCII-only and its first-row lookup hid duplicate aliases.
    # Preserve legacy/imported rows; ambiguous tokens must never choose a ratio.
    matches = [
        row
        for row in conn.execute("SELECT * FROM inventory_unit_conversions WHERE product_id=?", (product_id,))
        if row["unit_name"].casefold() == requested
    ]
    if len(matches) + int(is_base) > 1:
        raise ac.ValidationError(
            "Nama satuan ambigu pada produk ini; periksa data satuan sebelum transaksi baru."
        )
    if is_base:
        return quantity_milli
    if not matches:
        raise ac.ValidationError("Konversi satuan produk tidak ditemukan.")
    conversion = matches[0]
    numerator = quantity_milli * conversion["numerator"]
    if numerator % conversion["denominator"]:
        raise ac.ValidationError(
            "Hasil konversi lebih presisi dari 0,001 satuan dasar; ubah kuantitas atau satuan."
        )
    result = numerator // conversion["denominator"]
    _integer(result, "Kuantitas hasil konversi", MAX_QUANTITY, zero=allow_zero)
    return int(result)


def _stock_journal(
    conn: sqlite3.Connection, actor: sqlite3.Row, effective: str, description: str, amounts: dict[str, int]
) -> str | None:
    amounts = {account_id: amount for account_id, amount in amounts.items() if amount}
    if not amounts:
        return None
    if sum(amounts.values()) != 0:
        raise ac.ValidationError("Nilai konversi/produksi tidak seimbang.")
    total = sum(amount for amount in amounts.values() if amount > 0)
    if total > ac.MAX_MINOR:
        raise ac.ValidationError("Total produksi melebihi batas.")
    journal_id = ac.create_document(conn, actor, "manual", effective, description, total)
    ac.post(
        conn,
        journal_id,
        [
            (account_id, max(amount, 0), max(-amount, 0), description)
            for account_id, amount in amounts.items()
        ],
    )
    return journal_id


def convert_products(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.conversion", key, data):
            return result
        from . import business_policy

        policy = business_policy.settings(conn, "product")
        tags = _tags(conn, data.get("tag_ids"))
        if policy["values"]["require_conversion_tag"] and not tags:
            raise ac.ValidationError("Tag wajib diisi untuk konversi produk.")
        source, target = str(data.get("from_product_id", "")), str(data.get("to_product_id", ""))
        if source == target:
            raise ac.ValidationError(
                "Konversi produk harus memakai dua produk berbeda; konversi satuan tidak memerlukan mutasi stok."
            )
        _profile(conn, source)
        _profile(conn, target)
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        warehouse = str(data.get("warehouse_id", ""))
        input_qty, output_qty = (
            parse_quantity(data.get("from_quantity")),
            parse_quantity(data.get("to_quantity")),
        )
        description = ac.text(data.get("description", "Konversi produk"), "Keterangan", 500)
        operation_id = _operation(conn, actor, "conversion", effective, description)
        amount = issue_stock(conn, source, warehouse, input_qty, effective, operation_id, "conversion-input")
        receive_stock(
            conn, target, warehouse, output_qty, amount, effective, operation_id, "conversion-output"
        )
        amounts: dict[str, int] = {}
        for account_id, sign in [(inventory_account(conn, target), 1), (inventory_account(conn, source), -1)]:
            amounts[account_id] = amounts.get(account_id, 0) + sign * amount
        journal_id = _stock_journal(conn, actor, effective, description, amounts)
        audit(
            conn,
            actor["id"],
            "inventory.conversion.tags",
            "inventory_operation",
            operation_id,
            {
                "tags": [{"id": tag_id, "name": name} for tag_id, name in tags],
                "policy_revision": policy["revision"],
                "required": policy["values"]["require_conversion_tag"],
            },
        )
        return _complete(conn, actor, "inventory.conversion", key, data, operation_id, journal_id)


def create_bom(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.bom", key, data):
            return result
        output = str(data.get("output_product_id", ""))
        _profile(conn, output)
        quantity = parse_quantity(data.get("output_quantity", "1"))
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 100:
            raise ac.ValidationError("Formula memerlukan 1–100 bahan.")
        lines = []
        unique = set()
        for raw in raw_lines:
            product = str(raw.get("product_id", ""))
            _profile(conn, product)
            if product == output or product in unique:
                raise ac.ValidationError("Bahan harus unik dan berbeda dari produk hasil.")
            unique.add(product)
            lines.append((product, parse_quantity(raw.get("quantity"))))
        name = ac.text(data.get("name", ""), "Nama formula")
        bom_id = uid()
        conn.execute(
            "INSERT INTO inventory_boms VALUES(?,?,?,?,?,?)",
            (bom_id, output, name, quantity, actor["id"], now()),
        )
        for product, input_quantity in lines:
            conn.execute(
                "INSERT INTO inventory_bom_lines VALUES(?,?,?,?)", (uid(), bom_id, product, input_quantity)
            )
        audit(
            conn,
            actor["id"],
            "inventory.bom",
            "bom",
            bom_id,
            {"name": name, "output_product_id": output, "lines": len(lines)},
        )
        ac.remember(conn, actor, "inventory.bom", key, data, bom_id)
        return bom_id


def manufacture_stock(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.manufacture", key, data):
            return result
        bom = conn.execute("SELECT * FROM inventory_boms WHERE id=?", (data.get("bom_id"),)).fetchone()
        if not bom:
            raise ac.ValidationError("Formula produksi tidak ditemukan.")
        output_qty = parse_quantity(data.get("quantity"))
        warehouse = str(data.get("warehouse_id", ""))
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        description = ac.text(data.get("description", "Produksi " + bom["name"]), "Keterangan", 500)
        ingredients = []
        for line in conn.execute(
            "SELECT * FROM inventory_bom_lines WHERE bom_id=? ORDER BY id", (bom["id"],)
        ):
            numerator = line["quantity_milli"] * output_qty
            if numerator % bom["output_quantity_milli"]:
                raise ac.ValidationError(
                    "Jumlah bahan hasil skala formula melebihi presisi 0,001; pilih kuantitas produksi yang tepat."
                )
            ingredients.append((line["product_id"], numerator // bom["output_quantity_milli"]))
        extra = ac.money(data.get("extra_cost", "0"), positive=False)
        credit_account = (
            str(data.get("extra_cost_account_id") or ac.system_account(conn, "bank")) if extra else None
        )
        if credit_account:
            ac.account(conn, credit_account)
            if credit_account in ac.subledger_control_accounts(conn):
                raise ac.ValidationError(
                    "Biaya tambahan produksi tidak boleh dikreditkan ke akun kontrol subledger lain."
                )
        operation_id = _operation(conn, actor, "manufacture", effective, description)
        amounts: dict[str, int] = {}
        total = extra
        for index, (product, quantity) in enumerate(ingredients):
            cost = issue_stock(
                conn, product, warehouse, quantity, effective, operation_id, f"material-{index}"
            )
            total += cost
            account_id = inventory_account(conn, product)
            amounts[account_id] = amounts.get(account_id, 0) - cost
        if total > ac.MAX_MINOR:
            raise ac.ValidationError("Total biaya hasil produksi melebihi batas.")
        receive_stock(
            conn,
            bom["output_product_id"],
            warehouse,
            output_qty,
            total,
            effective,
            operation_id,
            "finished-product",
        )
        output_account = inventory_account(conn, bom["output_product_id"])
        amounts[output_account] = amounts.get(output_account, 0) + total
        if credit_account:
            amounts[credit_account] = amounts.get(credit_account, 0) - extra
        journal_id = _stock_journal(conn, actor, effective, description, amounts)
        conn.execute(
            "INSERT INTO inventory_production_batches VALUES(?,?,?,?,?)",
            (operation_id, bom["id"], output_qty, extra, credit_account),
        )
        return _complete(conn, actor, "inventory.manufacture", key, data, operation_id, journal_id)


def create_production_plan(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.production_plan", key, data):
            return result
        bom_id, warehouse = str(data.get("bom_id", "")), str(data.get("warehouse_id", ""))
        if not conn.execute("SELECT 1 FROM inventory_boms WHERE id=?", (bom_id,)).fetchone():
            raise ac.ValidationError("Formula produksi tidak ditemukan.")
        _warehouse(conn, warehouse)
        planned, target = ac.iso_date(data.get("date")), ac.iso_date(data.get("target_date"))
        if target < planned:
            raise ac.ValidationError("Target produksi tidak boleh sebelum tanggal rencana.")
        quantity = parse_quantity(data.get("quantity"))
        _plan_material_needs(conn, {"bom_id": bom_id, "quantity_milli": quantity})
        name = ac.text(data.get("name", ""), "Nama rencana")
        note = ac.text(data.get("note", ""), "Catatan", 1000, False)
        plan_id = uid()
        conn.execute(
            "INSERT INTO inventory_production_plans VALUES(?,?,?,?,?,?,?,?,NULL,?,?)",
            (plan_id, bom_id, name, planned, target, quantity, warehouse, note, actor["id"], now()),
        )
        audit(conn, actor["id"], "inventory.production_plan", "production_plan", plan_id, data)
        ac.remember(conn, actor, "inventory.production_plan", key, data, plan_id)
        return plan_id


def _plan_material_needs(conn: sqlite3.Connection, plan: Any) -> list[dict[str, Any]]:
    bom = conn.execute("SELECT * FROM inventory_boms WHERE id=?", (plan["bom_id"],)).fetchone()
    lines = []
    for raw in conn.execute(
        "SELECT l.*,p.name product_name FROM inventory_bom_lines l JOIN products p ON p.id=l.product_id WHERE l.bom_id=? ORDER BY l.id",
        (plan["bom_id"],),
    ):
        numerator = raw["quantity_milli"] * plan["quantity_milli"]
        if numerator % bom["output_quantity_milli"]:
            raise ac.ValidationError(
                "Kebutuhan bahan rencana melebihi presisi 0,001; sesuaikan kuantitas hasil."
            )
        lines.append(
            {
                "product_id": raw["product_id"],
                "product_name": raw["product_name"],
                "need_milli": numerator // bom["output_quantity_milli"],
            }
        )
    return lines


def production_material_status(conn: sqlite3.Connection, plan_id: str) -> dict[str, Any]:
    plan = conn.execute("SELECT * FROM inventory_production_plans WHERE id=?", (plan_id,)).fetchone()
    if not plan:
        raise ac.ValidationError("Rencana produksi tidak ditemukan pada perusahaan aktif.")
    saved = conn.execute(
        "SELECT snapshot_json FROM production_material_snapshots WHERE plan_id=?", (plan_id,)
    ).fetchone()
    if saved:
        return {**json.loads(saved[0]), "frozen": True}
    if plan["operation_id"]:
        return {
            "plan_id": plan_id,
            "rows": [],
            "frozen": False,
            "policy": "legacy_realization_no_snapshot",
            "note": "Realisasi lama tidak diberi snapshot yang direkonstruksi dari stok kini.",
        }
    used: dict[str, int] = {}
    from . import production_priority

    priority = production_priority.policy(conn)
    for other in production_priority.active_plans(conn):
        if other["warehouse_id"] != plan["warehouse_id"]:
            continue
        if other["id"] == plan_id:
            break
        for material in _plan_material_needs(conn, other):
            used[material["product_id"]] = used.get(material["product_id"], 0) + material["need_milli"]
    rows = _plan_material_needs(conn, plan)
    for material in rows:
        material["stock_milli"] = balance(conn, material["product_id"], plan["warehouse_id"])[
            "quantity_milli"
        ]
        material["used_by_other_plans_milli"] = used.get(material["product_id"], 0)
        material["available_milli"] = material["stock_milli"] - material["used_by_other_plans_milli"]
        material["shortage_milli"] = max(0, material["need_milli"] - material["available_milli"])
    return {
        "plan_id": plan_id,
        "warehouse_id": plan["warehouse_id"],
        "rows": rows,
        "frozen": False,
        "policy": priority["mode"],
        "policy_revision": priority["revision"],
        "note": "Prioritas kebutuhan: "
        + production_priority.MODES[priority["mode"]]
        + ". Waktu sama memakai urutan pembuatan lokal lalu ID; tie-break sumber belum terbukti. Default Lajur tidak menyimpulkan posisi switch sumber. Kecukupan bukan hard reservation atau reservasi penjualan; stok aktual diperiksa atomik saat realisasi. Snapshot lama tidak dihitung ulang.",
    }


def execute_production_plan(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.production_execute", key, data):
            return result
        plan = conn.execute(
            "SELECT * FROM inventory_production_plans WHERE id=?", (data.get("plan_id"),)
        ).fetchone()
        if not plan or plan["operation_id"]:
            raise ac.ValidationError("Rencana produksi tidak ditemukan atau sudah dilaksanakan.")
        effective = ac.iso_date(data.get("date"))
        if effective < plan["planned_date"]:
            raise ac.ValidationError("Pelaksanaan tidak boleh sebelum tanggal rencana.")
        material_snapshot = production_material_status(conn, plan["id"])
        quantity = f"{plan['quantity_milli'] // 1000}.{plan['quantity_milli'] % 1000:03}"
        operation_id = manufacture_stock(
            conn,
            actor,
            {
                "bom_id": plan["bom_id"],
                "warehouse_id": plan["warehouse_id"],
                "quantity": quantity,
                "date": effective,
                "description": "Pelaksanaan " + plan["name"],
                "extra_cost": data.get("extra_cost", "0"),
                "extra_cost_account_id": data.get("extra_cost_account_id"),
            },
            "production-" + plan["id"],
        )
        conn.execute(
            "UPDATE inventory_production_plans SET operation_id=? WHERE id=?", (operation_id, plan["id"])
        )
        conn.execute(
            "INSERT INTO production_material_snapshots VALUES(?,?,?,?)",
            (plan["id"], operation_id, json.dumps(material_snapshot, sort_keys=True), now()),
        )
        audit(
            conn,
            actor["id"],
            "inventory.production_execute",
            "production_plan",
            plan["id"],
            {"operation_id": operation_id},
        )
        ac.remember(conn, actor, "inventory.production_execute", key, data, operation_id)
        return operation_id


def warehouse_settings_snapshot(conn: sqlite3.Connection, warehouse_id: str) -> tuple[dict[str, Any], str]:
    """Bind a warehouse editor to its displayed values and append-only edit history."""
    row = conn.execute("SELECT * FROM inventory_warehouses WHERE id=?", (warehouse_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Gudang tidak ditemukan.")
    profile = {**dict(row), "description": warehouse_description(conn, warehouse_id)}
    sequence = conn.execute(
        "SELECT COALESCE(MAX(sequence),0) FROM audit_events WHERE action='inventory.warehouse_update' AND entity_type='warehouse' AND entity_id=?",
        (warehouse_id,),
    ).fetchone()[0]
    payload = json.dumps([profile, sequence], sort_keys=True, separators=(",", ":"))
    return profile, hashlib.sha256(payload.encode()).hexdigest()


def warehouse_settings_version(conn: sqlite3.Connection, warehouse_id: str) -> str:
    return warehouse_settings_snapshot(conn, warehouse_id)[1]


def update_warehouse(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.warehouse_update", key, data):
            return result
        warehouse_id = str(data.get("warehouse_id", ""))
        old, version = warehouse_settings_snapshot(conn, warehouse_id)
        expected = data.get("expected_settings_version")
        if not isinstance(expected, str) or expected != version:
            raise ac.ValidationError(
                "Pengaturan gudang telah berubah atau versi form tidak tersedia. Buka ulang pengaturan sebelum menyimpan."
            )
        raw_active = str(data.get("active", old["active"]))
        if raw_active not in {"0", "1"}:
            raise ac.ValidationError("Status aktif gudang tidak valid.")
        active = int(raw_active)
        if (
            not active
            and conn.execute(
                "SELECT 1 FROM inventory_balances WHERE warehouse_id=? AND quantity_milli>0", (warehouse_id,)
            ).fetchone()
        ):
            raise ac.ValidationError("Gudang dengan stok tersisa tidak boleh dinonaktifkan.")
        code = ac.text(data.get("code", old["code"]), "Kode gudang", 40)
        name = ac.text(data.get("name", old["name"]), "Nama gudang")
        address = ac.text(data.get("address", old["address"]), "Alamat", 500, False)
        description = _warehouse_description(data.get("description", old["description"]))
        conn.execute(
            "UPDATE inventory_warehouses SET code=?,name=?,address=?,active=? WHERE id=?",
            (code, name, address, active, warehouse_id),
        )
        conn.execute(
            "INSERT INTO inventory_warehouse_descriptions(warehouse_id,description) VALUES(?,?) ON CONFLICT(warehouse_id) DO UPDATE SET description=excluded.description",
            (warehouse_id, description),
        )
        audit(
            conn,
            actor["id"],
            "inventory.warehouse_update",
            "warehouse",
            warehouse_id,
            {
                "before": dict(old),
                "after": {
                    "code": code,
                    "name": name,
                    "address": address,
                    "description": description,
                    "active": active,
                },
            },
        )
        ac.remember(conn, actor, "inventory.warehouse_update", key, data, warehouse_id)
        return warehouse_id


def stock_settings_snapshot(conn: sqlite3.Connection, product_id: str) -> tuple[dict[str, Any], str]:
    """Bind the token to the exact profile displayed, not a second profile read."""
    profile = dict(_profile(conn, product_id))
    sequence = conn.execute(
        "SELECT COALESCE(MAX(sequence),0) FROM audit_events WHERE action='inventory.item_update' AND entity_type='product' AND entity_id=?",
        (product_id,),
    ).fetchone()[0]
    payload = json.dumps([profile, sequence], sort_keys=True, separators=(",", ":"))
    return profile, hashlib.sha256(payload.encode()).hexdigest()


def stock_settings_version(conn: sqlite3.Connection, product_id: str) -> str:
    return stock_settings_snapshot(conn, product_id)[1]


def update_stock_item(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.item_update", key, data):
            return result
        product_id = str(data.get("product_id", ""))
        old = _profile(conn, product_id)
        expected = data.get("expected_settings_version")
        if not isinstance(expected, str) or expected != stock_settings_version(conn, product_id):
            raise ac.ValidationError(
                "Pengaturan stok telah berubah atau versi form tidak tersedia. Buka ulang pengaturan sebelum menyimpan."
            )
        minimum = parse_quantity(
            data.get(
                "minimum_quantity",
                f"{old['minimum_quantity_milli'] // 1000}.{old['minimum_quantity_milli'] % 1000:03}",
            ),
            allow_zero=True,
        )
        inventory_id = str(data.get("inventory_account_id") or old["inventory_account_id"])
        cost_id = str(data.get("cogs_account_id") or old["cogs_account_id"])
        _validate_control_mapping(conn, inventory_id, cost_id)
        if inventory_id != old["inventory_account_id"] or cost_id != old["cogs_account_id"]:
            if conn.execute("SELECT 1 FROM inventory_movements WHERE product_id=?", (product_id,)).fetchone():
                raise ac.ValidationError("Mapping akun stok yang telah digunakan terkunci.")
            conn.execute(
                "UPDATE inventory_items SET inventory_account_id=?,cogs_account_id=? WHERE product_id=?",
                (inventory_id, cost_id, product_id),
            )
        conn.execute(
            "UPDATE inventory_items SET minimum_quantity_milli=? WHERE product_id=?", (minimum, product_id)
        )
        audit(
            conn,
            actor["id"],
            "inventory.item_update",
            "product",
            product_id,
            {
                "before": dict(old),
                "minimum_quantity_milli": minimum,
                "inventory_account_id": inventory_id,
                "cogs_account_id": cost_id,
            },
        )
        ac.remember(conn, actor, "inventory.item_update", key, data, product_id)
        return product_id


def transfer_stock_batch(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.transfer_batch", key, data):
            return result
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        description = ac.text(data.get("description", "Transfer gudang gabungan"), "Keterangan", 500)
        lines = data.get("lines", [])
        if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
            raise ac.ValidationError("Transfer gabungan memerlukan 1–100 baris.")
        operation_id = _operation(conn, actor, "transfer", effective, description)
        for index, line in enumerate(lines):
            product = str(line.get("product_id", ""))
            source, target = str(line.get("from_warehouse_id", "")), str(line.get("to_warehouse_id", ""))
            if source == target:
                raise ac.ValidationError("Gudang asal dan tujuan harus berbeda.")
            quantity = parse_quantity(line.get("quantity"))
            value = issue_stock(conn, product, source, quantity, effective, operation_id, f"transfer-{index}")
            receive_stock(
                conn, product, target, quantity, value, effective, operation_id, f"transfer-{index}"
            )
        return _complete(conn, actor, "inventory.transfer_batch", key, data, operation_id)


def stock_as_of(conn: sqlite3.Connection, end: str, warehouse_id: str | None = None) -> list[dict[str, Any]]:
    end = ac.iso_date(end)
    if (
        warehouse_id
        and not conn.execute("SELECT 1 FROM inventory_warehouses WHERE id=?", (warehouse_id,)).fetchone()
    ):
        raise ac.ValidationError("Gudang tidak ditemukan.")
    return [
        dict(row)
        for row in conn.execute(
            """WITH latest AS (
       SELECT product_id,warehouse_id,MAX(rowid) last_rowid FROM inventory_movements
       WHERE effective_date<=? GROUP BY product_id,warehouse_id
       ) SELECT p.id product_id,p.sku,p.name,p.unit,w.id warehouse_id,w.name warehouse,
       i.inventory_account_id,i.cogs_account_id,i.minimum_quantity_milli,
       COALESCE(m.quantity_after_milli,0) quantity_milli,COALESCE(m.value_after_minor,0) value_minor,
       m.effective_date last_effective_date
       FROM inventory_items i JOIN products p ON p.id=i.product_id CROSS JOIN inventory_warehouses w
       LEFT JOIN latest x ON x.product_id=p.id AND x.warehouse_id=w.id
       LEFT JOIN inventory_movements m ON m.rowid=x.last_rowid
       WHERE (? IS NULL OR w.id=?) ORDER BY p.name,w.name""",
            (end, warehouse_id, warehouse_id),
        )
    ]


def _tags(conn: sqlite3.Connection, raw: Any) -> list[tuple[str, str]]:
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > 20 or len(set(map(str, raw))) != len(raw):
        raise ac.ValidationError("Tag harus berupa daftar unik, maksimal 20 tag.")
    result = []
    for tag_id in raw:
        row = conn.execute(
            "SELECT id,name FROM configuration_records WHERE id=? AND kind='tag' AND active=1", (str(tag_id),)
        ).fetchone()
        if not row:
            raise ac.ValidationError("Tag aktif perusahaan tidak ditemukan.")
        result.append((row["id"], row["name"]))
    return result


def create_material_request(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.material_request", key, data):
            return result
        from .material_workflow import ensure_enabled, record_initial

        ensure_enabled(conn)
        warehouse = str(data.get("warehouse_id", ""))
        _warehouse(conn, warehouse)
        effective = ac.iso_date(data.get("date"))
        name = ac.text(data.get("name", ""), "Nama permintaan")
        description = ac.text(data.get("description", ""), "Keterangan", 1000, False)
        lines = data.get("lines", [])
        if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
            raise ac.ValidationError("Permintaan material memerlukan 1–100 baris.")
        parsed, products = [], set()
        for line in lines:
            product = str(line.get("product_id", ""))
            _profile(conn, product)
            if product in products:
                raise ac.ValidationError("Produk dalam permintaan material harus unik.")
            products.add(product)
            parsed.append(
                (product, quantity_in_base(conn, product, line.get("quantity"), line.get("unit_name")))
            )
        tags = _tags(conn, data.get("tag_ids"))
        request_id = uid()
        conn.execute(
            "INSERT INTO inventory_material_requests VALUES(?,?,?,?,?,?,?)",
            (request_id, name, effective, warehouse, description, actor["id"], now()),
        )
        for product, quantity in parsed:
            conn.execute(
                "INSERT INTO inventory_material_request_lines VALUES(?,?,?,?)",
                (uid(), request_id, product, quantity),
            )
        for tag_id, tag_name in tags:
            conn.execute(
                "INSERT INTO inventory_material_request_tags VALUES(?,?,?)", (request_id, tag_id, tag_name)
            )
        record_initial(conn, actor, request_id)
        audit(conn, actor["id"], "inventory.material_request", "material_request", request_id, data)
        ac.remember(conn, actor, "inventory.material_request", key, data, request_id)
        return request_id


def _material_returned(conn: sqlite3.Connection, issue_line_id: str) -> tuple[int, int]:
    row = conn.execute(
        """SELECT COALESCE(SUM(l.quantity_milli),0),COALESCE(SUM(l.cost_minor),0)
        FROM inventory_material_return_lines l JOIN inventory_material_returns r ON r.operation_id=l.operation_id
        WHERE l.issue_line_id=? AND NOT EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=r.operation_id)""",
        (issue_line_id,),
    ).fetchone()
    return int(row[0]), int(row[1])


def _material_fulfilled(conn: sqlite3.Connection, request_line_id: str) -> int:
    total = 0
    for line in conn.execute(
        """SELECT l.* FROM inventory_material_issue_lines l WHERE l.request_line_id=?
        AND NOT EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=l.operation_id)""",
        (request_line_id,),
    ):
        total += line["quantity_milli"] - _material_returned(conn, line["id"])[0]
    return total


def issue_materials(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.material_issue", key, data):
            return result
        request_id = str(data.get("request_id", ""))
        from .material_workflow import ensure_enabled, latest_date

        ensure_enabled(conn)
        request = get_material_request(conn, request_id)
        if request["workflow_state"] != "submitted":
            raise ac.ValidationError("Permintaan harus diajukan dan tidak dibatalkan sebelum pengeluaran.")
        effective = ac.iso_date(data.get("date"))
        if effective < latest_date(conn, request):
            raise ac.ValidationError("Pengeluaran tidak boleh sebelum permintaan material.")
        ac.assert_open(conn, effective)
        description = ac.text(data.get("description") or "Pengeluaran " + request["name"], "Keterangan", 500)
        offset = str(data.get("offset_account_id") or _default_account(conn, "work_in_progress"))
        destination = ac.account(conn, offset)
        if (
            destination["kind"] not in {"asset", "expense"}
            or offset in ac.subledger_control_accounts(conn)
            or destination["system_role"] == "bank"
            or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (offset,)).fetchone()
        ):
            raise ac.ValidationError(
                "Akun tujuan material harus WIP/aset atau beban tanpa kontrol subledger lain, dan bukan kas/bank."
            )
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 100:
            raise ac.ValidationError("Pengeluaran material memerlukan 1–100 baris.")
        lines, unique = [], set()
        for raw in raw_lines:
            line = next((item for item in request["lines"] if item["id"] == raw.get("request_line_id")), None)
            if not line or line["id"] in unique:
                raise ac.ValidationError("Baris harus unik dan berasal dari permintaan tersebut.")
            quantity = parse_quantity(raw.get("quantity"))
            if quantity > line["quantity_milli"] - _material_fulfilled(conn, line["id"]):
                raise ac.ValidationError("Pengeluaran melebihi sisa permintaan material.")
            unique.add(line["id"])
            lines.append((line, quantity))
        tags = (
            _tags(conn, data["tag_ids"])
            if "tag_ids" in data
            else [(x["tag_id"], x["name_snapshot"]) for x in request["tags"]]
        )
        operation_id = _operation(conn, actor, "material_issue", effective, description)
        conn.execute(
            "INSERT INTO inventory_material_issues VALUES(?,?,?)", (operation_id, request_id, offset)
        )
        conn.execute(
            "INSERT INTO material_issue_request_versions VALUES(?,?)",
            (operation_id, request["events"][-1]["id"] if request["events"] else None),
        )
        total = 0
        amounts: dict[str, int] = {}
        for line, quantity in lines:
            cost = issue_stock(
                conn,
                line["product_id"],
                request["warehouse_id"],
                quantity,
                effective,
                operation_id,
                line["id"],
            )
            movement = conn.execute(
                "SELECT id FROM inventory_movements WHERE operation_id=? AND line_key=? AND direction='out'",
                (operation_id, line["id"]),
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO inventory_material_issue_lines VALUES(?,?,?,?,?,?,?,?)",
                (
                    uid(),
                    operation_id,
                    line["id"],
                    line["product_id"],
                    request["warehouse_id"],
                    quantity,
                    cost,
                    movement,
                ),
            )
            account_id = inventory_account(conn, line["product_id"])
            amounts[account_id] = amounts.get(account_id, 0) - cost
            total += cost
        for tag_id, tag_name in tags:
            conn.execute(
                "INSERT INTO inventory_material_issue_tags VALUES(?,?,?)", (operation_id, tag_id, tag_name)
            )
        amounts[offset] = amounts.get(offset, 0) + total
        journal = _stock_journal(conn, actor, effective, description, amounts)
        return _complete(conn, actor, "inventory.material_issue", key, data, operation_id, journal)


def return_materials(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.material_return", key, data):
            return result
        issue_id = str(data.get("issue_operation_id", ""))
        issue = conn.execute(
            """SELECT i.*,o.effective_date FROM inventory_material_issues i JOIN inventory_operations o ON o.id=i.operation_id
            WHERE i.operation_id=? AND NOT EXISTS(SELECT 1 FROM inventory_operations v WHERE v.reversal_of=i.operation_id)""",
            (issue_id,),
        ).fetchone()
        if not issue:
            raise ac.ValidationError("Pengeluaran material aktif tidak ditemukan.")
        effective = ac.iso_date(data.get("date"))
        if effective < issue["effective_date"]:
            raise ac.ValidationError("Pengembalian tidak boleh sebelum pengeluaran material.")
        ac.assert_open(conn, effective)
        reason = ac.text(data.get("reason", ""), "Alasan pengembalian", 500)
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 100:
            raise ac.ValidationError("Pilih 1–100 baris material yang dikembalikan.")
        lines, unique = [], set()
        for raw in raw_lines:
            line = conn.execute(
                "SELECT * FROM inventory_material_issue_lines WHERE id=? AND operation_id=?",
                (raw.get("issue_line_id"), issue_id),
            ).fetchone()
            if not line or line["id"] in unique:
                raise ac.ValidationError(
                    "Baris pengembalian harus unik dan berasal dari pengeluaran tersebut."
                )
            quantity = parse_quantity(raw.get("quantity"))
            previous, previous_cost = _material_returned(conn, line["id"])
            if quantity > line["quantity_milli"] - previous:
                raise ac.ValidationError("Pengembalian melebihi material yang belum dikembalikan.")
            latest = conn.execute(
                "SELECT operation_id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
                (line["product_id"], line["warehouse_id"]),
            ).fetchone()
            related = latest[0] if latest else None
            for _ in range(16):
                if (
                    not related
                    or related == issue_id
                    or conn.execute(
                        "SELECT 1 FROM inventory_material_returns WHERE operation_id=? AND issue_operation_id=?",
                        (related, issue_id),
                    ).fetchone()
                ):
                    break
                reversal = conn.execute(
                    "SELECT reversal_of FROM inventory_operations WHERE id=?", (related,)
                ).fetchone()
                related = reversal[0] if reversal else None
            else:
                related = None
            if not related:
                raise ac.ValidationError(
                    "Ada mutasi lain setelah pengeluaran material; pengembalian langsung memerlukan restatement yang belum tersedia."
                )
            cumulative = int(
                (Decimal(line["cost_minor"]) * (previous + quantity) / line["quantity_milli"]).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
            )
            lines.append((line, quantity, cumulative - previous_cost))
            unique.add(line["id"])
        operation_id = _operation(conn, actor, "material_return", effective, reason)
        conn.execute("INSERT INTO inventory_material_returns VALUES(?,?)", (operation_id, issue_id))
        total = 0
        amounts: dict[str, int] = {}
        for line, quantity, cost in lines:
            movement = receive_stock(
                conn,
                line["product_id"],
                line["warehouse_id"],
                quantity,
                cost,
                effective,
                operation_id,
                line["id"],
            )
            conn.execute(
                "INSERT INTO inventory_material_return_lines VALUES(?,?,?,?,?,?)",
                (uid(), operation_id, line["id"], quantity, cost, movement),
            )
            account_id = inventory_account(conn, line["product_id"])
            amounts[account_id] = amounts.get(account_id, 0) + cost
            total += cost
        amounts[issue["offset_account_id"]] = amounts.get(issue["offset_account_id"], 0) - total
        journal = _stock_journal(conn, actor, effective, reason, amounts)
        return _complete(conn, actor, "inventory.material_return", key, data, operation_id, journal)


def get_material_request(conn: sqlite3.Connection, request_id: str) -> dict[str, Any]:
    request = conn.execute(
        "SELECT r.*,w.name warehouse FROM inventory_material_requests r JOIN inventory_warehouses w ON w.id=r.warehouse_id WHERE r.id=?",
        (request_id,),
    ).fetchone()
    if not request:
        raise ac.ValidationError("Permintaan material tidak ditemukan.")
    result = dict(request)
    result["lines"] = []
    for row in conn.execute(
        "SELECT l.*,p.name,p.sku,p.unit FROM inventory_material_request_lines l JOIN products p ON p.id=l.product_id WHERE l.request_id=? ORDER BY l.rowid",
        (request_id,),
    ):
        item = dict(row)
        item["fulfilled_milli"] = _material_fulfilled(conn, row["id"])
        item["remaining_milli"] = row["quantity_milli"] - item["fulfilled_milli"]
        result["lines"].append(item)
    fulfilled = sum(x["fulfilled_milli"] for x in result["lines"])
    remaining = sum(x["remaining_milli"] for x in result["lines"])
    result["status"] = "fulfilled" if remaining == 0 else "partial" if fulfilled else "open"
    result["tags"] = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM inventory_material_request_tags WHERE request_id=?", (request_id,)
        )
    ]
    result["issues"] = []
    for row in conn.execute(
        "SELECT i.*,o.effective_date,o.journal_document_id,v.event_id request_event_id,COALESCE(e.revision,0) request_revision,EXISTS(SELECT 1 FROM inventory_operations reversed WHERE reversed.reversal_of=i.operation_id) issue_reversed FROM inventory_material_issues i JOIN inventory_operations o ON o.id=i.operation_id LEFT JOIN material_issue_request_versions v ON v.operation_id=i.operation_id LEFT JOIN material_request_events e ON e.id=v.event_id WHERE i.request_id=? ORDER BY o.created_at",
        (request_id,),
    ):
        item = dict(row)
        item["lines"] = []
        for line in conn.execute(
            "SELECT l.*,p.name,p.sku FROM inventory_material_issue_lines l JOIN products p ON p.id=l.product_id WHERE l.operation_id=?",
            (row["operation_id"],),
        ):
            value = dict(line)
            value["returned_milli"] = _material_returned(conn, line["id"])[0]
            item["lines"].append(value)
        result["issues"].append(item)
    from .material_workflow import overlay

    overlay(conn, result)
    return result


def list_material_requests(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        get_material_request(conn, row[0])
        for row in conn.execute(
            "SELECT id FROM inventory_material_requests ORDER BY effective_date DESC,rowid DESC"
        )
    ]


def material_usage(
    conn: sqlite3.Connection, start: str, end: str, tag_id: str | None = None
) -> list[dict[str, Any]]:
    start, end = ac.iso_date(start), ac.iso_date(end)
    if start > end:
        raise ac.ValidationError("Rentang periode tidak valid.")
    return [
        dict(row)
        for row in conn.execute(
            """WITH events AS (
       SELECT i.operation_id issue_operation_id,l.operation_id,l.product_id,l.warehouse_id,l.quantity_milli,l.cost_minor,o.effective_date,'issue' event_type
       FROM inventory_material_issue_lines l JOIN inventory_material_issues i ON i.operation_id=l.operation_id
       JOIN inventory_operations o ON o.id=l.operation_id
       UNION ALL
       SELECT r.issue_operation_id,l.operation_id,i.product_id,i.warehouse_id,-l.quantity_milli,-l.cost_minor,o.effective_date,'return'
       FROM inventory_material_return_lines l JOIN inventory_material_returns r ON r.operation_id=l.operation_id
       JOIN inventory_material_issue_lines i ON i.id=l.issue_line_id JOIN inventory_operations o ON o.id=l.operation_id
       UNION ALL
       SELECT i.operation_id,v.id,l.product_id,l.warehouse_id,-l.quantity_milli,-l.cost_minor,v.effective_date,'reversal_issue'
       FROM inventory_material_issue_lines l JOIN inventory_material_issues i ON i.operation_id=l.operation_id
       JOIN inventory_operations v ON v.reversal_of=l.operation_id
       UNION ALL
       SELECT r.issue_operation_id,v.id,i.product_id,i.warehouse_id,l.quantity_milli,l.cost_minor,v.effective_date,'reversal_return'
       FROM inventory_material_return_lines l JOIN inventory_material_returns r ON r.operation_id=l.operation_id
       JOIN inventory_material_issue_lines i ON i.id=l.issue_line_id JOIN inventory_operations v ON v.reversal_of=l.operation_id
       ) SELECT e.*,COALESCE(json_extract(s.product_snapshot_json,'$.name'),p.name) name,COALESCE(json_extract(s.product_snapshot_json,'$.sku'),p.sku) sku,w.name warehouse,o.journal_document_id,
       (SELECT GROUP_CONCAT(t.name_snapshot,', ') FROM inventory_material_issue_tags t WHERE t.operation_id=e.issue_operation_id) tags
       FROM events e JOIN products p ON p.id=e.product_id JOIN inventory_warehouses w ON w.id=e.warehouse_id
       JOIN inventory_operations o ON o.id=e.operation_id
       LEFT JOIN material_issue_request_versions v ON v.operation_id=e.issue_operation_id
       LEFT JOIN inventory_material_issue_lines i ON i.operation_id=e.issue_operation_id AND i.product_id=e.product_id
       LEFT JOIN material_request_event_lines s ON s.event_id=v.event_id AND s.line_id=i.request_line_id
       WHERE e.effective_date BETWEEN ? AND ?
       AND (? IS NULL OR EXISTS(SELECT 1 FROM inventory_material_issue_tags t WHERE t.operation_id=e.issue_operation_id AND t.tag_id=?))
       ORDER BY e.effective_date,e.operation_id""",
            (start, end, tag_id, tag_id),
        )
    ]


def is_bundle(conn: sqlite3.Connection, product_id: str) -> bool:
    return (
        conn.execute("SELECT 1 FROM inventory_bundle_versions WHERE product_id=?", (product_id,)).fetchone()
        is not None
    )


def _bundle_version(
    conn: sqlite3.Connection, product_id: str, effective: str, version_id: str | None = None
) -> sqlite3.Row:
    if version_id:
        row = conn.execute(
            "SELECT * FROM inventory_bundle_versions WHERE id=? AND product_id=? AND effective_from<=?",
            (version_id, product_id, effective),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM inventory_bundle_versions WHERE product_id=? AND effective_from<=? ORDER BY effective_from DESC,version DESC LIMIT 1",
            (product_id, effective),
        ).fetchone()
    if not row:
        raise ac.ValidationError("Versi komposisi paket belum tersedia pada tanggal transaksi.")
    return row


def create_bundle(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "inventory.bundle", key, data):
            return result
        product_id = str(data.get("product_id", ""))
        if not conn.execute("SELECT 1 FROM products WHERE id=?", (product_id,)).fetchone():
            raise ac.ValidationError("Produk induk paket tidak ditemukan.")
        if is_stock(conn, product_id):
            raise ac.ValidationError(
                "Produk induk paket harus nonstok; komponenlah yang menggerakkan persediaan."
            )
        quantity = parse_quantity(data.get("quantity", "1"))
        effective = ac.iso_date(data.get("effective_from"))
        name = ac.text(data.get("name", ""), "Nama versi paket")
        latest = conn.execute(
            "SELECT * FROM inventory_bundle_versions WHERE product_id=? ORDER BY version DESC LIMIT 1",
            (product_id,),
        ).fetchone()
        if not latest and _prior_nonstock_activity(conn, product_id):
            raise ac.ValidationError(
                "Produk non-paket yang telah dipakai transaksi tidak boleh diubah diam-diam menjadi paket; buat induk paket terpisah."
            )
        if latest and effective < latest["effective_from"]:
            raise ac.ValidationError("Tanggal versi paket baru tidak boleh mendahului versi sebelumnya.")
        raw_lines = data.get("lines", [])
        if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 100:
            raise ac.ValidationError("Paket memerlukan 1–100 komponen.")

        def reaches(candidate: str, target: str, visited: set[str]) -> bool:
            if candidate == target:
                return True
            if candidate in visited:
                return False
            visited.add(candidate)
            return any(
                reaches(row[0], target, visited)
                for row in conn.execute(
                    "SELECT DISTINCT c.product_id FROM inventory_bundle_components c JOIN inventory_bundle_versions v ON v.id=c.version_id WHERE v.product_id=?",
                    (candidate,),
                )
            )

        parsed, unique = [], set()
        for raw in raw_lines:
            component = str(raw.get("product_id", ""))
            if (
                component in unique
                or not conn.execute("SELECT 1 FROM products WHERE id=?", (component,)).fetchone()
            ):
                raise ac.ValidationError("Komponen harus produk yang tersedia dan unik.")
            if reaches(component, product_id, set()):
                raise ac.ValidationError("Komposisi paket tidak boleh berputar atau berisi induknya sendiri.")
            unique.add(component)
            parsed.append(
                (component, quantity_in_base(conn, component, raw.get("quantity"), raw.get("unit_name")))
            )
        version_id = uid()
        version = latest["version"] + 1 if latest else 1
        conn.execute(
            "INSERT INTO inventory_bundle_versions VALUES(?,?,?,?,?,?,?,?)",
            (version_id, product_id, version, name, quantity, effective, actor["id"], now()),
        )
        for component, component_quantity in parsed:
            conn.execute(
                "INSERT INTO inventory_bundle_components VALUES(?,?,?,?)",
                (uid(), version_id, component, component_quantity),
            )
        audit(
            conn,
            actor["id"],
            "inventory.bundle",
            "bundle_version",
            version_id,
            {"product_id": product_id, "version": version, "effective_from": effective},
        )
        ac.remember(conn, actor, "inventory.bundle", key, data, version_id)
        return version_id


def _expand_bundle(
    conn: sqlite3.Connection,
    product_id: str,
    quantity_milli: int,
    effective: str,
    bundle_version_id: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    _integer(quantity_milli, "Kuantitas paket", MAX_QUANTITY)
    effective = ac.iso_date(effective)
    expanded: dict[str, int] = {}
    versions: dict[str, str] = {}

    def visit(product: str, quantity: int, path: set[str], version_override: str | None = None) -> None:
        if len(path) >= 16 or product in path:
            raise ac.ValidationError("Komposisi paket berputar atau terlalu dalam.")
        if not is_bundle(conn, product):
            expanded[product] = expanded.get(product, 0) + quantity
            _integer(expanded[product], "Kuantitas komponen", MAX_QUANTITY)
            return
        version = _bundle_version(conn, product, effective, version_override)
        versions[product] = version["id"]
        for component in conn.execute(
            "SELECT * FROM inventory_bundle_components WHERE version_id=? ORDER BY id", (version["id"],)
        ):
            numerator = component["quantity_milli"] * quantity
            if numerator % version["quantity_milli"]:
                raise ac.ValidationError(
                    "Ekspansi paket melebihi presisi 0,001 komponen; pilih kuantitas paket yang tepat."
                )
            visit(component["product_id"], numerator // version["quantity_milli"], path | {product})

    if not is_bundle(conn, product_id):
        raise ac.ValidationError("Produk bukan paket.")
    visit(product_id, quantity_milli, set(), bundle_version_id)
    result = []
    for component, quantity in sorted(expanded.items()):
        product = conn.execute("SELECT * FROM products WHERE id=?", (component,)).fetchone()
        if not product:
            raise ac.ValidationError("Komponen paket tidak tersedia.")
        result.append(
            {
                "product_id": component,
                "name": product["name"],
                "sku": product["sku"],
                "quantity_milli": quantity,
                "tracked": is_stock(conn, component),
            }
        )
    return result, versions


def expand_bundle(
    conn: sqlite3.Connection,
    product_id: str,
    quantity_milli: int,
    effective_date: str,
    bundle_version_id: str | None = None,
) -> list[dict[str, Any]]:
    return _expand_bundle(conn, product_id, quantity_milli, effective_date, bundle_version_id)[0]


def get_bundle(conn: sqlite3.Connection, version_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT v.*,p.sku,p.name product_name,p.unit FROM inventory_bundle_versions v JOIN products p ON p.id=v.product_id WHERE v.id=?",
        (version_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Versi paket tidak ditemukan.")
    result = dict(row)
    result["lines"] = [
        dict(line)
        for line in conn.execute(
            "SELECT c.*,p.sku,p.name,p.unit FROM inventory_bundle_components c JOIN products p ON p.id=c.product_id WHERE c.version_id=? ORDER BY c.rowid",
            (version_id,),
        )
    ]
    return result


def list_bundles(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        get_bundle(conn, row[0])
        for row in conn.execute(
            "SELECT id FROM inventory_bundle_versions ORDER BY created_at DESC,version DESC"
        )
    ]


def _bundle_issue_result(conn: sqlite3.Connection, issue_id: str) -> dict[str, Any]:
    issue = conn.execute("SELECT * FROM inventory_bundle_issues WHERE id=?", (issue_id,)).fetchone()
    if not issue:
        raise ac.ValidationError("Pemakaian paket tidak ditemukan.")
    result = dict(issue)
    result["issue_id"] = issue_id
    result["allocations"] = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM inventory_bundle_issue_lines WHERE issue_id=? ORDER BY id", (issue_id,)
        )
    ]
    result["versions"] = [
        dict(row)
        for row in conn.execute("SELECT * FROM inventory_bundle_issue_versions WHERE issue_id=?", (issue_id,))
    ]
    return result


def issue_bundle(
    conn: sqlite3.Connection,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    effective_date: str,
    document_id: str,
    line_key: str,
    bundle_version_id: str | None = None,
) -> dict[str, Any]:
    _write_transaction(conn)
    _integer(quantity_milli, "Kuantitas paket", MAX_QUANTITY)
    effective = ac.iso_date(effective_date)
    previous = conn.execute(
        "SELECT * FROM inventory_bundle_issues WHERE document_id=? AND line_key=?", (document_id, line_key)
    ).fetchone()
    if previous:
        if (
            previous["product_id"] != product_id
            or previous["warehouse_id"] != warehouse_id
            or previous["quantity_milli"] != quantity_milli
            or previous["effective_date"] != effective
            or (bundle_version_id and previous["bundle_version_id"] != bundle_version_id)
        ):
            raise ac.ValidationError("Identitas baris paket dipakai dengan isi berbeda.")
        return _bundle_issue_result(conn, previous["id"])
    source = conn.execute("SELECT * FROM documents WHERE id=? AND status='posted'", (document_id,)).fetchone()
    if not source or source["effective_date"] != effective:
        raise ac.ValidationError("Dokumen sumber paket tidak tersedia atau tanggalnya berbeda.")
    ac.assert_open(conn, effective)
    _warehouse(conn, warehouse_id)
    components, versions = _expand_bundle(conn, product_id, quantity_milli, effective, bundle_version_id)
    stock = [component for component in components if component["tracked"]]
    costs = [
        _issue_value(balance(conn, item["product_id"], warehouse_id), item["quantity_milli"])
        for item in stock
    ]
    total = sum(costs)
    if total > ac.MAX_MINOR:
        raise ac.ValidationError("Total HPP paket melebihi batas.")
    issue_id = uid()
    conn.execute(
        "INSERT INTO inventory_bundle_issues VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            issue_id,
            document_id,
            line_key,
            product_id,
            warehouse_id,
            quantity_milli,
            effective,
            versions[product_id],
            total,
            now(),
        ),
    )
    for product, version in versions.items():
        conn.execute(
            "INSERT INTO inventory_bundle_issue_versions VALUES(?,?,?)", (issue_id, product, version)
        )
    for index, (item, cost) in enumerate(zip(stock, costs, strict=True)):
        component_key = f"bundle-{issue_id}-{index}"
        actual = issue_stock(
            conn,
            item["product_id"],
            warehouse_id,
            item["quantity_milli"],
            effective,
            document_id,
            component_key,
        )
        if actual != cost:
            raise ac.ValidationError("Nilai HPP paket berubah selama transaksi.")
        movement = conn.execute(
            "SELECT id FROM inventory_movements WHERE document_id=? AND line_key=? AND direction='out'",
            (document_id, component_key),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO inventory_bundle_issue_lines VALUES(?,?,?,?,?,?,?,?)",
            (
                uid(),
                issue_id,
                item["product_id"],
                item["quantity_milli"],
                cost,
                inventory_account(conn, item["product_id"]),
                cost_account(conn, item["product_id"]),
                movement,
            ),
        )
    audit(
        conn,
        source["created_by"],
        "inventory.bundle_issue",
        "document",
        document_id,
        {
            "issue_id": issue_id,
            "line_key": line_key,
            "bundle_version_id": versions[product_id],
            "cost_minor": total,
        },
    )
    return _bundle_issue_result(conn, issue_id)


def sales_cost(
    conn: sqlite3.Connection,
    product_id: str,
    warehouse_id: str,
    quantity_milli: int,
    effective_date: str,
    document_id: str,
    line_key: str,
    bundle_version_id: str | None = None,
) -> dict[str, Any]:
    return issue_bundle(
        conn,
        product_id,
        warehouse_id,
        quantity_milli,
        effective_date,
        document_id,
        line_key,
        bundle_version_id,
    )


def _bundle_return_result(conn: sqlite3.Connection, return_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM inventory_bundle_returns WHERE id=?", (return_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Retur paket tidak ditemukan.")
    result = dict(row)
    result["return_id"] = return_id
    result["allocations"] = [
        dict(line)
        for line in conn.execute(
            "SELECT * FROM inventory_bundle_return_lines WHERE return_id=? ORDER BY id", (return_id,)
        )
    ]
    return result


def return_bundle(
    conn: sqlite3.Connection,
    issue_id: str,
    quantity_milli: int,
    effective_date: str,
    document_id: str,
    line_key: str,
) -> dict[str, Any]:
    _write_transaction(conn)
    _integer(quantity_milli, "Kuantitas retur paket", MAX_QUANTITY)
    effective = ac.iso_date(effective_date)
    previous = conn.execute(
        "SELECT * FROM inventory_bundle_returns WHERE document_id=? AND line_key=?", (document_id, line_key)
    ).fetchone()
    if previous:
        if (
            previous["issue_id"] != issue_id
            or previous["quantity_milli"] != quantity_milli
            or previous["effective_date"] != effective
        ):
            raise ac.ValidationError("Identitas retur paket dipakai dengan isi berbeda.")
        return _bundle_return_result(conn, previous["id"])
    issue = conn.execute("SELECT * FROM inventory_bundle_issues WHERE id=?", (issue_id,)).fetchone()
    source = conn.execute("SELECT * FROM documents WHERE id=? AND status='posted'", (document_id,)).fetchone()
    if (
        not issue
        or not source
        or source["effective_date"] != effective
        or effective < issue["effective_date"]
    ):
        raise ac.ValidationError("Sumber retur paket atau tanggal tidak valid.")
    ac.assert_open(conn, effective)
    returned = conn.execute(
        """SELECT COALESCE(SUM(r.quantity_milli),0) FROM inventory_bundle_returns r WHERE issue_id=?
        AND NOT EXISTS(SELECT 1 FROM inventory_bundle_return_reversals v WHERE v.return_id=r.id)""",
        (issue_id,),
    ).fetchone()[0]
    if quantity_milli > issue["quantity_milli"] - returned:
        raise ac.ValidationError("Retur paket melebihi kuantitas asal yang belum diretur.")
    allocations = []
    for line in conn.execute(
        "SELECT * FROM inventory_bundle_issue_lines WHERE issue_id=? ORDER BY id", (issue_id,)
    ):
        before_qty = line["quantity_milli"] * returned
        after_qty = line["quantity_milli"] * (returned + quantity_milli)
        if before_qty % issue["quantity_milli"] or after_qty % issue["quantity_milli"]:
            raise ac.ValidationError(
                "Retur paket memerlukan pecahan komponen lebih kecil dari 0,001; pilih kuantitas yang tepat."
            )
        quantity = (after_qty - before_qty) // issue["quantity_milli"]
        before_cost = int(
            (Decimal(line["cost_minor"]) * returned / issue["quantity_milli"]).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
        after_cost = int(
            (Decimal(line["cost_minor"]) * (returned + quantity_milli) / issue["quantity_milli"]).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
        allocations.append((line, quantity, after_cost - before_cost))
    total = sum(item[2] for item in allocations)
    return_id = uid()
    conn.execute(
        "INSERT INTO inventory_bundle_returns VALUES(?,?,?,?,?,?,?,?)",
        (return_id, issue_id, document_id, line_key, quantity_milli, total, effective, now()),
    )
    for index, (line, quantity, cost) in enumerate(allocations):
        movement = receive_stock(
            conn,
            line["product_id"],
            issue["warehouse_id"],
            quantity,
            cost,
            effective,
            document_id,
            f"bundle-return-{return_id}-{index}",
        )
        conn.execute(
            "INSERT INTO inventory_bundle_return_lines VALUES(?,?,?,?,?,?,?,?,?)",
            (
                uid(),
                return_id,
                line["id"],
                line["product_id"],
                quantity,
                cost,
                line["inventory_account_id"],
                line["cogs_account_id"],
                movement,
            ),
        )
    audit(
        conn,
        source["created_by"],
        "inventory.bundle_return",
        "document",
        document_id,
        {"return_id": return_id, "issue_id": issue_id, "cost_minor": total},
    )
    return _bundle_return_result(conn, return_id)


def reverse_bundle_return(
    conn: sqlite3.Connection, return_id: str, effective_date: str, document_id: str, line_key: str
) -> dict[str, Any]:
    _write_transaction(conn)
    effective = ac.iso_date(effective_date)
    previous = conn.execute(
        "SELECT * FROM inventory_bundle_return_reversals WHERE document_id=? AND line_key=?",
        (document_id, line_key),
    ).fetchone()
    if previous:
        if previous["return_id"] != return_id or previous["effective_date"] != effective:
            raise ac.ValidationError("Identitas pembalik retur paket dipakai dengan isi berbeda.")
        return _bundle_return_result(conn, return_id)
    original = _bundle_return_result(conn, return_id)
    if conn.execute(
        "SELECT 1 FROM inventory_bundle_return_reversals WHERE return_id=?", (return_id,)
    ).fetchone():
        raise ac.ValidationError("Retur paket sudah dibalik.")
    source = conn.execute("SELECT * FROM documents WHERE id=? AND status='posted'", (document_id,)).fetchone()
    if not source or source["effective_date"] != effective or effective < original["effective_date"]:
        raise ac.ValidationError("Sumber atau tanggal pembalik retur paket tidak valid.")
    ac.assert_open(conn, effective)
    issue = conn.execute(
        "SELECT * FROM inventory_bundle_issues WHERE id=?", (original["issue_id"],)
    ).fetchone()
    for line in original["allocations"]:
        latest = conn.execute(
            "SELECT id FROM inventory_movements WHERE product_id=? AND warehouse_id=? ORDER BY rowid DESC LIMIT 1",
            (line["product_id"], issue["warehouse_id"]),
        ).fetchone()
        if not latest or latest[0] != line["movement_id"]:
            raise ac.ValidationError(
                "Ada mutasi sesudah retur paket; pembalik memerlukan restatement historis yang belum tersedia."
            )
    for index, line in enumerate(original["allocations"]):
        component_key = f"bundle-return-reversal-{return_id}-{index}"
        state, source_doc, operation = _prepare(
            conn,
            line["product_id"],
            issue["warehouse_id"],
            line["quantity_milli"],
            effective,
            document_id,
            component_key,
        )
        _record(
            conn,
            state,
            "out",
            line["quantity_milli"],
            line["cost_minor"],
            effective,
            source_doc,
            operation,
            component_key,
        )
    conn.execute(
        "INSERT INTO inventory_bundle_return_reversals VALUES(?,?,?,?,?,?)",
        (uid(), return_id, document_id, line_key, effective, now()),
    )
    audit(
        conn,
        source["created_by"],
        "inventory.bundle_return_reversed",
        "document",
        document_id,
        {"return_id": return_id},
    )
    return original
