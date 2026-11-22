"""Typed company policy, notification preferences and safe COA mappings.

Defaults are Lajur's local policy, never inferred source toggle states. Calls use
an already authorized company connection; no tenant selector or network access.
"""

from __future__ import annotations

import copy
import json
import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration as cfg
from .db import audit, now, transaction, uid
from .security import AccessDenied, require_role

# field: visible label, local default, behavior (presentation != validation).
TRADE_FIELDS: dict[str, tuple[str, bool, str]] = {
    "allow_discount": ("Diskon diizinkan", True, "validation"),
    "enable_quote": ("Penawaran diaktifkan", True, "validation"),
    "enable_order": ("Pemesanan diaktifkan", True, "validation"),
    "enable_delivery": ("Pengiriman diaktifkan", True, "validation"),
    "lock_price": ("Harga produk tidak bisa diubah", False, "validation"),
    "lock_source_price": ("Kunci harga dari penawaran", False, "validation"),
    "default_tax_inclusive": ("Default harga termasuk pajak", False, "default"),
    "show_reference": ("Tampilkan Referensi", True, "presentation"),
    "require_reference": ("Referensi wajib diisi", False, "validation"),
    "multiline_reference": ("Multiline Referensi", True, "validation"),
    "show_tag": ("Tampilkan Tag", True, "presentation"),
    "require_tag": ("Input Tag wajib diisi", False, "validation"),
    "show_tax": ("Tampilkan kolom pajak", True, "presentation"),
    "show_due_date": ("Tampilkan jatuh tempo", True, "presentation"),
    "show_shipping": ("Tampilkan biaya pengiriman", True, "presentation"),
    "show_withholding": ("Tampilkan pemotongan", True, "presentation"),
    "show_warehouse": ("Tampilkan Gudang", True, "presentation"),
    "show_description": ("Tampilkan deskripsi", True, "presentation"),
    "allow_duplicates": ("Duplikat Produk dalam Item", True, "validation"),
    "block_overdue": (
        "Tolak transaksi baru jika kontak memiliki tagihan lewat jatuh tempo",
        False,
        "validation",
    ),
    "allow_future_date": ("Izinkan transaksi tanggal masa depan", True, "validation"),
    "invoice_from_delivery": ("Tagihan hanya bisa dibuat dari pengiriman", False, "validation"),
    "order_from_quote": ("Pemesanan hanya bisa dibuat dari penawaran", False, "validation"),
    "default_source_date": ("Default tanggal sama dengan transaksi asal", False, "default"),
}
SALE_FIELDS = {
    **TRADE_FIELDS,
    "require_sales": ("Sales Person wajib diisi", False, "validation"),
    "require_tax": ("Input pajak wajib diisi", False, "validation"),
}
PRODUCT_FIELDS = {
    "update_sale_quote_order": (
        "Sertakan penawaran/pesanan dalam pembaruan harga jual otomatis",
        False,
        "default",
    ),
    "update_purchase_quote_order": (
        "Sertakan penawaran/pesanan dalam pembaruan harga beli otomatis",
        False,
        "default",
    ),
    "require_conversion_tag": ("Tag wajib untuk konversi produk baru", False, "validation"),
    "update_sale_default": (
        "Perbarui harga jual default dari invoice penjualan baru (neto, pajak eksklusif)",
        False,
        "default",
    ),
    "update_purchase_default": (
        "Perbarui harga beli default dari invoice pembelian baru (neto, pajak eksklusif)",
        False,
        "default",
    ),
    "unique_name": ("Nama produk unik", False, "validation"),
    "default_track_stock": ("Lacak stok secara default untuk produk baru", False, "default"),
    "reject_new_buy_above_sale": (
        "Tolak produk baru jika harga beli default lebih tinggi dari harga jual",
        False,
        "validation",
    ),
}
INVENTORY_FIELDS = {
    "require_adjustment_tag": ("Tag wajib untuk penyesuaian stok", False, "validation"),
    "material_enabled": ("Aktifkan permintaan dan pengeluaran material", True, "validation"),
    "material_requests_draft": ("Simpan permintaan baru sebagai draf", False, "default"),
}
NOTIFICATION_EVENTS = dict(cfg.EVENTS)
MAPPING_ROLES: dict[str, tuple[str, str]] = {
    "revenue": ("Pendapatan penjualan", "revenue"),
    "expense": ("Beban pembelian jasa", "expense"),
    "receivable": ("Piutang kontak default", "asset"),
    "payable": ("Utang kontak default", "liability"),
    "inventory": ("Persediaan", "asset"),
    "cogs": ("Harga pokok penjualan", "expense"),
    "grni": ("Penerimaan belum ditagih", "liability"),
    "customer_advance": ("Uang muka pelanggan", "liability"),
    "supplier_advance": ("Uang muka pemasok", "asset"),
    "tax_input": ("Pajak masukan", "asset"),
    "tax_output": ("Pajak keluaran", "liability"),
    "capital": ("Ekuitas saldo awal default", "equity"),
}


def boolean(value: Any) -> bool:
    if type(value) is bool:
        return value
    if value in ("1", "true", "on"):
        return True
    if value in ("0", "false", "", None):
        return False
    raise ac.ValidationError("Nilai kebijakan harus boolean.")


def fields(section: str) -> dict[str, tuple[str, bool, str]]:
    if section == "sale":
        return SALE_FIELDS
    if section == "purchase":
        return TRADE_FIELDS
    if section == "product":
        return PRODUCT_FIELDS
    if section == "inventory":
        return INVENTORY_FIELDS
    raise ac.ValidationError("Bagian kebijakan belum memiliki mesin penerapan lokal.")


def settings(conn: sqlite3.Connection, section: str) -> dict[str, Any]:
    defaults = {key: definition[1] for key, definition in fields(section).items()}
    row = conn.execute("SELECT * FROM company_policy_settings WHERE section=?", (section,)).fetchone()
    return {
        "section": section,
        "revision": row["revision"] if row else 0,
        "values": {**defaults, **(json.loads(row["values_json"]) if row else {})},
        "defaults_provenance": "local_policy_not_verified_source_defaults",
    }


def _revision(data: dict[str, Any], current: int) -> None:
    if str(data.get("revision")) != str(current):
        raise ac.ValidationError(
            "Kebijakan berubah. Muat ulang sebelum menyimpan; perubahan lama tidak ditimpa."
        )


def _save(
    conn: sqlite3.Connection, actor: sqlite3.Row, section: str, values: dict[str, Any], current: int
) -> str:
    revision = current + 1
    snapshot = {"section": section, "revision": revision, "values": values}
    conn.execute(
        "INSERT INTO company_policy_settings VALUES(?,?,?,?,?) ON CONFLICT(section) DO UPDATE SET revision=excluded.revision,values_json=excluded.values_json,updated_by=excluded.updated_by,updated_at=excluded.updated_at",
        (section, revision, json.dumps(values, sort_keys=True), actor["id"], now()),
    )
    version = uid()
    conn.execute(
        "INSERT INTO company_policy_versions VALUES(?,?,?,?,?,?)",
        (version, section, revision, json.dumps(snapshot, sort_keys=True), actor["id"], now()),
    )
    audit(conn, actor["id"], "policy.updated", "company_policy", version, snapshot)
    return version


def _no_tenant(data: dict[str, Any]) -> None:
    if any(
        key in data
        for key in {"company_id", "tenant_id", "company", "db_path", "database", "user_id", "actor_id"}
    ):
        raise ac.ValidationError("Perusahaan/pengguna kebijakan ditentukan sesi, bukan input.")


def save_settings(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _no_tenant(data)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "policy.save", key, data):
            return previous
        section = str(data.get("section", ""))
        definitions = fields(section)
        old = settings(conn, section)
        _revision(data, old["revision"])
        raw = data.get("values")
        if not isinstance(raw, dict) or set(raw) - set(definitions):
            raise ac.ValidationError("Field kebijakan belum didukung atau tidak dikenal.")
        values = {**old["values"], **{name: boolean(value) for name, value in raw.items()}}
        if section in {"sale", "purchase"} and (
            values["require_reference"]
            and not values["show_reference"]
            or values["require_tag"]
            and not values["show_tag"]
        ):
            raise ac.ValidationError("Field wajib harus tetap ditampilkan pada form.")
        if section == "sale" and values["require_tax"] and not values["show_tax"]:
            raise ac.ValidationError("Pajak wajib harus tetap ditampilkan pada form.")
        if section == "product":
            from .product_policy import rebuild

            rebuild(conn, values["unique_name"])
        version = _save(conn, actor, section, values, old["revision"])
        ac.remember(conn, actor, "policy.save", key, data, version)
        return version


def _reader(actor: sqlite3.Row) -> None:
    if not actor or not actor["active"] or actor["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan aktif diperlukan.")


def notification_preferences(conn: sqlite3.Connection, actor: sqlite3.Row) -> dict[str, Any]:
    _reader(actor)
    section = "notifications"
    row = conn.execute("SELECT * FROM company_policy_settings WHERE section=?", (section,)).fetchone()
    defaults: dict[str, Any] = {
        "local_inbox": True,
        "email_draft": False,
        "whatsapp_draft": False,
        "events": list(NOTIFICATION_EVENTS),
    }
    return {
        "section": section,
        "revision": row["revision"] if row else 0,
        "values": json.loads(row["values_json"]) if row else defaults,
        "delivery": "local_only",
        "source_label_parity": "unconfirmed",
    }


def save_notification_preferences(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor, "admin")
    _no_tenant(data)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "notification.preferences", key, data):
            return previous
        old = notification_preferences(conn, actor)
        _revision(data, old["revision"])
        raw = data.get("values")
        if not isinstance(raw, dict) or set(raw) - {"local_inbox", "email_draft", "whatsapp_draft", "events"}:
            raise ac.ValidationError(
                "Preferensi notifikasi tidak dikenal; pengiriman eksternal tidak tersedia."
            )
        events = raw.get("events", [])
        if (
            not isinstance(events, list)
            or any(not isinstance(event, str) for event in events)
            or len(events) != len(set(events))
            or set(events) - set(NOTIFICATION_EVENTS)
        ):
            raise ac.ValidationError("Pilih kejadian notifikasi lokal yang tersedia dan unik.")
        values = {
            name: boolean(raw.get(name, False)) for name in ["local_inbox", "email_draft", "whatsapp_draft"]
        } | {"events": sorted(events)}
        version = _save(conn, actor, old["section"], values, old["revision"])
        ac.remember(conn, actor, "notification.preferences", key, data, version)
        return version


def notification_enabled(
    conn: sqlite3.Connection, actor: sqlite3.Row, event: str, transport: str = "local_inbox"
) -> bool:
    prefs = notification_preferences(conn, actor)["values"]
    return (
        event in prefs["events"]
        and transport in {"local_inbox", "email_draft", "whatsapp_draft"}
        and prefs[transport]
    )


def prepare_trade_data(conn: sqlite3.Connection, side: str, kind: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Called only AFTER idempotent replay; never trust a supplied policy snapshot."""
    result = copy.deepcopy(raw)
    policy = settings(conn, side)
    rules = policy["values"]
    result["_business_policy"] = policy
    source = None
    if raw.get("source_id"):
        source = conn.execute(
            "SELECT * FROM trade_documents WHERE id=? AND side=?", (raw["source_id"], side)
        ).fetchone()
    if not rules.get("enable_" + kind, True):
        raise ac.ValidationError("Jenis transaksi dinonaktifkan oleh alur bisnis perusahaan.")
    if kind == "invoice" and rules["invoice_from_delivery"] and (not source or source["kind"] != "delivery"):
        raise ac.ValidationError("Tagihan harus berasal dari pengiriman menurut alur bisnis.")
    if kind == "order" and rules["order_from_quote"] and (not source or source["kind"] != "quote"):
        raise ac.ValidationError("Pemesanan harus berasal dari penawaran menurut alur bisnis.")
    if source and rules["default_source_date"] and not result.get("date"):
        result["date"] = source["effective_date"]
    if not rules["allow_future_date"] and ac.iso_date(result.get("date")) > date.today().isoformat():
        raise ac.ValidationError("Alur bisnis menolak tanggal masa depan.")
    for field in ["reference", "tag_ids", "tax"]:
        value = result.get(field)
        if field == "reference":
            value = str(value or "").strip()
        if rules.get("require_" + ("tag" if field == "tag_ids" else field)) and field != "tax" and not value:
            raise ac.ValidationError("Referensi/tag wajib menurut alur bisnis.")
    if not rules["multiline_reference"] and any(
        char in str(result.get("reference", "")) for char in ["\n", "\r"]
    ):
        raise ac.ValidationError("Referensi multiline dinonaktifkan.")
    if rules.get("require_sales") and not (
        str(result.get("sales_person") or "").strip() or result.get("sales_contact_id")
    ):
        raise ac.ValidationError("Sales Person wajib menurut alur bisnis.")
    if rules["block_overdue"] and result.get("contact_id"):
        # Effective document date is the accounting comparison basis, independent
        # of browser clock/timezone; existing payment/credit allocations respected.
        from . import trade

        for invoice in conn.execute(
            "SELECT id FROM trade_documents WHERE side=? AND contact_id=? AND kind='invoice' AND status='posted' AND due_date<?",
            (side, result["contact_id"], ac.iso_date(result.get("date"))),
        ):
            if trade.open_amount(conn, invoice["id"], ac.iso_date(result.get("date"))) > 0:
                raise ac.ValidationError(
                    "Kontak masih mempunyai tagihan lewat jatuh tempo yang belum dibayar."
                )
    source_meta = json.loads(source["metadata_json"]) if source else {}
    inherited_inclusive = source_meta.get("tax_inclusive") if source else None
    result["tax_inclusive"] = boolean(
        raw.get(
            "tax_inclusive",
            inherited_inclusive if inherited_inclusive is not None else rules["default_tax_inclusive"],
        )
    )
    seen = set()
    for item in result.get("lines") or []:
        if not isinstance(item, dict):
            raise ac.ValidationError("Baris produk tidak valid.")
        product_id = str(item.get("product_id", ""))
        if not rules["allow_duplicates"] and product_id in seen:
            raise ac.ValidationError("Produk duplikat dalam transaksi dinonaktifkan.")
        seen.add(product_id)
        if not rules["allow_discount"] and ac.money(item.get("discount", "0"), positive=False):
            raise ac.ValidationError("Diskon dinonaktifkan menurut alur bisnis.")
        if (
            rules.get("require_tax")
            and not item.get("tax_id")
            and re.fullmatch(r"0+(\.0+)?", str(item.get("tax_rate") or "0"))
        ):
            raise ac.ValidationError("Pajak per baris wajib diisi.")
        if rules["lock_price"] or rules["lock_source_price"] and source:
            product = cfg.get_master(conn, "products", product_id)
            if rules["lock_source_price"] and source:
                line = conn.execute(
                    "SELECT unit_price_minor FROM trade_lines WHERE id=? AND trade_document_id=?",
                    (item.get("source_line_id"), source["id"]),
                ).fetchone()
                if not line:
                    raise ac.ValidationError("Baris sumber diperlukan untuk penguncian harga sumber.")
                expected = line[0]
            elif side == "sale":
                expected = product["price_minor"]
            else:
                from .product_profiles import default_purchase_minor

                expected = default_purchase_minor(product["metadata"])
            if expected is None:
                raise ac.ValidationError(
                    "Harga beli default belum diisi pada produk untuk aturan kunci harga."
                )
            if ac.money(item.get("price"), positive=False) != expected:
                raise ac.ValidationError("Harga produk dikunci oleh alur bisnis.")
    return result


def mapping_catalog(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    result = []
    for role, (label, kind) in MAPPING_ROLES.items():
        account = conn.execute("SELECT * FROM accounts WHERE system_role=? AND active=1", (role,)).fetchone()
        used = bool(
            account
            and conn.execute(
                "SELECT 1 FROM journal_lines WHERE account_id=? LIMIT 1", (account["id"],)
            ).fetchone()
        )
        result.append(
            {
                "role": role,
                "label": label,
                "kind": kind,
                "account_id": account["id"] if account else "",
                "locked": used,
            }
        )
    return result


def save_account_mapping(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    _no_tenant(data)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "policy.account_mapping", key, data):
            return previous
        role = str(data.get("role", ""))
        if role not in MAPPING_ROLES:
            raise ac.ValidationError("Mapping akun belum didukung pada mesin posting.")
        section = "mapping:" + role
        version = conn.execute(
            "SELECT revision FROM company_policy_settings WHERE section=?", (section,)
        ).fetchone()
        revision = version[0] if version else 0
        _revision(data, revision)
        old = conn.execute("SELECT * FROM accounts WHERE system_role=?", (role,)).fetchone()
        target = ac.account(conn, str(data.get("account_id", "")), MAPPING_ROLES[role][1])
        if old and old["id"] == target["id"]:
            raise ac.ValidationError("Mapping akun tidak berubah.")
        if (
            target["system_role"]
            or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (target["id"],)).fetchone()
            or target["id"] in ac.subledger_control_accounts(conn)
        ):
            raise ac.ValidationError("Akun tujuan harus akun khusus tanpa peran/kontrol modul lain.")
        for identity in [target["id"], old["id"] if old else ""]:
            if conn.execute("SELECT 1 FROM journal_lines WHERE account_id=? LIMIT 1", (identity,)).fetchone():
                raise ac.ValidationError(
                    "Akun yang sudah digunakan jurnal tidak dapat dipetakan ulang; histori dan saldo tidak direklasifikasi diam-diam."
                )
        if old:
            conn.execute("UPDATE accounts SET system_role=NULL WHERE id=?", (old["id"],))
        conn.execute("UPDATE accounts SET system_role=? WHERE id=?", (role, target["id"]))
        result = _save(
            conn,
            actor,
            section,
            {"role": role, "account_id": target["id"], "previous_account_id": old["id"] if old else None},
            revision,
        )
        ac.remember(conn, actor, "policy.account_mapping", key, data, result)
        return result


def mapped_account(conn: sqlite3.Connection, role: str) -> str:
    if role not in MAPPING_ROLES:
        raise ac.ValidationError("Peran mapping tidak dikenal.")
    return ac.system_account(conn, role)


def guard_legacy_invoice(conn: sqlite3.Connection, contact_id: str = "") -> None:
    custom = (
        conn.execute(
            "SELECT receivable_account_id FROM contact_control_mappings WHERE contact_id=?", (contact_id,)
        ).fetchone()
        if contact_id
        else None
    )
    if (
        settings(conn, "sale")["revision"]
        or settings(conn, "product")["values"]["update_sale_default"]
        or custom
        and custom[0]
        and custom[0] != ac.system_account(conn, "receivable")
    ):
        raise ac.ValidationError(
            "Kebijakan penjualan perusahaan sudah dikonfigurasi. Buat transaksi melalui Penjualan agar pajak, pengaturan awal, dan validasi diterapkan lengkap; jalur Histori tagihan hanya untuk histori."
        )


def distribution_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM company_policy_settings WHERE section='distribution'").fetchone()
    return {
        "section": "distribution",
        "revision": row["revision"] if row else 0,
        "values": json.loads(row["values_json"]) if row else {"driver_account_id": ""},
        "operation_status": "plan_gated_not_activated",
    }


def save_distribution_settings(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor, "admin")
    _no_tenant(data)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "policy.distribution", key, data):
            return previous
        current = distribution_settings(conn)
        _revision(data, current["revision"])
        raw = data.get("values")
        if not isinstance(raw, dict) or set(raw) != {"driver_account_id"}:
            raise ac.ValidationError(
                "Hanya pilihan akun yang ditampilkan untuk driver yang telah terverifikasi; operasi Distribusi tetap gated."
            )
        identity = str(raw["driver_account_id"] or "")
        if identity:
            ac.account(conn, identity)
        version = _save(conn, actor, "distribution", {"driver_account_id": identity}, current["revision"])
        ac.remember(conn, actor, "policy.distribution", key, data, version)
        return version
