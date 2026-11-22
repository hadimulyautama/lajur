"""Versioned master workflows and shared company-local trade filtering.

No service opens a database or accepts a company selector. Financial documents
remain immutable; bulk changes use the trade domain's nonposting transitions.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from . import accounting as ac
from . import configuration as cfg
from . import trade
from .db import audit, now, transaction, uid
from .history import Page
from .security import require_role

TABLES = {"account": "accounts", "contact": "contacts", "rack": "inventory_racks", "group": "contact_groups"}


def get_profile(conn: sqlite3.Connection, kind: str, record_id: str) -> dict[str, Any]:
    if kind not in TABLES:
        raise ac.ValidationError("Jenis master lanjutan tidak tersedia.")
    row = conn.execute(f"SELECT * FROM {TABLES[kind]} WHERE id=?", (record_id,)).fetchone()  # noqa: S608 — fixed allowlist.
    if not row:
        raise ac.ValidationError("Master tidak ditemukan pada perusahaan aktif.")
    profile = conn.execute(
        "SELECT * FROM master_workflow_profiles WHERE entity_kind=? AND entity_id=?", (kind, record_id)
    ).fetchone()
    active = (
        cfg.master_is_active(conn, TABLES[kind], record_id)
        if kind in {"account", "contact"}
        else bool(row["active"])
        if kind == "group"
        else True
    )
    payload = json.loads(profile["payload_json"]) if profile else {}
    if kind == "rack":
        active = bool(payload.get("active", True))
    return {
        "id": record_id,
        "kind": kind,
        "base": dict(row),
        "payload": payload,
        "revision": profile["revision"] if profile else 0,
        "active": active,
    }


def history(conn: sqlite3.Connection, kind: str, record_id: str) -> list[dict[str, Any]]:
    get_profile(conn, kind, record_id)
    return [
        dict(row) | {"snapshot": json.loads(row["snapshot_json"])}
        for row in conn.execute(
            "SELECT v.*,u.name actor_name FROM master_workflow_versions v JOIN users u ON u.id=v.actor_id WHERE entity_kind=? AND entity_id=? ORDER BY revision DESC",
            (kind, record_id),
        )
    ]


def account_identity_history(conn: sqlite3.Connection, record_id: str) -> list[dict[str, Any]]:
    """Read the independent, immutable identity/archive stream for a local account."""
    get_profile(conn, "account", record_id)
    return [
        dict(row) | {"snapshot": json.loads(row["snapshot_json"])}
        for row in conn.execute(
            "SELECT v.*,u.name actor_name FROM master_versions v JOIN users u ON u.id=v.actor_id WHERE entity_kind='accounts' AND entity_id=? ORDER BY revision DESC",
            (record_id,),
        )
    ]


@contextmanager
def _account_history_read(conn: sqlite3.Connection) -> Iterator[None]:
    owned = not conn.in_transaction
    if owned:
        conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        if owned:
            conn.execute("ROLLBACK")
        raise
    else:
        if owned:
            conn.execute("COMMIT")


def account_version_page(conn: sqlite3.Connection, record_id: str, stream: str, number: Any = "1") -> Page:
    """Count and fetch one bounded page from a company-local account stream."""
    get_profile(conn, "account", record_id)
    streams = {
        "identity": ("master_versions", "accounts"),
        "hierarchy": ("master_workflow_versions", "account"),
    }
    if stream not in streams:
        raise ac.ValidationError("Jenis histori akun tidak valid.")
    table, entity_kind = streams[stream]
    raw = str(number)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", raw):
        raise ac.ValidationError("Halaman histori akun wajib bilangan bulat positif.")
    page_number, size = int(raw), 25
    with _account_history_read(conn):
        total = int(
            conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE entity_kind=? AND entity_id=?",  # noqa: S608 — fixed stream allowlist.
                (entity_kind, record_id),
            ).fetchone()[0]
        )
        page = Page([], total, page_number, size)
        if page_number > page.pages:
            raise ac.ValidationError(
                "Halaman histori akun melewati jumlah versi. Kembali ke halaman pertama."
            )
        page.items = [
            dict(row) | {"snapshot": json.loads(row["snapshot_json"])}
            for row in conn.execute(
                f"SELECT v.*,u.name actor_name FROM {table} v JOIN users u ON u.id=v.actor_id WHERE entity_kind=? AND entity_id=? ORDER BY revision DESC,v.id DESC LIMIT ? OFFSET ?",  # noqa: S608 — fixed stream allowlist.
                (entity_kind, record_id, size, (page_number - 1) * size),
            )
        ]
    return page


def _revision(data: dict[str, Any], old: dict[str, Any]) -> None:
    raw = str(data.get("revision", ""))
    if not re.fullmatch(r"\d{1,9}", raw) or int(raw) != old["revision"]:
        raise ac.ValidationError(
            "Data telah berubah atau revisi tidak disertakan. Muat ulang sebelum menyimpan."
        )


def _save(conn: sqlite3.Connection, actor: sqlite3.Row, old: dict[str, Any], payload: dict[str, Any]) -> None:
    kind, record_id, revision = old["kind"], old["id"], old["revision"]
    conn.execute(
        "INSERT OR IGNORE INTO master_workflow_profiles VALUES(?,?,?,?,?,?)",
        (kind, record_id, revision, json.dumps(old["payload"], sort_keys=True), actor["id"], now()),
    )
    changed = conn.execute(
        "UPDATE master_workflow_profiles SET revision=?,payload_json=?,updated_by=?,updated_at=? WHERE entity_kind=? AND entity_id=? AND revision=?",
        (revision + 1, json.dumps(payload, sort_keys=True), actor["id"], now(), kind, record_id, revision),
    )
    if changed.rowcount != 1:
        raise ac.ValidationError("Data diubah pengguna lain. Muat ulang untuk menghindari penimpaan.")
    conn.execute(
        "INSERT OR IGNORE INTO master_workflow_versions VALUES(?,?,?,?,?,?,?)",
        (uid(), kind, record_id, revision, json.dumps(old, sort_keys=True), actor["id"], now()),
    )
    current = get_profile(conn, kind, record_id)
    conn.execute(
        "INSERT INTO master_workflow_versions VALUES(?,?,?,?,?,?,?)",
        (uid(), kind, record_id, revision + 1, json.dumps(current, sort_keys=True), actor["id"], now()),
    )
    audit(conn, actor["id"], "master.workflow.updated", kind, record_id, {"old": old, "new": current})


def update_account_hierarchy(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.hierarchy", key, data):
            return result
        old = get_profile(conn, "account", str(data.get("account_id", "")))
        _revision(data, old)
        if not old["active"]:
            raise ac.ValidationError(
                "Akun arsip hanya dapat dibaca; aktifkan melalui pengaturan master terlebih dahulu."
            )
        parent_id = str(data.get("parent_id") or "")
        if parent_id:
            parent = get_profile(conn, "account", parent_id)
            if not parent["active"] or parent["base"]["kind"] != old["base"]["kind"]:
                raise ac.ValidationError("Induk wajib aktif dan memiliki kategori akun yang sama.")
            seen = {old["id"]}
            while parent_id:
                if parent_id in seen:
                    raise ac.ValidationError("Hierarki akun tidak boleh membentuk siklus.")
                seen.add(parent_id)
                parent_id = str(get_profile(conn, "account", parent_id)["base"]["parent_id"] or "")
        conn.execute("UPDATE accounts SET parent_id=? WHERE id=?", (data.get("parent_id") or None, old["id"]))
        _save(
            conn, actor, old, {"description": ac.text(data.get("description", ""), "Keterangan", 2000, False)}
        )
        ac.remember(conn, actor, "master.hierarchy", key, data, old["id"])
        return str(old["id"])


def account_tree(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = [
        get_profile(conn, "account", row[0]) for row in conn.execute("SELECT id FROM accounts ORDER BY code")
    ]
    mapping = {row["id"]: row for row in rows}
    result: list[dict[str, Any]] = []

    def visit(item: dict[str, Any], depth: int, visited: set[str]) -> None:
        if item["id"] in visited:
            raise ac.ValidationError("Siklus hierarki terdeteksi pada data akun.")
        result.append(item | {"depth": depth})
        for child in rows:
            if child["base"]["parent_id"] == item["id"]:
                visit(child, depth + 1, visited | {item["id"]})

    for item in rows:
        if not item["base"]["parent_id"] or item["base"]["parent_id"] not in mapping:
            visit(item, 0, set())
    if len(result) != len(rows):
        raise ac.ValidationError("Hierarki akun memiliki siklus yang perlu diperbaiki.")
    return result


def _object(value: Any, allowed: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - allowed:
        raise ac.ValidationError(label + " harus objek dengan field yang didukung.")
    return value


def _strings(value: dict[str, Any], label: str) -> None:
    if any(not isinstance(item, str) for item in value.values()):
        raise ac.ValidationError(label + " wajib memakai teks agar format dan nol awal dipertahankan.")


def _address(value: Any) -> dict[str, str]:
    raw = _object(value, {"line1", "line2", "city", "province", "postal_code", "country"}, "Alamat")
    _strings(raw, "Field alamat")
    result = {
        key: ac.text(raw.get(key, ""), key, 500 if key.startswith("line") else 100, False)
        for key in ["line1", "line2", "city", "province", "postal_code", "country"]
    }
    if result["postal_code"] and not re.fullmatch(r"[A-Za-z0-9 -]{3,12}", result["postal_code"]):
        raise ac.ValidationError("Kode pos wajib teks alfanumerik 3–12 karakter.")
    if result["country"] and not re.fullmatch(r"[A-Z]{2}", result["country"]):
        raise ac.ValidationError("Negara memakai dua huruf kapital ISO, misalnya ID.")
    return result


def validate_contact_payload(
    conn: sqlite3.Connection, value: Any, existing_groups: list[str] | None = None
) -> dict[str, Any]:
    raw = _object(
        value,
        {
            "phone",
            "contact_person",
            "legal",
            "billing_address",
            "shipping_address",
            "bank_accounts",
            "group_ids",
            "note",
        },
        "Profil kontak",
    )
    legal_raw = _object(
        raw.get("legal", {}), {"entity_type", "legal_name", "tax_id", "national_id"}, "Identitas legal"
    )
    _strings(legal_raw, "Identitas legal")
    _strings(
        {key: value for key, value in raw.items() if key in {"phone", "contact_person", "note"}},
        "Field kontak",
    )
    legal = {
        key: ac.text(legal_raw.get(key, ""), key, 200, False)
        for key in ["entity_type", "legal_name", "tax_id", "national_id"]
    }
    if legal["entity_type"] not in {"", "person", "business"}:
        raise ac.ValidationError("Jenis legal wajib perorangan atau badan usaha.")
    if legal["tax_id"] and not re.fullmatch(r"[0-9]{15,16}", legal["tax_id"]):
        raise ac.ValidationError("NPWP memakai 15 atau 16 digit tanpa tanda baca.")
    if legal["national_id"] and not re.fullmatch(r"[0-9]{16}", legal["national_id"]):
        raise ac.ValidationError("NIK memakai tepat 16 digit sebagai teks.")
    phone = ac.text(raw.get("phone", ""), "Telepon", 40, False)
    if phone and not re.fullmatch(r"[+0-9 ().-]{3,40}", phone):
        raise ac.ValidationError("Nomor telepon mengandung karakter yang tidak didukung.")
    banks = raw.get("bank_accounts", [])
    if not isinstance(banks, list) or len(banks) > 10:
        raise ac.ValidationError("Maksimal 10 rekening kontak dalam daftar.")
    bank_accounts = []
    for bank in banks:
        raw_bank = _object(
            bank, {"bank_name", "account_number", "account_holder", "currency"}, "Rekening kontak"
        )
        _strings(raw_bank, "Field rekening")
        number = ac.text(raw_bank.get("account_number", ""), "Nomor rekening", 34)
        if not re.fullmatch(r"[0-9]{3,34}", number):
            raise ac.ValidationError("Nomor rekening wajib teks 3–34 digit; nol awal dipertahankan.")
        if raw_bank.get("currency", "IDR") != "IDR":
            raise ac.ValidationError("Rekening kontak lokal saat ini memakai IDR.")
        bank_accounts.append(
            {
                "bank_name": ac.text(raw_bank.get("bank_name", ""), "Bank", 100),
                "account_number": number,
                "account_holder": ac.text(raw_bank.get("account_holder", ""), "Pemilik rekening", 200),
                "currency": "IDR",
            }
        )
    groups = raw.get("group_ids", [])
    if (
        not isinstance(groups, list)
        or len(groups) > 20
        or len(set(str(item) for item in groups)) != len(groups)
    ):
        raise ac.ValidationError("Grup wajib daftar maksimal 20 ID unik.")
    for group in groups:
        found = (
            conn.execute("SELECT active FROM contact_groups WHERE id=?", (group,)).fetchone()
            if isinstance(group, str)
            else None
        )
        if not found or (not found["active"] and group not in (existing_groups or [])):
            raise ac.ValidationError("Grup kontak aktif tidak ditemukan pada perusahaan ini.")
    return {
        "phone": phone,
        "contact_person": ac.text(raw.get("contact_person", ""), "Narahubung", 200, False),
        "legal": legal,
        "billing_address": _address(raw.get("billing_address", {})),
        "shipping_address": _address(raw.get("shipping_address", {})),
        "bank_accounts": bank_accounts,
        "group_ids": groups,
        "note": ac.text(raw.get("note", ""), "Catatan", 4000, False),
    }


def update_contact_profile(
    conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str
) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.contact.profile", key, data):
            return result
        old = get_profile(conn, "contact", str(data.get("contact_id", "")))
        _revision(data, old)
        if not old["active"]:
            raise ac.ValidationError("Kontak arsip hanya dapat dibaca.")
        payload = validate_contact_payload(conn, data.get("profile", {}), old["payload"].get("group_ids", []))
        _save(conn, actor, old, payload)
        ac.remember(conn, actor, "master.contact.profile", key, data, old["id"])
        return str(old["id"])


def save_group(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.contact.group", key, data):
            return result
        record_id = str(data.get("group_id") or uid())
        code, name = ac.text(data.get("code", ""), "Kode", 40), ac.text(data.get("name", ""), "Nama", 200)
        active = str(data.get("active", "1"))
        if active not in {"0", "1"}:
            raise ac.ValidationError("Status grup tidak valid.")
        if data.get("group_id"):
            old = get_profile(conn, "group", record_id)
            _revision(data, old)
            conn.execute(
                "UPDATE contact_groups SET code=?,name=?,active=? WHERE id=?",
                (code, name, int(active), record_id),
            )
        else:
            conn.execute(
                "INSERT INTO contact_groups VALUES(?,?,?,?,?)", (record_id, code, name, int(active), now())
            )
            old = get_profile(conn, "group", record_id)
        _save(
            conn, actor, old, {"description": ac.text(data.get("description", ""), "Keterangan", 2000, False)}
        )
        ac.remember(conn, actor, "master.contact.group", key, data, record_id)
        return record_id


def update_rack(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "master.rack", key, data):
            return result
        old = get_profile(conn, "rack", str(data.get("rack_id", "")))
        _revision(data, old)
        active = str(data.get("active", "1"))
        if active not in {"0", "1"}:
            raise ac.ValidationError("Status rak tidak valid.")
        if not conn.execute(
            "SELECT 1 FROM inventory_warehouses WHERE id=? AND active=1", (old["base"]["warehouse_id"],)
        ).fetchone():
            raise ac.ValidationError("Gudang rak tidak aktif; histori tetap dapat dibaca.")
        conn.execute(
            "UPDATE inventory_racks SET code=?,name=? WHERE id=?",
            (
                ac.text(data.get("code", ""), "Kode rak", 40),
                ac.text(data.get("name", ""), "Nama rak", 200),
                old["id"],
            ),
        )
        _save(
            conn,
            actor,
            old,
            {
                "active": active == "1",
                "description": ac.text(data.get("description", ""), "Keterangan", 2000, False),
            },
        )
        ac.remember(conn, actor, "master.rack", key, data, old["id"])
        return str(old["id"])


def validate_trade_filters(
    conn: sqlite3.Connection, params: dict[str, str]
) -> tuple[dict[str, str], dict[str, int], str]:
    """Validate list controls using bounded lookups, without scanning documents."""
    if any(key in params for key in {"company_id", "tenant_id", "database", "db_path"}):
        raise ac.ValidationError("Perusahaan ditentukan oleh sesi aktif.")
    side, kind = params.get("side", "purchase"), params.get("kind", "invoice")
    if side not in trade.SIDES or kind not in trade.KINDS:
        raise ac.ValidationError("Filter sisi atau jenis tidak valid.")
    dates = {
        key: ac.iso_date(params[key])
        for key in ["start", "end", "due_start", "due_end", "paid_start", "paid_end"]
        if params.get(key)
    }
    for first, last in [("start", "end"), ("due_start", "due_end"), ("paid_start", "paid_end")]:
        if dates.get(first, "") > dates.get(last, "9999-12-31"):
            raise ac.ValidationError("Awal rentang tanggal harus sebelum akhir rentang.")
    limits = {
        key: ac.money(params[key], positive=False) for key in ["amount_min", "amount_max"] if params.get(key)
    }
    if limits.get("amount_min", 0) > limits.get("amount_max", ac.MAX_MINOR):
        raise ac.ValidationError("Batas minimum nominal melebihi maksimum.")
    references = {
        "contact_id": "SELECT id FROM contacts WHERE id=?",
        "product_id": "SELECT id FROM products WHERE id=?",
        "warehouse_id": "SELECT id FROM inventory_warehouses WHERE id=?",
        "tag_id": "SELECT id FROM configuration_records WHERE id=? AND kind='tag'",
    }
    for key, query in references.items():
        if params.get(key) and not conn.execute(query, (params[key],)).fetchone():
            raise ac.ValidationError("Filter master tidak ditemukan pada perusahaan aktif.")
    if params.get("status") and params["status"] not in {
        "draft",
        "open",
        "accepted",
        "rejected",
        "cancelled",
        "posted",
        "void",
    }:
        raise ac.ValidationError("Filter status tidak valid.")
    if params.get("paid_status") and params["paid_status"] not in {
        "paid",
        "partial",
        "unpaid",
        "credit",
        "void",
    }:
        raise ac.ValidationError("Filter pelunasan tidak valid.")
    if kind != "invoice" and any(params.get(key) for key in ["paid_status", "paid_start", "paid_end"]):
        raise ac.ValidationError("Filter pelunasan/tanggal pembayaran diterapkan pada tagihan saja.")
    query = ac.text(params.get("q", ""), "Pencarian", 300, False).casefold()
    return dates, limits, query


def iter_trade_records(conn: sqlite3.Connection, params: dict[str, str]) -> Iterator[dict[str, Any]]:
    dates, limits, query = validate_trade_filters(conn, params)
    side, kind = params.get("side", "purchase"), params.get("kind", "invoice")
    clauses, values = ["d.side=?", "d.kind=?"], [side, kind]
    for field, operator, key in [
        ("effective_date", ">=", "start"),
        ("effective_date", "<=", "end"),
        ("due_date", ">=", "due_start"),
        ("due_date", "<=", "due_end"),
    ]:
        if dates.get(key):
            clauses.append("d." + field + operator + "?")
            values.append(dates[key])
    for field, key in [("contact_id", "contact_id"), ("status", "status")]:
        if params.get(key):
            clauses.append("d." + field + "=?")
            values.append(params[key])
    query_sql = (
        "SELECT d.*,c.name contact_name FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE "  # noqa: S608 — fixed structural clauses; values bound.
        + " AND ".join(clauses)
        + " ORDER BY d.effective_date DESC,d.created_at DESC,d.id DESC"
    )
    from . import history

    for item in history.iter_sql(
        conn,
        query_sql.rsplit(" ORDER BY ", 1)[0],
        values,
        "d.effective_date DESC,d.created_at DESC,d.id DESC",
    ):
        if kind == "invoice":
            item["open_minor"] = trade.open_amount(conn, item["id"])
        effective, due = item["effective_date"], item["due_date"] or ""
        if effective < dates.get("start", "") or effective > dates.get("end", "9999-12-31"):
            continue
        if (dates.get("due_start") or dates.get("due_end")) and (
            not due or due < dates.get("due_start", "") or due > dates.get("due_end", "9999-12-31")
        ):
            continue
        if not limits.get("amount_min", 0) <= item["total_minor"] <= limits.get("amount_max", ac.MAX_MINOR):
            continue
        if (
            params.get("contact_id")
            and item["contact_id"] != params["contact_id"]
            or params.get("status")
            and item["status"] != params["status"]
        ):
            continue
        metadata = json.loads(item["metadata_json"])
        shipping = conn.execute(
            "SELECT region,sales_person FROM trade_shipping WHERE trade_document_id=?", (item["id"],)
        ).fetchone()
        sales = (
            shipping["sales_person"]
            if shipping and shipping["sales_person"]
            else metadata.get("sales_person", "")
        )
        region = shipping["region"] if shipping else ""
        if (
            params.get("sales")
            and params["sales"].strip().casefold() not in sales.casefold()
            or params.get("region")
            and params["region"].strip().casefold() not in region.casefold()
        ):
            continue
        if params.get("tag_id") and params["tag_id"] not in metadata.get("tag_ids", []):
            continue
        if (
            query
            and query not in " ".join([item["number"], item["contact_name"], item["description"]]).casefold()
        ):
            continue
        if params.get("product_id") or params.get("warehouse_id"):
            if not conn.execute(
                "SELECT 1 FROM trade_lines WHERE trade_document_id=? AND (?='' OR product_id=?) AND (?='' OR warehouse_id=?) LIMIT 1",
                (
                    item["id"],
                    params.get("product_id", ""),
                    params.get("product_id", ""),
                    params.get("warehouse_id", ""),
                    params.get("warehouse_id", ""),
                ),
            ).fetchone():
                continue
        if kind == "invoice":
            open_minor = item["open_minor"]
            paid_state = (
                "void"
                if item["status"] == "void"
                else "credit"
                if open_minor < 0
                else "paid"
                if open_minor == 0
                else "partial"
                if open_minor < item["total_minor"]
                else "unpaid"
            )
            item["settlement_status"] = paid_state
            if params.get("paid_status") and params["paid_status"] != paid_state:
                continue
            if dates.get("paid_start") or dates.get("paid_end"):
                payment_dates = [
                    row[0]
                    for row in conn.execute(
                        "SELECT d.effective_date FROM trade_allocations a JOIN trade_documents d ON d.id=a.payment_id WHERE a.invoice_id=? AND d.status='posted' UNION SELECT d.effective_date FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.invoice_id=? AND d.status='posted'",
                        (item["id"], item["id"]),
                    )
                ]
                if not any(
                    dates.get("paid_start", "") <= day <= dates.get("paid_end", "9999-12-31")
                    for day in payment_dates
                ):
                    continue
        yield item


def trade_records(conn: sqlite3.Connection, params: dict[str, str]) -> list[dict[str, Any]]:
    """Compatibility helper; list pages/export use the bounded iterator directly."""
    return list(iter_trade_records(conn, params))


def bulk_transition(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "trade.bulk.transition", key, data):
            return result
        ids = data.get("document_ids")
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= 100
            or any(not isinstance(value, str) for value in ids)
            or len(set(str(value) for value in ids)) != len(ids)
        ):
            raise ac.ValidationError("Pilih 1–100 dokumen unik.")
        filters = data.get("filters", {})
        if (
            not isinstance(filters, dict)
            or any(not isinstance(value, str) for value in filters.values())
            or filters.get("kind") not in {"quote", "order"}
        ):
            raise ac.ValidationError("Aksi massal hanya berlaku pada penawaran/pemesanan belum terposting.")
        allowed = {item["id"] for item in iter_trade_records(conn, filters) if item["id"] in ids}
        if any(record_id not in allowed for record_id in ids):
            raise ac.ValidationError("Pilihan dokumen tidak sesuai hasil filter/perusahaan aktif.")
        for record_id in ids:
            trade.transition_document(
                conn, actor, {"document_id": record_id, "status": data.get("status")}, uid()
            )
        result = uid()
        audit(
            conn,
            actor["id"],
            "trade.bulk.transition",
            "trade_batch",
            result,
            {"document_ids": ids, "status": data.get("status"), "filters": filters},
        )
        ac.remember(conn, actor, "trade.bulk.transition", key, data, result)
        return result


HELP_ARTICLES = [
    {
        "id": "mulai-lokal",
        "title": "Mulai bekerja dengan perusahaan lokal",
        "category": "Dasar",
        "body": "Pilih perusahaan dari menu perusahaan. Semua master, transaksi, lampiran dan laporan mengikuti keanggotaan perusahaan aktif. Data contoh bersifat sintetis. Jangan menganggap data awal sebagai sejarah bisnis yang lengkap.",
    },
    {
        "id": "jurnal-koreksi",
        "title": "Mengoreksi transaksi yang sudah diposting",
        "category": "Akuntansi",
        "body": "Jurnal terposting tidak dapat ditimpa. Buka dokumen asal dan gunakan alur koreksi atau pembalik pada modul terkait. Koreksi membuat pembalik dan dokumen pengganti secara atomik. Pembayaran atau dokumen turunan dapat menghalangi pembalik sampai relasinya diselesaikan.",
    },
    {
        "id": "stok-rata-rata",
        "title": "Mengapa persediaan memakai Averaging?",
        "category": "Inventori",
        "body": "Nilai keluar memakai rata-rata tertimbang. Persediaan negatif ditolak. FIFO tidak tersedia dan tidak dapat diaktifkan. Gudang dan mutasi memiliki tanggal efektif; transaksi mundur yang melanggar urutan biaya ditolak.",
    },
    {
        "id": "material-produksi",
        "title": "Permintaan material dan produksi",
        "category": "Inventori",
        "body": "Permintaan material belum mencadangkan atau mengeluarkan stok. Pengeluaran material memindahkan nilai ke akun proses atau beban. Produksi BOM mengambil stok gudang secara langsung; produksi tidak otomatis memakai material yang sebelumnya sudah dikeluarkan ke akun proses.",
    },
    {
        "id": "periode-terkunci",
        "title": "Tanggal terkunci dan perbandingan historis",
        "category": "Akuntansi",
        "body": "Transaksi pada atau sebelum tanggal kunci ditolak. Saldo pembukaan adalah otoritas jurnal awal; pembanding adalah data pembanding nonposting. Jangan memasukkan periode historis dua kali sebagai saldo pembukaan dan jurnal sejarah yang sama.",
    },
    {
        "id": "ekspor-laporan",
        "title": "Filter, ekspor dan cetak laporan",
        "category": "Laporan",
        "body": "Katalog menampilkan filter yang benar-benar didukung tiap laporan. Ekspor memuat seluruh hasil filter, bukan hanya halaman tabel. XLSX asli menjaga angka besar sebagai teks presisi. Laporan yang belum dapat dihitung menampilkan alasan; status itu tidak berarti saldo nol. Histori audit menggunakan hari UTC.",
    },
    {
        "id": "pajak-komisi-biaya",
        "title": "Memilih pajak, komisi dan biaya pembayaran",
        "category": "Perdagangan",
        "body": "Pajak dipilih per baris dan harus memiliki akun sesuai sisi transaksi. Komisi penjualan membutuhkan definisi komisi serta kontak penerima. Biaya konfigurasi dipilih saat pelunasan dan dihitung dari alokasi; biaya bank manual menambah biaya tersebut. Definisi dipotret saat transaksi, sehingga perubahan pengaturan tidak menulis ulang sejarah.",
    },
    {
        "id": "bantuan-migrasi",
        "title": "Apakah aplikasi sudah siap memigrasikan data bisnis?",
        "category": "Dasar",
        "body": "Belum. Staging hanya menerima sumber sintetis dan memvalidasi relasi serta kontrol sebelum impor. Migrasi nyata memerlukan izin terpisah, bukti seluruh sejarah, simulasi, dan rekonsiliasi per periode. Tidak ada data sumber atau integrasi eksternal yang diaktifkan oleh bantuan ini.",
    },
]


def help_articles(query: str = "", category: str = "") -> list[dict[str, str]]:
    needle = query.strip().casefold()
    return [
        dict(item)
        for item in HELP_ARTICLES
        if (not category or item["category"] == category)
        and (not needle or needle in " ".join(item.values()).casefold())
    ]
