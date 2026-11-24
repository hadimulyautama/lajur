"""Typed, versioned company-local configuration and inert document templates.

The caller supplies an authorized company-local connection; this module never opens
another company database or accepts a company selector in a payload.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any

from . import accounting as ac
from .db import audit, now, transaction, uid
from .security import require_role

KINDS = {
    "term": "Termin pembayaran",
    "payment_method": "Metode pembayaran (catatan)",
    "tax": "Pajak",
    "fee": "Biaya transaksi",
    "unit": "Satuan",
    "shipping": "Ekspedisi",
    "tag": "Tag",
    "custom_field": "Custom field",
    "commission": "Komisi sales",
    "variant": "Varian produk",
    "modifier": "Modifier produk",
    "numbering": "Penomoran dokumen",
    "business_rule": "Aturan alur bisnis",
    "reminder": "Pengingat lokal",
    "translation": "Label dokumen",
    "report_layout": "Layout laporan",
    "barcode_layout": "Layout label barcode",
}
MASTER_KINDS = {"accounts", "contacts", "products"}
EVENTS = [
    ("spend", "Kirim Dana"),
    ("receive", "Terima Dana"),
    ("expense_payment", "Pembayaran Biaya"),
    ("purchase_payment", "Pembayaran Pembelian"),
    ("invoice_payment", "Pembayaran Tagihan"),
    ("purchase_order", "Pesanan Pembelian"),
    ("order_payment", "Pembayaran Pemesanan"),
    ("purchase_order_payment", "Pembayaran Pesanan Pembelian"),
    ("payment_summary", "Rekap Pembayaran"),
    ("purchase_invoice", "Tagihan Pembelian"),
    ("quote", "Penawaran"),
    ("invoice", "Tagihan"),
    ("order", "Pemesanan"),
    ("purchase_quote", "Penawaran Pembelian"),
    ("delivery", "Pengiriman"),
    ("purchase_delivery", "Pengiriman Pembelian"),
]
LAYOUTS = [
    ("purchase_return", "Retur Pembelian"),
    ("purchase_return_delivery", "Surat Jalan Retur Pembelian"),
    ("receipt", "Kuitansi"),
    ("cash", "Kirim/Terima Dana"),
    ("tax_invoice", "Faktur Pajak"),
    ("transfer", "Transfer Dana"),
    ("shipping_label", "Label Pengiriman"),
    ("goods_receipt", "Bukti Terima Barang"),
    ("payment_summary", "Rekap Pembayaran"),
    ("expense", "Biaya"),
    ("manual", "Jurnal Umum"),
    ("warehouse_transfer", "Transfer Gudang"),
    ("payable", "Hutang"),
    ("receivable", "Piutang"),
    ("receivable_payment", "Terima Pembayaran Piutang"),
    ("production", "Perintah Produksi"),
    ("stock_adjustment", "Penyesuaian Stok"),
    ("material_request", "Permintaan Material"),
    ("material_issue", "Pengeluaran Material"),
    ("asset_label", "Label Aset Tetap"),
    ("document_receipt", "Tanda Terima Dokumen"),
    ("invoice", "Faktur Penjualan"),
    ("invoice_alternative", "Faktur Penjualan Alternatif"),
    ("combined_sale", "Gabungan Faktur Penjualan"),
    ("delivery", "Surat Jalan"),
    ("order", "Pemesanan"),
    ("order_alternative", "Order Alternatif"),
    ("quote", "Penawaran"),
    ("return", "Retur"),
    ("return_delivery", "Surat Jalan Retur"),
    ("purchase_invoice", "Faktur Pembelian"),
    ("combined_purchase", "Gabungan Faktur Pembelian"),
    ("purchase_order", "Pesanan Pembelian"),
    ("purchase_quote", "Penawaran Pembelian"),
]
PLACEHOLDERS = {
    "company_name",
    "contact_name",
    "document_number",
    "document_date",
    "due_date",
    "total",
    "description",
    "reference",
    "items",
    "paid",
    "remaining",
    "document_title",
    "currency",
    "document_status",
    "subtotal",
    "tax",
    "shipping",
    "withholding",
    "discount",
}
INTEGRATIONS = [
    {
        "code": code,
        "name": name,
        "status": "authorization_required",
        "reason": (
            "Informasi paket sumber saja. Tidak melakukan pembayaran, upgrade Kledo, atau menyiapkan billing SaaS Lajur; tindakan eksternal memerlukan otorisasi terpisah."
            if code == "billing"
            else "Konfigurasi lokal Distribusi terpisah dari lima operasi Champion yang gated. Tidak mengaktifkan Zap atau mengirim data eksternal."
            if code == "zap"
            else "Aktivasi eksternal, kredensial dan pengiriman belum diizinkan. Tidak ada token disimpan atau koneksi dijalankan."
        ),
    }
    for code, name in [
        ("marketplace", "Marketplace"),
        ("ecsys", "Ecsys"),
        ("shopify", "Shopify"),
        ("payment", "Payment Connect"),
        ("slack", "Slack"),
        ("discord", "Discord"),
        ("webhook", "Webhook"),
        ("api", "API Key"),
        ("zap", "Zap / Distribusi — aktivasi eksternal"),
        ("billing", "Billing / Upgrade paket sumber — informasi saja"),
    ]
]


def _bool(value: Any) -> bool:
    if value in (True, 1, "1", "true", "on"):
        return True
    if value in (False, 0, "0", "false", "", None):
        return False
    raise ac.ValidationError("Nilai boolean tidak valid.")


def _integer(value: Any, label: str, low: int, high: int) -> int:
    raw = str(value)
    if not re.fullmatch(rf"\d{{1,{len(str(high))}}}", raw) or not low <= int(raw) <= high:
        raise ac.ValidationError(f"{label} harus bilangan bulat {low}–{high}.")
    return int(raw)


def _decimal(value: Any, label: str, low: str = "0", high: str = "100", scale: int = 4) -> str:
    raw = str(value).strip()
    if not re.fullmatch(rf"\d{{1,10}}(\.\d{{1,{scale}}})?", raw):
        raise ac.ValidationError(f"{label} harus desimal positif, maksimal {scale} angka pecahan.")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        raise ac.ValidationError(f"{label} tidak valid.") from None
    if not Decimal(low) <= number <= Decimal(high):
        raise ac.ValidationError(f"{label} di luar batas {low}–{high}.")
    return format(number.normalize(), "f")


def _choice(value: Any, allowed: set[str], label: str) -> str:
    result = str(value)
    if result not in allowed:
        raise ac.ValidationError(f"{label} tidak valid.")
    return result


def _attrs(data: dict[str, Any]) -> dict[str, Any]:
    value = data.get("attributes", {})
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            raise ac.ValidationError("Atribut harus JSON objek yang valid.") from None
    if not isinstance(value, dict) or len(json.dumps(value)) > 20000:
        raise ac.ValidationError("Atribut harus objek JSON maksimal 20 KB.")
    return value


def _reference(conn: sqlite3.Connection, record_id: Any, kind: str, optional: bool = False) -> str:
    if not record_id and optional:
        return ""
    row = conn.execute(
        "SELECT id FROM configuration_records WHERE id=? AND kind=? AND active=1", (str(record_id), kind)
    ).fetchone()
    if not row:
        raise ac.ValidationError(f"Referensi {KINDS[kind]} tidak tersedia pada perusahaan ini.")
    return str(row["id"])


def tax_account(conn: sqlite3.Connection, account_id: str, kind: str | None = None) -> sqlite3.Row:
    """Tax postings may not move a bank or another domain's subsidiary balance.

    Rechecked at posting time: an old definition or frozen source selection can
    outlive an account becoming registered as a control in another module.
    """
    account = ac.account(conn, account_id, kind)
    if (
        account["kind"] not in {"asset", "liability"}
        or account["system_role"] not in {None, "tax_input", "tax_output"}
        or account_id in ac.subledger_control_accounts(conn)
        or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (account_id,)).fetchone()
    ):
        raise ac.ValidationError(
            "Pajak harus memakai akun pajak aset/liabilitas khusus, bukan rekening bank atau akun kontrol subledger."
        )
    return account


def validate_attributes(conn: sqlite3.Connection, kind: str, attributes: dict[str, Any]) -> dict[str, Any]:
    a = attributes
    if kind == "term":
        return {"days": _integer(a.get("days", 0), "Hari termin", 0, 3650)}
    if kind == "payment_method":
        return {
            "category": _choice(
                a.get("category", "transfer"), {"cash", "transfer", "card", "giro", "other"}, "Jenis metode"
            ),
            "note": ac.text(a.get("note", ""), "Catatan metode", 500, False),
        }
    if kind == "tax":
        account_id = str(a.get("account_id", ""))
        input_id, output_id = str(a.get("input_account_id") or ""), str(a.get("output_account_id") or "")
        if account_id:
            account = tax_account(conn, account_id)
            if account["kind"] == "asset" and not input_id:
                input_id = account_id
            if account["kind"] == "liability" and not output_id:
                output_id = account_id
        if input_id:
            tax_account(conn, input_id, "asset")
        if output_id:
            tax_account(conn, output_id, "liability")
        scope = _choice(a.get("scope", "both"), {"sale", "purchase", "both", "withholding"}, "Lingkup pajak")
        if (
            not input_id
            and not output_id
            or scope == "sale"
            and not output_id
            or scope == "purchase"
            and not input_id
        ):
            raise ac.ValidationError(
                "Lengkapi mapping pajak keluaran (liabilitas) untuk penjualan dan masukan (aset) untuk pembelian sesuai lingkupnya."
            )
        return {
            "rate": _decimal(a.get("rate", "0"), "Tarif pajak"),
            "scope": scope,
            "account_id": account_id,
            "input_account_id": input_id,
            "output_account_id": output_id,
        }
    if kind in {"fee", "commission"}:
        mode = _choice(a.get("mode", "percentage"), {"percentage", "fixed"}, "Metode")
        value = (
            _decimal(a.get("value", "0"), "Persentase")
            if mode == "percentage"
            else format(Decimal(ac.money(a.get("value", "0"), positive=False)) / 100, "f")
        )
        result: dict[str, Any] = {"mode": mode, "value": value}
        if kind == "commission":
            result["basis"] = _choice(a.get("basis", "revenue"), {"revenue", "gross_profit"}, "Dasar komisi")
        if a.get("account_id"):
            result["account_id"] = ac.account(conn, str(a["account_id"]), "expense")["id"]
        return result
    if kind == "unit":
        return {
            "symbol": ac.text(a.get("symbol", "unit"), "Simbol", 20),
            "base_unit_id": _reference(conn, a.get("base_unit_id"), "unit", True),
            "multiplier": _decimal(a.get("multiplier", "1"), "Konversi satuan", "0.000001", "1000000000", 6),
        }
    if kind == "shipping":
        return {
            "service": ac.text(a.get("service", "Reguler"), "Layanan", 100),
            "phone": ac.text(a.get("phone", ""), "Telepon", 50, False),
        }
    if kind == "tag":
        color = str(a.get("color", "#16624b"))
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ac.ValidationError("Warna harus format #RRGGBB.")
        return {"color": color.lower()}
    if kind == "custom_field":
        field_type = _choice(
            a.get("field_type", "text"), {"text", "number", "date", "boolean", "select"}, "Tipe field"
        )
        result = {
            "entity": _choice(
                a.get("entity", "invoice"),
                {"invoice", "order", "quote", "delivery", "purchase", "contact", "product", "expense"},
                "Entitas",
            ),
            "field_type": field_type,
            "required": _bool(a.get("required", False)),
        }
        if field_type == "select":
            result["options"] = _options(a.get("options", []))
        return result
    if kind in {"variant", "modifier"}:
        return {
            "options": _options(a.get("options", [])),
            "required": _bool(a.get("required", False)),
            "multiple": _bool(a.get("multiple", False)),
        }
    if kind == "numbering":
        prefix = ac.text(a.get("prefix", "DOC"), "Awalan", 24)
        if not re.fullmatch(r"[A-Za-z0-9/_-]+", prefix):
            raise ac.ValidationError("Awalan nomor hanya huruf, angka, /, _ atau -.")
        return {
            "document_kind": _choice(
                a.get("document_kind", "invoice"),
                {
                    "invoice",
                    "payment",
                    "expense",
                    "manual",
                    "reversal",
                    "opening",
                    "sale_invoice",
                    "purchase_invoice",
                    "sale_order",
                    "purchase_order",
                    "sale_quote",
                    "purchase_quote",
                    "sale_delivery",
                    "purchase_delivery",
                },
                "Jenis dokumen",
            ),
            "prefix": prefix,
            "padding": _integer(a.get("padding", 5), "Panjang nomor", 3, 12),
        }
    if kind == "business_rule":
        return {
            "entity": _choice(
                a.get("entity", "sale"), {"sale", "purchase", "expense", "contact", "product"}, "Entitas"
            ),
            "allow_future_date": _bool(a.get("allow_future_date", True)),
            "require_reference": _bool(a.get("require_reference", False)),
            "require_tag": _bool(a.get("require_tag", False)),
            "max_backdate_days": _integer(
                a.get("max_backdate_days", 36500), "Batas mundur tanggal", 0, 36500
            ),
        }
    if kind == "reminder":
        return {
            "event": _choice(a.get("event", "due_date"), {"due_date", "birthday"}, "Peristiwa"),
            "days_before": _integer(a.get("days_before", 0), "Hari sebelum", 0, 365),
            "enabled": _bool(a.get("enabled", True)),
            "delivery": "local_only",
        }
    if kind == "translation":
        key = _choice(
            a.get("key", "document_title"),
            {"document_title", "contact", "date", "due_date", "total", "description", "signature"},
            "Kunci label",
        )
        return {"key": key, "value": ac.text(a.get("value", ""), "Terjemahan", 100)}
    if kind in {"report_layout", "barcode_layout"}:
        return {
            "heading": ac.text(a.get("heading", "Laporan"), "Judul", 200),
            "footer": ac.text(a.get("footer", ""), "Footer", 500, False),
            "compact": _bool(a.get("compact", False)),
            "orientation": _choice(a.get("orientation", "portrait"), {"portrait", "landscape"}, "Orientasi"),
        }
    raise ac.ValidationError("Jenis pengaturan tidak tersedia.")


def _options(value: Any) -> list[str]:
    if isinstance(value, str):
        value = value.splitlines()
    if not isinstance(value, list) or not 1 <= len(value) <= 50:
        raise ac.ValidationError("Opsi harus 1–50 nilai.")
    result = [ac.text(x, "Opsi", 100) for x in value]
    if len(set(result)) != len(result):
        raise ac.ValidationError("Opsi tidak boleh duplikat.")
    return result


def get_record(conn: sqlite3.Connection, record_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM configuration_records WHERE id=?", (record_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Pengaturan tidak ditemukan pada perusahaan ini.")
    result = dict(row)
    result["attributes"] = json.loads(result["attributes_json"])
    return result


def list_records(
    conn: sqlite3.Connection, kind: str | None = None, include_archived: bool = False
) -> list[dict[str, Any]]:
    if kind and kind not in KINDS:
        raise ac.ValidationError("Jenis pengaturan tidak tersedia.")
    return [
        get_record(conn, row[0])
        for row in conn.execute(
            "SELECT id FROM configuration_records WHERE (? IS NULL OR kind=?) AND (? OR active=1) ORDER BY kind,name",
            (kind, kind, include_archived),
        )
    ]


def _save_version(conn: sqlite3.Connection, actor: sqlite3.Row, record_id: str) -> None:
    row = get_record(conn, record_id)
    conn.execute(
        "INSERT INTO configuration_versions VALUES(?,?,?,?,?,?)",
        (uid(), record_id, row["revision"], json.dumps(row, sort_keys=True), actor["id"], now()),
    )


def create_record(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "configuration.create", key, data):
            return result
        kind = _choice(data.get("kind", ""), set(KINDS), "Jenis pengaturan")
        attrs = validate_attributes(conn, kind, _attrs(data))
        _unique_numbering(conn, kind, attrs)
        record_id = uid()
        conn.execute(
            "INSERT INTO configuration_records VALUES(?,?,?,?,?,1,1,?,?,?)",
            (
                record_id,
                kind,
                ac.text(data.get("code", ""), "Kode", 40),
                ac.text(data.get("name", ""), "Nama"),
                json.dumps(attrs, sort_keys=True),
                now(),
                now(),
                actor["id"],
            ),
        )
        _save_version(conn, actor, record_id)
        audit(conn, actor["id"], "configuration.created", "configuration", record_id, {"kind": kind})
        ac.remember(conn, actor, "configuration.create", key, data, record_id)
        return record_id


def update_record(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "configuration.update", key, data):
            return result
        record_id = str(data.get("id", ""))
        old = get_record(conn, record_id)
        if not old["active"]:
            raise ac.ValidationError("Pengaturan arsip tidak dapat diubah.")
        _check_revision(data, old["revision"])
        if data.get("kind", old["kind"]) != old["kind"]:
            raise ac.ValidationError("Jenis pengaturan tidak dapat diubah.")
        attrs = validate_attributes(conn, old["kind"], _attrs(data))
        _unique_numbering(conn, old["kind"], attrs, record_id)
        if attrs.get("base_unit_id") == record_id:
            raise ac.ValidationError("Satuan tidak dapat merujuk dirinya sendiri.")
        if old["kind"] == "unit" and attrs.get("base_unit_id"):
            seen = {record_id}
            base = str(attrs["base_unit_id"])
            while base:
                if base in seen:
                    raise ac.ValidationError("Konversi satuan tidak boleh membentuk siklus.")
                seen.add(base)
                base = str(get_record(conn, base)["attributes"].get("base_unit_id", ""))
        conn.execute(
            "UPDATE configuration_records SET name=?,attributes_json=?,revision=revision+1,updated_at=? WHERE id=?",
            (
                ac.text(data.get("name", old["name"]), "Nama"),
                json.dumps(attrs, sort_keys=True),
                now(),
                record_id,
            ),
        )
        _save_version(conn, actor, record_id)
        audit(
            conn,
            actor["id"],
            "configuration.updated",
            "configuration",
            record_id,
            {"revision": old["revision"] + 1},
        )
        ac.remember(conn, actor, "configuration.update", key, data, record_id)
        return record_id


def _check_revision(data: dict[str, Any], expected: int) -> None:
    if "revision" in data and str(data["revision"]) != str(expected):
        raise ac.ValidationError("Data sudah berubah. Muat ulang sebelum menyimpan.")


def _unique_numbering(
    conn: sqlite3.Connection, kind: str, attrs: dict[str, Any], record_id: str = ""
) -> None:
    if kind == "numbering":
        for record in list_records(conn, "numbering"):
            if record["id"] != record_id and record["attributes"]["document_kind"] == attrs["document_kind"]:
                raise ac.ValidationError("Aturan penomoran aktif untuk jenis dokumen ini sudah ada.")


def archive_record(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "configuration.archive", key, data):
            return result
        record_id = str(data.get("id", ""))
        old = get_record(conn, record_id)
        _check_revision(data, old["revision"])
        for row in list_records(conn):
            if row["id"] != record_id and row["attributes"].get("base_unit_id") == record_id:
                raise ac.ValidationError("Satuan masih dipakai konversi lain.")
        if not old["active"]:
            raise ac.ValidationError("Pengaturan sudah diarsipkan.")
        conn.execute(
            "UPDATE configuration_records SET active=0,revision=revision+1,updated_at=? WHERE id=?",
            (now(), record_id),
        )
        _save_version(conn, actor, record_id)
        audit(conn, actor["id"], "configuration.archived", "configuration", record_id, {"kind": old["kind"]})
        ac.remember(conn, actor, "configuration.archive", key, data, record_id)
        return record_id


def master_is_active(conn: sqlite3.Connection, kind: str, record_id: str) -> bool:
    if kind not in MASTER_KINDS:
        return False
    row = conn.execute(f'SELECT * FROM "{kind}" WHERE id=?', (record_id,)).fetchone()  # noqa: S608 — fixed allowlist.
    if not row or (kind == "accounts" and not row["active"]):
        return False
    extension = conn.execute(
        "SELECT active FROM master_extensions WHERE entity_kind=? AND entity_id=?", (kind, record_id)
    ).fetchone()
    return not extension or bool(extension[0])


def assert_master_active(conn: sqlite3.Connection, kind: str, record_id: str) -> None:
    if not master_is_active(conn, kind, record_id):
        raise ac.ValidationError("Data master tidak aktif atau tidak tersedia pada perusahaan ini.")


def get_master(conn: sqlite3.Connection, kind: str, record_id: str) -> dict[str, Any]:
    if kind not in MASTER_KINDS:
        raise ac.ValidationError("Jenis master tidak tersedia.")
    row = conn.execute(f'SELECT * FROM "{kind}" WHERE id=?', (record_id,)).fetchone()  # noqa: S608 — fixed allowlist.
    if not row:
        raise ac.ValidationError("Master tidak ditemukan pada perusahaan ini.")
    result = dict(row)
    ext = conn.execute(
        "SELECT * FROM master_extensions WHERE entity_kind=? AND entity_id=?", (kind, record_id)
    ).fetchone()
    result["metadata"] = json.loads(ext["metadata_json"]) if ext else {}
    result["revision"] = ext["revision"] if ext else 0
    result["active"] = (bool(ext["active"]) if ext else True) and (
        bool(row["active"]) if kind == "accounts" else True
    )
    return result


def _referenced(conn: sqlite3.Connection, target_table: str, record_id: str) -> bool:
    for table_row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall():
        table_name = str(table_row[0]).replace('"', '""')
        if target_table == "products" and table_name == "product_name_claims":
            # A rebuildable uniqueness index is not business/stock usage.
            continue
        for fk in conn.execute(f'PRAGMA foreign_key_list("{table_name}")'):  # noqa: S608 — schema identifier, quoted.
            if fk["table"] == target_table:
                column = str(fk["from"]).replace('"', '""')
                if conn.execute(
                    f'SELECT 1 FROM "{table_name}" WHERE "{column}"=? LIMIT 1',  # noqa: S608 — schema identifiers, quoted.
                    (record_id,),
                ).fetchone():
                    return True
    if target_table == "accounts":
        if any(
            any(
                value == record_id
                for key, value in record["attributes"].items()
                if key.endswith("account_id")
            )
            for record in list_records(conn)
        ):
            return True
    return False


def _master_snapshot(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    record_id: str,
    metadata: dict[str, Any],
    active: bool,
) -> None:
    old = get_master(conn, kind, record_id)
    revision = old["revision"] + 1
    conn.execute(
        "INSERT INTO master_extensions VALUES(?,?,?,?,?) ON CONFLICT(entity_kind,entity_id) DO UPDATE SET active=excluded.active,metadata_json=excluded.metadata_json,revision=excluded.revision",
        (kind, record_id, int(active), json.dumps(metadata, sort_keys=True), revision),
    )
    snapshot = get_master(conn, kind, record_id)
    conn.execute(
        "INSERT INTO master_versions VALUES(?,?,?,?,?,?,?)",
        (uid(), kind, record_id, revision, json.dumps(snapshot, sort_keys=True), actor["id"], now()),
    )


def update_master(
    conn: sqlite3.Connection, actor: sqlite3.Row, kind: str, record_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    request = {**data, "entity_kind": kind, "entity_id": record_id}
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.update", key, request):
            return result
        old = get_master(conn, kind, record_id)
        if not old["active"]:
            raise ac.ValidationError("Master yang diarsipkan tidak dapat diubah.")
        _check_revision(data, old["revision"])
        name = ac.text(data.get("name", old["name"]), "Nama")
        metadata = _validate_metadata(conn, kind, data.get("metadata", old["metadata"]))
        if kind == "products" and "purchase_price" in data:
            from .product_profiles import purchase_price

            default_purchase = purchase_price(data["purchase_price"])
            if default_purchase is None:
                metadata.pop("purchase_price_minor", None)
            else:
                metadata["purchase_price_minor"] = default_purchase
        elif (
            kind == "products"
            and "purchase_price_minor" not in metadata
            and "purchase_price_minor" in old["metadata"]
        ):
            # Older callers may replace ordinary metadata without knowing the
            # new typed price field. Only explicit typed blank clears a default.
            metadata["purchase_price_minor"] = old["metadata"]["purchase_price_minor"]
        conn.execute(
            "INSERT OR IGNORE INTO master_versions VALUES(?,?,?,?,?,?,?)",
            (uid(), kind, record_id, old["revision"], json.dumps(old, sort_keys=True), actor["id"], now()),
        )
        used = _referenced(conn, kind, record_id)
        if kind == "accounts":
            code = ac.text(data.get("code", old["code"]), "Kode", 40)
            category = _choice(data.get("kind", old["kind"]), set(ac.KINDS), "Kategori akun")
            if old["system_role"] or used:
                if code != old["code"] or category != old["kind"]:
                    raise ac.ValidationError(
                        "Kode/kategori akun sistem atau yang sudah dipakai tidak dapat diubah."
                    )
            conn.execute(
                "UPDATE accounts SET code=?,name=?,kind=? WHERE id=?", (code, name, category, record_id)
            )
        elif kind == "contacts":
            category = _choice(data.get("kind", old["kind"]), {"customer", "vendor", "other"}, "Jenis kontak")
            if used and category != old["kind"]:
                raise ac.ValidationError("Jenis kontak yang sudah dipakai tidak dapat diubah.")
            conn.execute(
                "UPDATE contacts SET name=?,email=?,address=?,kind=? WHERE id=?",
                (
                    name,
                    ac.text(data.get("email", old["email"]), "Email", 254, False),
                    ac.text(data.get("address", old["address"]), "Alamat", 1000, False),
                    category,
                    record_id,
                ),
            )
        else:
            sku = ac.text(data.get("sku", old["sku"]), "SKU", 40)
            unit = ac.text(data.get("unit", old["unit"]), "Satuan", 30)
            if used and (sku != old["sku"] or unit != old["unit"]):
                raise ac.ValidationError("SKU/satuan produk yang sudah dipakai tidak dapat diubah.")
            revenue = ac.account(
                conn, str(data.get("revenue_account_id", old["revenue_account_id"])), "revenue"
            )
            price = ac.money(data["price"], positive=False) if "price" in data else old["price_minor"]
            conn.execute(
                "UPDATE products SET sku=?,name=?,unit=?,price_minor=?,revenue_account_id=? WHERE id=?",
                (sku, name, unit, price, revenue["id"], record_id),
            )
        if kind == "products":
            from .product_policy import enforce

            enforce(conn, record_id, name)
        _master_snapshot(conn, actor, kind, record_id, metadata, True)
        audit(
            conn,
            actor["id"],
            "master.updated",
            kind,
            record_id,
            {"old": old, "new": get_master(conn, kind, record_id)},
        )
        ac.remember(conn, actor, "master.update", key, request, record_id)
        return record_id


def _validate_metadata(conn: sqlite3.Connection, kind: str, value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            raise ac.ValidationError("Metadata harus JSON objek.") from None
    if not isinstance(value, dict) or len(json.dumps(value)) > 20000:
        raise ac.ValidationError("Metadata master maksimal 20 KB dan berbentuk objek.")
    allowed = (
        {
            "phone",
            "company",
            "tax_id",
            "billing_address",
            "shipping_address",
            "description",
            "region",
            "credit_limit",
            "credit_limit_minor",
            "bank_name",
            "bank_reference",
            "birthday",
        }
        if kind == "contacts"
        else {
            "category",
            "description",
            "dimensions",
            "variant_id",
            "modifier_ids",
            "minimum_stock",
            "barcode",
            "purchase_price",
            "purchase_price_minor",
            "sale_enabled",
            "purchase_enabled",
        }
        if kind == "products"
        else {"description"}
    )
    if set(value) - allowed:
        raise ac.ValidationError("Metadata berisi field yang tidak didukung.")
    result: dict[str, Any] = {}
    for key, item in value.items():
        if key in {"sale_enabled", "purchase_enabled"}:
            from .product_availability import flag

            result[key] = flag(item)
        elif key in {"credit_limit", "purchase_price"}:
            result[key + "_minor"] = ac.money(item, positive=False)
        elif key in {"credit_limit_minor", "purchase_price_minor"}:
            result[key] = _integer(item, key, 0, ac.MAX_MINOR)
        elif key == "birthday":
            result[key] = ac.iso_date(item)
        elif key == "modifier_ids":
            if not isinstance(item, list) or len(item) > 50:
                raise ac.ValidationError("Modifier harus daftar maksimal 50 ID.")
            result[key] = [_reference(conn, x, "modifier") for x in item]
        elif key == "variant_id":
            result[key] = _reference(conn, item, "variant", True)
        else:
            result[key] = ac.text(item, key, 2000, False)
    return result


def restore_contact(
    conn: sqlite3.Connection, actor: sqlite3.Row, record_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    request = {**data, "contact_id": record_id}
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.contact.restore", key, request):
            return result
        old = get_master(conn, "contacts", record_id)
        _check_revision(data, old["revision"])
        if old["active"]:
            raise ac.ValidationError("Kontak sudah aktif.")
        _master_snapshot(conn, actor, "contacts", record_id, old["metadata"], True)
        audit(
            conn,
            actor["id"],
            "master.contact.restored",
            "contacts",
            record_id,
            {"revision": old["revision"] + 1},
        )
        ac.remember(conn, actor, "master.contact.restore", key, request, record_id)
        return record_id


def archive_master(
    conn: sqlite3.Connection, actor: sqlite3.Row, kind: str, record_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    request = {**data, "entity_kind": kind, "entity_id": record_id}
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.archive", key, request):
            return result
        old = get_master(conn, kind, record_id)
        _check_revision(data, old["revision"])
        if not old["active"]:
            raise ac.ValidationError("Master sudah diarsipkan.")
        conn.execute(
            "INSERT OR IGNORE INTO master_versions VALUES(?,?,?,?,?,?,?)",
            (uid(), kind, record_id, old["revision"], json.dumps(old, sort_keys=True), actor["id"], now()),
        )
        if kind == "accounts" and (old["system_role"] or _referenced(conn, kind, record_id)):
            raise ac.ValidationError("Akun sistem atau yang sudah dipakai tidak dapat diarsipkan.")
        if kind == "products":
            table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory_items'"
            ).fetchone()
            if (
                table
                and conn.execute("SELECT 1 FROM inventory_items WHERE product_id=?", (record_id,)).fetchone()
            ):
                raise ac.ValidationError(
                    "Produk inventori harus diselesaikan/diarsipkan melalui modul inventori."
                )
        if kind == "accounts":
            conn.execute("UPDATE accounts SET active=0 WHERE id=?", (record_id,))
        _master_snapshot(conn, actor, kind, record_id, old["metadata"], False)
        audit(conn, actor["id"], "master.archived", kind, record_id, {"revision": old["revision"] + 1})
        ac.remember(conn, actor, "master.archive", key, request, record_id)
        return record_id


def next_document_number(conn: sqlite3.Connection, document_kind: str, default_prefix: str) -> str:
    """Allocate inside the caller's write transaction; configured prefixes never rewrite history."""
    if not conn.in_transaction:
        raise ac.ValidationError("Alokasi nomor wajib berada di transaksi tulis.")
    record = next(
        (x for x in list_records(conn, "numbering") if x["attributes"]["document_kind"] == document_kind),
        None,
    )
    if record is None:
        prefix, padding = default_prefix, 5
    else:
        prefix, padding = record["attributes"]["prefix"], record["attributes"]["padding"]
    row = conn.execute(
        "SELECT next_value FROM number_counters WHERE document_kind=?", (document_kind,)
    ).fetchone()
    seq = (
        row[0]
        if row
        else conn.execute("SELECT COUNT(*)+1 FROM documents WHERE kind=?", (document_kind,)).fetchone()[0]
    )
    while conn.execute("SELECT 1 FROM documents WHERE number=?", (f"{prefix}-{seq:0{padding}}",)).fetchone():
        seq += 1
    conn.execute(
        "INSERT INTO number_counters VALUES(?,?) ON CONFLICT(document_kind) DO UPDATE SET next_value=excluded.next_value",
        (document_kind, seq + 1),
    )
    return f"{prefix}-{seq:0{padding}}"


def enforce_business_rules(conn: sqlite3.Connection, entity: str, data: dict[str, Any]) -> None:
    records = [x for x in list_records(conn, "business_rule") if x["attributes"]["entity"] == entity]
    for record in records:
        rules = record["attributes"]
        if data.get("date"):
            effective = date.fromisoformat(ac.iso_date(data["date"]))
            if not rules["allow_future_date"] and effective > date.today():
                raise ac.ValidationError("Aturan alur bisnis menolak tanggal masa depan.")
            if effective < date.today() - timedelta(days=rules["max_backdate_days"]):
                raise ac.ValidationError("Tanggal melewati batas usia transaksi.")
        if rules["require_reference"] and not str(data.get("reference", "")).strip():
            raise ac.ValidationError("Referensi wajib diisi menurut alur bisnis.")
        if rules["require_tag"] and not data.get("tag_ids"):
            raise ac.ValidationError("Tag wajib diisi menurut alur bisnis.")
    if data.get("tag_ids"):
        if not isinstance(data["tag_ids"], list) or len(data["tag_ids"]) > 50:
            raise ac.ValidationError("Tag harus daftar maksimal 50 ID.")
        for tag_id in data["tag_ids"]:
            _reference(conn, tag_id, "tag")


def validate_custom_fields(conn: sqlite3.Connection, entity: str, values: Any) -> dict[str, Any]:
    """Return typed company-local custom-field snapshots for a new document/master."""
    if not isinstance(values, dict):
        raise ac.ValidationError("Custom field harus berbentuk objek.")
    definitions = {
        x["id"]: x for x in list_records(conn, "custom_field") if x["attributes"]["entity"] == entity
    }
    if set(values) - set(definitions):
        raise ac.ValidationError("Custom field tidak dikenal pada perusahaan/entitas ini.")
    result: dict[str, Any] = {}
    for field_id, record in definitions.items():
        attrs = record["attributes"]
        value = values.get(field_id, "")
        if value in (None, ""):
            if attrs["required"]:
                raise ac.ValidationError(f"{record['name']} wajib diisi.")
            continue
        if attrs["field_type"] == "boolean":
            result[field_id] = _bool(value)
        elif attrs["field_type"] == "date":
            result[field_id] = ac.iso_date(value)
        elif attrs["field_type"] == "number":
            raw = str(value)
            if not re.fullmatch(r"-?\d{1,12}(\.\d{1,6})?", raw):
                raise ac.ValidationError(f"{record['name']} harus angka maksimal 6 pecahan.")
            result[field_id] = format(Decimal(raw).normalize(), "f")
        elif attrs["field_type"] == "select":
            result[field_id] = _choice(value, set(attrs["options"]), record["name"])
        else:
            result[field_id] = ac.text(value, record["name"], 2000)
    return result


def term_due_date(conn: sqlite3.Connection, term_id: str, effective_date: str) -> str:
    term = get_record(conn, _reference(conn, term_id, "term"))
    return (
        date.fromisoformat(ac.iso_date(effective_date)) + timedelta(days=term["attributes"]["days"])
    ).isoformat()


def calculated_charge(conn: sqlite3.Connection, record_id: str, base_minor: int, expected_kind: str) -> int:
    if (
        expected_kind not in {"tax", "fee", "commission"}
        or not isinstance(base_minor, int)
        or not 0 <= base_minor <= ac.MAX_MINOR
    ):
        raise ac.ValidationError("Dasar perhitungan tidak valid.")
    record = get_record(conn, _reference(conn, record_id, expected_kind))
    attrs = record["attributes"]
    if expected_kind == "tax" or attrs["mode"] == "percentage":
        rate = Decimal(attrs["rate"] if expected_kind == "tax" else attrs["value"])
        return int((Decimal(base_minor) * rate / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return ac.money(attrs["value"], positive=False)


def convert_unit_quantity(conn: sqlite3.Connection, source_id: str, target_id: str, quantity: Any) -> str:
    """Convert compatible unit definitions exactly; no stock mutation is performed here."""
    raw = str(quantity)
    if not re.fullmatch(r"\d{1,9}(\.\d{1,6})?", raw):
        raise ac.ValidationError("Kuantitas konversi tidak valid.")

    def factor(unit_id: str) -> tuple[str, Decimal]:
        visited: set[str] = set()
        ratio = Decimal(1)
        while True:
            if unit_id in visited or len(visited) >= 32:
                raise ac.ValidationError("Rantai konversi satuan tidak valid.")
            visited.add(unit_id)
            unit = get_record(conn, _reference(conn, unit_id, "unit"))
            ratio *= Decimal(unit["attributes"]["multiplier"])
            base = unit["attributes"].get("base_unit_id")
            if not base:
                return unit_id, ratio
            unit_id = str(base)

    with localcontext() as context:
        context.prec = 256
        source_root, source_factor = factor(source_id)
        target_root, target_factor = factor(target_id)
        if source_root != target_root:
            raise ac.ValidationError("Satuan tidak memiliki satuan dasar yang sama.")
        result = Decimal(raw) * source_factor / target_factor
        rounded = result.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        return format(rounded.normalize(), "f")


def local_reminders(conn: sqlite3.Connection, as_of: str | None = None) -> list[dict[str, Any]]:
    """Compute a company-local reminder inbox; no message, token or external job is created."""
    today = date.fromisoformat(ac.iso_date(as_of or date.today().isoformat()))
    reminders = [r for r in list_records(conn, "reminder") if r["attributes"]["enabled"]]
    result = []
    for rule in reminders:
        attrs = rule["attributes"]
        if attrs["event"] == "due_date":
            invoices = []
            for row in conn.execute(
                "SELECT d.*,c.name contact_name FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.kind='invoice' AND d.status='posted' AND d.due_date IS NOT NULL"
            ):
                remaining = row["total_minor"] - ac.paid_amount(conn, row["id"])
                invoices.append(
                    {
                        "id": row["id"],
                        "number": row["number"],
                        "due_date": row["due_date"],
                        "remaining_minor": remaining,
                        "contact_name": row["contact_name"],
                        "url": "/documents/" + row["id"],
                    }
                )
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE name='trade_documents' AND type='table'"
            ).fetchone():
                from .trade import open_amount

                for row in conn.execute(
                    "SELECT d.*,c.name contact_name FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE d.kind='invoice' AND d.status='posted' AND d.due_date IS NOT NULL"
                ):
                    invoices.append(
                        {
                            "id": row["id"],
                            "number": row["number"],
                            "due_date": row["due_date"],
                            "remaining_minor": open_amount(conn, row["id"]),
                            "contact_name": row["contact_name"],
                            "url": "/trade/" + row["id"],
                        }
                    )
            for invoice in invoices:
                due = date.fromisoformat(invoice["due_date"])
                if invoice["remaining_minor"] > 0 and due - timedelta(days=attrs["days_before"]) <= today:
                    identity = hashlib.sha256(
                        (rule["id"] + invoice["id"] + due.isoformat()).encode()
                    ).hexdigest()
                    result.append(
                        {
                            "id": identity,
                            "event": "due_date",
                            "rule_id": rule["id"],
                            "date": due.isoformat(),
                            "title": invoice["number"] + " · " + str(invoice["contact_name"]),
                            "description": "Sisa " + ac.amount_display(invoice["remaining_minor"]),
                            "url": invoice["url"],
                            "delivery": "local_only",
                        }
                    )
        else:
            for row in conn.execute(
                "SELECT entity_id,metadata_json FROM master_extensions WHERE entity_kind='contacts' AND active=1"
            ):
                metadata = json.loads(row["metadata_json"])
                if not metadata.get("birthday"):
                    continue
                birthday = date.fromisoformat(metadata["birthday"])
                try:
                    occurrence = birthday.replace(year=today.year)
                except ValueError:
                    occurrence = date(today.year, 2, 28)
                if occurrence < today:
                    try:
                        occurrence = birthday.replace(year=today.year + 1)
                    except ValueError:
                        occurrence = date(today.year + 1, 2, 28)
                if occurrence - timedelta(days=attrs["days_before"]) <= today:
                    contact = conn.execute(
                        "SELECT name FROM contacts WHERE id=?", (row["entity_id"],)
                    ).fetchone()
                    if contact:
                        identity = hashlib.sha256(
                            (rule["id"] + row["entity_id"] + occurrence.isoformat()).encode()
                        ).hexdigest()
                        result.append(
                            {
                                "id": identity,
                                "event": "birthday",
                                "rule_id": rule["id"],
                                "date": occurrence.isoformat(),
                                "title": contact["name"],
                                "description": "Ulang tahun kontak",
                                "url": "/contacts",
                                "delivery": "local_only",
                            }
                        )
    return sorted(result, key=lambda item: (item["date"], item["title"], item["id"]))


def ensure_templates(conn: sqlite3.Connection) -> None:
    """Verify migration has installed built-ins; reads must never seed or mutate data."""
    if conn.execute("SELECT COUNT(*) FROM document_templates").fetchone()[0] < 66:
        raise ac.ValidationError("Katalog template belum terpasang. Jalankan migrasi aplikasi.")


def list_templates(conn: sqlite3.Connection, channel: str | None = None) -> list[dict[str, Any]]:
    ensure_templates(conn)
    if channel and channel not in {"layout", "email", "whatsapp"}:
        raise ac.ValidationError("Kanal template tidak tersedia.")
    return [
        _template_availability(dict(x))
        for x in conn.execute(
            "SELECT * FROM document_templates WHERE (? IS NULL OR channel=?) ORDER BY channel,name",
            (channel, channel),
        )
    ]


def _template_availability(row: dict[str, Any]) -> dict[str, Any]:
    # Read-only evidence addendum: preview availability does not activate the
    # separate combined-purchase transaction workflow or change old templates.
    if row["channel"] == "layout" and row["event_code"] == "combined_purchase":
        row.update(availability="available", preview_only=True, operation_eligibility="unknown")
    return row


def get_template(conn: sqlite3.Connection, template_id: str) -> dict[str, Any]:
    ensure_templates(conn)
    row = conn.execute("SELECT * FROM document_templates WHERE id=?", (template_id,)).fetchone()
    if not row:
        raise ac.ValidationError("Template tidak ditemukan pada perusahaan ini.")
    return _template_availability(dict(row))


def validate_template_text(value: Any, label: str, limit: int) -> str:
    result = ac.text(value, label, limit)
    found = re.findall(r"\{([^{}]*)\}", result)
    if set(found) - PLACEHOLDERS:
        raise ac.ValidationError("Placeholder tidak dikenal: " + ", ".join(sorted(set(found) - PLACEHOLDERS)))
    stripped = re.sub(r"\{[a-z_]+\}", "", result)
    if "{" in stripped or "}" in stripped:
        raise ac.ValidationError("Kurung kurawal hanya boleh untuk placeholder yang didukung.")
    if "\x00" in result:
        raise ac.ValidationError("Template tidak boleh mengandung karakter NUL.")
    return result


def edit_template(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    with transaction(conn):
        if result := ac.replay(conn, actor, "template.update", key, data):
            return result
        template_id = str(data.get("id", ""))
        old = get_template(conn, template_id)
        if old["availability"] != "available":
            raise ac.ValidationError(
                "Template ini terkait fitur terkunci atau kelayakan yang belum terbukti."
            )
        _check_revision(data, old["revision"])
        subject = validate_template_text(data.get("subject", ""), "Subjek", 300)
        body = validate_template_text(data.get("body", ""), "Isi template", 20000)
        conn.execute(
            "INSERT OR IGNORE INTO template_versions VALUES(?,?,?,?,?,?)",
            (uid(), template_id, old["revision"], json.dumps(old, sort_keys=True), actor["id"], now()),
        )
        conn.execute(
            "UPDATE document_templates SET subject=?,body=?,revision=revision+1,updated_at=? WHERE id=?",
            (subject, body, now(), template_id),
        )
        new = get_template(conn, template_id)
        conn.execute(
            "INSERT INTO template_versions VALUES(?,?,?,?,?,?)",
            (uid(), template_id, new["revision"], json.dumps(new, sort_keys=True), actor["id"], now()),
        )
        audit(
            conn,
            actor["id"],
            "template.updated",
            "template",
            template_id,
            {"revision": new["revision"], "channel": old["channel"]},
        )
        ac.remember(conn, actor, "template.update", key, data, template_id)
        return template_id


def _template_context(conn: sqlite3.Connection, document_id: str | None = None) -> dict[str, str]:
    from .document_snapshots import current_company, identity_for

    company = current_company(conn)
    result = {
        "company_name": company["name"],
        "contact_name": "Pelanggan Contoh",
        "document_number": "CONTOH-00001",
        "document_date": date.today().isoformat(),
        "due_date": date.today().isoformat(),
        "total": "Rp100.000",
        "description": "Pratinjau sintetis, bukan pengiriman.",
        "reference": "CONTOH",
        "items": "1 × Jasa Contoh = Rp100.000",
        "paid": "Rp0",
        "remaining": "Rp100.000",
        "document_title": "Dokumen Contoh",
        "currency": "IDR",
        "document_status": "Contoh sintetis",
        "subtotal": "Rp100.000",
        "tax": "Rp0",
        "shipping": "Rp0",
        "withholding": "Rp0",
        "discount": "Rp0",
        "identity_status": "example",
        "identity_notice": "",
    }
    if not document_id:
        return result
    doc = conn.execute(
        "SELECT d.*,c.name contact_name FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.id=?",
        (document_id,),
    ).fetchone()
    trade_doc = None
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='trade_documents' AND type='table'").fetchone():
        trade_doc = conn.execute(
            "SELECT d.*,c.name contact_name FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE d.id=? OR d.ledger_document_id=? LIMIT 1",
            (document_id, document_id),
        ).fetchone()
    if trade_doc:
        from .trade import open_amount

        identity = identity_for(conn, "trade", trade_doc["id"])
        result["company_name"] = identity["company"]["name"]
        result["identity_status"], result["identity_notice"] = identity["status"], identity["notice"]

        lines = conn.execute(
            "SELECT * FROM trade_lines WHERE trade_document_id=? ORDER BY sequence", (trade_doc["id"],)
        ).fetchall()
        remaining = (
            open_amount(conn, trade_doc["id"]) if trade_doc["kind"] == "invoice" else trade_doc["total_minor"]
        )
        inactive = trade_doc["status"] in {"void", "cancelled", "rejected"}
        paid = 0 if inactive else trade_doc["total_minor"] - remaining
        if inactive:
            remaining = 0
        metadata = json.loads(trade_doc["metadata_json"])
        result.update(
            {
                "contact_name": (identity["contact"] or {}).get("name", "Internal"),
                "document_number": trade_doc["number"],
                "document_date": trade_doc["effective_date"],
                "due_date": trade_doc["due_date"] or "—",
                "total": ac.amount_display(trade_doc["total_minor"]),
                "description": trade_doc["description"],
                "reference": str(metadata.get("reference", "")),
                "items": "\n".join(
                    f"{line['description']} · {line['quantity_milli'] // 1000}.{line['quantity_milli'] % 1000:03} × {ac.amount_display(line['unit_price_minor'])}; diskon {ac.amount_display(line['discount_minor'])}; pajak {ac.amount_display(line['tax_minor'])}; jumlah {ac.amount_display(line['total_minor'])}"
                    for line in lines
                )
                or trade_doc["description"],
                "paid": ac.amount_display(paid),
                "remaining": ac.amount_display(remaining),
                "document_title": trade_doc["kind"],
                "document_status": trade_doc["status"],
                "subtotal": ac.amount_display(trade_doc["subtotal_minor"]),
                "tax": ac.amount_display(trade_doc["tax_minor"]),
                "shipping": ac.amount_display(trade_doc["shipping_minor"]),
                "withholding": ac.amount_display(trade_doc["withholding_minor"]),
                "discount": ac.amount_display(sum(x["discount_minor"] for x in lines)),
            }
        )
        return result
    if not doc:
        raise ac.ValidationError("Dokumen tidak ditemukan pada perusahaan ini.")
    identity = identity_for(conn, "financial", doc["id"])
    result["company_name"] = identity["company"]["name"]
    result["identity_status"], result["identity_notice"] = identity["status"], identity["notice"]
    lines = conn.execute(
        "SELECT * FROM document_lines WHERE document_id=? ORDER BY sequence", (document_id,)
    ).fetchall()
    paid = ac.paid_amount(conn, document_id) if doc["kind"] == "invoice" else 0
    result.update(
        {
            "contact_name": (identity["contact"] or {}).get("name", "Internal"),
            "document_number": doc["number"],
            "document_date": doc["effective_date"],
            "due_date": doc["due_date"] or "—",
            "total": ac.amount_display(doc["total_minor"]),
            "description": doc["description"],
            "reference": "",
            "items": "\n".join(
                f"{line['description']} · {line['quantity_milli'] // 1000}.{line['quantity_milli'] % 1000:03} × {ac.amount_display(line['unit_price_minor'])} = {ac.amount_display(line['amount_minor'])}"
                for line in lines
            )
            or doc["description"],
            "paid": ac.amount_display(paid),
            "remaining": ac.amount_display(doc["total_minor"] - paid if doc["status"] != "void" else 0),
            "document_title": doc["kind"],
            "document_status": doc["status"],
            "subtotal": ac.amount_display(doc["total_minor"]),
        }
    )
    return result


def preview_template(
    conn: sqlite3.Connection, template_id: str, document_id: str | None = None
) -> dict[str, Any]:
    template = get_template(conn, template_id)
    if template["availability"] != "available":
        raise ac.ValidationError("Template ini belum termasuk fitur operasional yang tersedia.")
    context = _template_context(conn, document_id)
    context["document_title"] = template["name"]

    def render(value: str) -> str:
        return re.sub(r"\{([a-z_]+)\}", lambda match: context[match.group(1)], value)

    subject = render(template["subject"])
    if context["document_status"] in {"void", "cancelled", "rejected"}:
        subject = "[" + context["document_status"].upper() + "] " + subject
    return {
        "id": template_id,
        "name": template["name"],
        "channel": template["channel"],
        "subject": subject,
        "body": (
            "[HISTORI LEGACY] " + context["identity_notice"] + "\n\n" if context["identity_notice"] else ""
        )
        + render(template["body"]),
        "content_type": "text/plain; charset=utf-8",
        "filename": template_id + ".txt",
        "synthetic_example": document_id is None,
        "identity_status": context["identity_status"],
        "identity_notice": context["identity_notice"],
        "preview_only": template.get("preview_only", False),
    }


def render_document(
    conn: sqlite3.Connection, document_id: str, template_id: str = "layout-invoice"
) -> dict[str, Any]:
    return preview_template(conn, template_id, document_id)
