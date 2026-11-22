"""Local report families mapped to every observed source report leaf.

Values stay integer minor/milli units. A blocked descriptor is never a zero-valued report.
The caller supplies an already-authorized company connection; this module never opens one.
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any

from . import accounting as ac
from . import contact_controls, financial_classification, inventory, trade
from .db import ROOT

FAMILIES: dict[str, tuple[str, str]] = {
    "Pencairan Payment Connect Kledo": ("provider", "settlements"),
    "Transaksi Payment Gateway Kledo": ("provider", "gateway"),
    "Laporan E-meterai": ("provider", "stamps"),
    "Ekspor": ("history", "export"),
    "Ongkos Kirim per Ekspedisi": ("trade", "shipping"),
    "Detil Klaim Biaya": ("expenses", "claims"),
    "Kuota Stok Gudang": ("inventory", "quota"),
    "Buku Besar Pembantu": ("ledger", "subsidiary"),
    "Laba Rugi": ("ledger", "profit"),
    "Perubahan Modal": ("ledger", "equity"),
    "Neraca": ("ledger", "balance"),
    "Buku Besar": ("ledger", "ledger"),
    "Jurnal": ("ledger", "journal"),
    "Trial Balance": ("ledger", "trial"),
    "Arus Kas": ("cash", "cashflow"),
    "Proyeksi Arus Kas": ("cash", "projection"),
    "Ringkasan Eksekutif": ("ledger", "executive"),
    "Ringkasan Bank": ("cash", "bank"),
    "Saldo Bank": ("cash", "bank"),
    "Total Penjualan": ("trade", "sale_period"),
    "Laba Rugi (Live Dashboard)": ("ledger", "profit"),
    "Ringkasan Aset Tetap": ("assets", "summary"),
    "Detil Aset Tetap": ("assets", "detail"),
    "Pelepasan Aset": ("assets", "disposal"),
    "Attachment": ("history", "attachment"),
    "Import": ("history", "import"),
    "Laporan Aktivitas Tim": ("history", "audit"),
    "Ringkasan Inventori": ("inventory", "summary"),
    "Pergerakan Stok Produk": ("inventory", "movements"),
    "Laporan Penyesuaian Stok": ("inventory", "adjustment"),
    "Laporan Transfer Gudang": ("inventory", "transfer"),
    "Pergerakan Stok Inventori": ("inventory", "movements"),
    "Ringkasan Stok Gudang": ("inventory", "warehouse"),
    "Pergerakan Stok Gudang": ("inventory", "movements"),
    "Laporan Produksi": ("inventory", "production"),
    "Laporan Audit Produksi": ("inventory", "production_audit"),
    "Stok Hampir Habis": ("inventory", "low_stock"),
    "Perputaran Persediaan Barang": ("inventory", "turnover"),
    "Laporan Pemenuhan Permintaan Material": ("inventory", "material_fulfillment"),
    "Laporan Riwayat Pemakaian Material": ("inventory", "material_usage"),
    "Laporan Pemakaian Material per Tag": ("inventory", "material_tags"),
    "Hutang Piutang per Kontak": ("receivables", "both"),
    "Umur Piutang": ("receivables", "sale_aging"),
    "Laporan Piutang Pelanggan": ("receivables", "sale_contact"),
    "Saldo Piutang Termin": ("receivables", "sale_term"),
    "Tagihan Pelanggan": ("receivables", "sale_invoice"),
    "Umur Hutang": ("receivables", "purchase_aging"),
    "Laporan Hutang Vendor": ("receivables", "purchase_contact"),
    "Saldo Hutang Termin": ("receivables", "purchase_term"),
    "Tagihan Vendor": ("receivables", "purchase_invoice"),
    "Detail Penjualan": ("trade", "sale_detail"),
    "Detail Pembelian": ("trade", "purchase_detail"),
    "Credit Memo": ("trade", "sale_memo"),
    "Debit Memo": ("trade", "purchase_memo"),
    "Profitabilitas Produk": ("trade", "sale_profit_product"),
    "Profitabilitas per Tagihan": ("trade", "sale_profit_invoice"),
    "Pendapatan per Pelanggan": ("trade", "sale_contact"),
    "Penjualan per Produk": ("trade", "sale_product"),
    "Pemesanan per Produk": ("trade", "sale_order_product"),
    "Penjualan per Sales Person": ("trade", "sale_salesperson"),
    "Penjualan per Sales": ("trade", "sale_salesperson"),
    "Pengiriman Penjualan": ("trade", "sale_delivery"),
    "Pelunasan Pembayaran Tagihan": ("trade", "sale_settlement"),
    "Rekap Pembayaran Pelanggan": ("trade", "sale_payment"),
    "Penjualan per Kategori Produk": ("trade", "sale_category"),
    "Penjualan Produk per Pelanggan": ("trade", "sale_product_contact"),
    "Penjualan per Periode": ("trade", "sale_period"),
    "Penjualan per Region": ("trade", "sale_region"),
    "Laporan Riwayat Harga Jual Produk": ("trade", "sale_price_history"),
    "Retur Per Produk": ("trade", "sale_return_product"),
    "Pembelian per Produk": ("trade", "purchase_product"),
    "Retur Pembelian Per Produk": ("trade", "purchase_return_product"),
    "Pembelian per Vendor": ("trade", "purchase_contact"),
    "Pengiriman Pembelian": ("trade", "purchase_delivery"),
    "Pelunasan Pembayaran Tagihan Pembelian": ("trade", "purchase_settlement"),
    "Pembelian Produk per Vendor": ("trade", "purchase_product_contact"),
    "Pembelian per Periode": ("trade", "purchase_period"),
    "Pembelian per Region": ("trade", "purchase_region"),
    "Biaya per Kontak": ("expenses", "contact"),
    "Pajak Penjualan": ("trade", "sale_tax"),
    "Pajak Pemotongan": ("trade", "withholding"),
    "Daftar Harga per Satuan": ("inventory", "unit_prices"),
}
BLOCKERS: dict[str, str] = {}


def _filters(family: str, variant: str) -> list[str]:
    result = ["start", "end", "as_of"]
    if family == "ledger" and variant in {"ledger", "subsidiary"}:
        result += ["account_id"]
    if family == "inventory" and variant in {
        "summary",
        "warehouse",
        "low_stock",
        "movements",
        "adjustment",
        "transfer",
        "production",
        "quota",
    }:
        result += ["warehouse_id", "product_id"]
    if family == "inventory" and variant in {"material_usage", "material_tags"}:
        result += ["tag_id"]
    if family == "trade" and variant != "shipping":
        result += ["contact_id"]
        if (
            not any(variant.endswith(x) for x in ["settlement", "payment", "memo", "tax"])
            and variant != "withholding"
        ):
            result += ["product_id"]
    if family == "expenses":
        result += ["contact_id"]
    return result


def _slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


@lru_cache(maxsize=1)
def _descriptors() -> tuple[dict[str, Any], ...]:
    evidence = json.loads((ROOT / "docs" / "evidence-scope.json").read_text())
    result = []
    for leaf in evidence["scope_rows"]:
        if leaf["group"] != "Laporan":
            continue
        name, scope = leaf["page"], leaf["target_scope"]
        family, variant = FAMILIES.get(name, ("unavailable", ""))
        excluded = scope.startswith("excluded_")
        reason = (
            leaf["reason"]
            if excluded
            else BLOCKERS.get(
                name,
                ""
                if name in FAMILIES
                else "Belum ada perhitungan untuk leaf ini; implementasi tidak diklaim.",
            )
        )
        result.append(
            {
                "id": _slug(name),
                "name": name,
                "family": family,
                "variant": variant,
                "status": "excluded"
                if excluded
                else "blocked"
                if reason
                else "synthetic_adapter_only"
                if family == "provider"
                else "implemented",
                "source_scope": scope,
                "source_evidence": leaf["evidence_status"],
                "blocker": reason,
                "implementation": "local synthetic model; not source payload parity",
                "verification": "synthetic_adapter_only" if family == "provider" else "local_model_tested",
                "live_verified": False,
                "supported_filters": _filters(family, variant),
                "date_basis": "recorded_utc"
                if family == "history" or variant == "production_audit"
                else "effective_date",
            }
        )
    return tuple(result)


def catalog() -> list[dict[str, Any]]:
    from hosted_feature_guard import restricted_path
    return [{**item, "supported_filters": list(item["supported_filters"])} for item in _descriptors()
            if not restricted_path("/catalog/" + item["id"])]


def cash_tax_report(
    conn: sqlite3.Connection, params: dict[str, Any], *, page_only: bool = False
) -> dict[str, Any]:
    """Original Lajur cash-tax report, separate from source sales-tax leaves.

    The source catalog keeps its 94 observed descriptors. Cash journals are not
    silently folded into trade sales reports or official tax filing totals.
    """
    from . import bank_cash, history

    # Screen pagination must not retain all historical rows. Totals still cover
    # the complete filter, including signed reversal events, in one bounded
    # iterator pass. Print explicitly requests the full result; CSV uses its own
    # disk-spooled iterator and never calls this materialising print path.
    number, size = history.pagination(params) if page_only else (1, 50)
    offset = (number - 1) * size
    rows = []
    count = 0
    totals = dict.fromkeys(
        ("net_minor", "tax_minor", "total_minor", "tax_input_minor", "tax_output_minor"), 0
    )
    for row in bank_cash.tax_records(conn, params):
        if not page_only or offset <= count < offset + size:
            rows.append(row)
        count += 1
        for key in ("net_minor", "tax_minor", "total_minor"):
            totals[key] += row[key]
        side = "tax_input_minor" if row["direction"] == "spend" else "tax_output_minor"
        totals[side] += row["tax_minor"]
    page = history.Page(rows, count, number, size)
    if page_only and number > page.pages:
        raise ac.ValidationError("Halaman melewati hasil filter. Kembali ke halaman pertama.")
    result = _result(
        _columns(
            ("date", "Tanggal peristiwa", "text"),
            ("number", "Transaksi kas", "text"),
            ("line", "Baris", "integer"),
            ("event", "Peristiwa", "text"),
            ("direction", "Arah kas", "text"),
            ("contact", "Kontak", "text"),
            ("tax_name", "Pajak", "text"),
            ("rate", "Tarif (%)", "text"),
            ("tax_account_code", "Kode akun pajak", "text"),
            ("tax_account_name", "Nama akun pajak", "text"),
            ("net_minor", "Dasar baris berpajak", "money"),
            ("tax_minor", "Pajak", "money"),
            ("total_minor", "Jumlah baris berpajak", "money"),
        ),
        rows,
        totals,
        [
            "Laporan lokal khusus pajak pada transaksi Kirim/Terima uang. Pajak Penjualan dalam katalog tetap khusus dokumen perdagangan; jangan menjumlahkan kedua laporan tanpa memeriksa cakupannya.",
            "Peristiwa awal tetap pada tanggal awal. Pembalik menyumbang nilai negatif pada tanggal pembalik; snapshot tarif/akun tidak dihitung ulang.",
            "Hanya baris dengan pajak konfigurasi yang ditampilkan, termasuk tarif nol. Baris tanpa pajak tidak dihitung sebagai dasar pajak. Ini bukan faktur pajak atau laporan kepatuhan/Coretax.",
        ],
    )
    if page_only:
        result["page"] = page
    return result


def _columns(*fields: tuple[str, str, str]) -> list[dict[str, str]]:
    return [{"key": key, "label": label, "type": type_} for key, label, type_ in fields]


def _result(
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    totals: dict[str, Any] | None = None,
    notes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "columns": columns,
        "rows": rows,
        "totals": totals or {},
        "notes": notes or [],
        "money_columns": [x["key"] for x in columns if x["type"] == "money"],
        "quantity_columns": [x["key"] for x in columns if x["type"] == "quantity"],
    }


def _metadata(conn: sqlite3.Connection, kind: str, identity: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT metadata_json FROM master_extensions WHERE entity_kind=? AND entity_id=?", (kind, identity)
    ).fetchone()
    return json.loads(row[0]) if row else {}


def _force(conn: sqlite3.Connection, row: dict[str, Any] | sqlite3.Row, end: str, table: str) -> bool:
    if row["effective_date"] > end:
        return False
    if row["status"] == "posted":
        return True
    if row["status"] == "void" and row["reversed_by"]:
        # table is supplied only from the fixed internal allowlist below.
        if table not in {"documents", "trade_documents"}:
            raise ac.ValidationError("Jenis sumber tidak valid.")
        reversal = conn.execute(
            {
                "documents": "SELECT effective_date FROM documents WHERE id=?",
                "trade_documents": "SELECT effective_date FROM trade_documents WHERE id=?",
            }[table],
            (row["reversed_by"],),
        ).fetchone()
        return bool(reversal and reversal[0] > end)
    return False


def _invoices(
    conn: sqlite3.Connection, end: str, side: str | None = None, *, include_claims: bool = False
) -> list[dict[str, Any]]:
    rows = []
    if side in {None, "sale"}:
        for record in conn.execute(
            "SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.kind='invoice' AND effective_date<=?",
            (end,),
        ):
            if not _force(conn, record, end, "documents"):
                continue
            paid = 0
            for payment in conn.execute(
                "SELECT p.*,l.amount_minor allocated FROM document_links l JOIN documents p ON p.id=l.source_document_id WHERE l.target_document_id=? AND l.relation='payment'",
                (record["id"],),
            ):
                if _force(conn, payment, end, "documents"):
                    paid += payment["allocated"]
            rows.append(
                {
                    "id": record["id"],
                    "domain": "ledger",
                    "side": "sale",
                    "number": record["number"],
                    "date": record["effective_date"],
                    "due": record["due_date"] or record["effective_date"],
                    "contact_id": record["contact_id"],
                    "contact": record["contact"] or "Tanpa kontak",
                    "total_minor": record["total_minor"],
                    "open_minor": record["total_minor"] - paid,
                    "metadata": {},
                    "_url": "/documents/" + record["id"],
                }
            )
    for record in conn.execute(
        "SELECT d.*,c.name contact FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE d.kind='invoice' AND effective_date<=? AND (? IS NULL OR side=?)",
        (end, side, side),
    ):
        if _force(conn, record, end, "trade_documents"):
            rows.append(
                {
                    "id": record["id"],
                    "domain": "trade",
                    "side": record["side"],
                    "number": record["number"],
                    "date": record["effective_date"],
                    "due": record["due_date"] or record["effective_date"],
                    "contact_id": record["contact_id"],
                    "contact": record["contact"],
                    "total_minor": record["total_minor"],
                    "open_minor": trade.open_amount(conn, record["id"], end),
                    "metadata": json.loads(record["metadata_json"]),
                    "_url": "/trade/" + record["id"],
                }
            )
    if include_claims and side in {None, "purchase"}:
        from .enhancements import list_claims

        for claim in list_claims(conn, end):
            if claim["recognized_minor"]:
                rows.append(
                    {
                        "id": claim["id"],
                        "domain": "claim",
                        "side": "purchase",
                        "number": claim["number"],
                        "date": claim["approval"]["effective_date"],
                        "due": claim["due_date"],
                        "contact_id": claim["contact_id"],
                        "contact": claim["contact"],
                        "contact_kind": claim["contact_kind"],
                        "total_minor": claim["recognized_minor"],
                        "open_minor": claim["open_minor"],
                        "metadata": {},
                        "_url": "/claims/" + claim["id"],
                    }
                )
    return rows


def _receivables(conn: sqlite3.Connection, variant: str, end: str) -> dict[str, Any]:
    side = "purchase" if variant.startswith("purchase") else "sale" if variant.startswith("sale") else None
    invoices = _invoices(conn, end, side, include_claims=True)
    if side == "purchase":
        invoices = [x for x in invoices if x.get("domain") != "claim" or x.get("contact_kind") == "vendor"]
    totals = {
        "receivable_minor": sum(x["open_minor"] for x in _invoices(conn, end, "sale", include_claims=True)),
        "payable_minor": sum(x["open_minor"] for x in _invoices(conn, end, "purchase", include_claims=True)),
    }
    tb = ac.trial_balance(conn, "0001-01-01", end)
    totals["ledger_receivable_minor"] = sum(
        x["closing"] for x in tb if x["id"] in contact_controls.control_ids(conn, "sale")
    )
    payable_accounts = {
        x[0]
        for x in conn.execute(
            "SELECT id FROM accounts WHERE system_role IN ('payable','employee_claims','expense_payable')"
        )
    }
    payable_accounts |= contact_controls.control_ids(conn, "purchase")
    totals["ledger_payable_minor"] = -sum(x["closing"] for x in tb if x["id"] in payable_accounts)
    totals["receivable_difference_minor"] = totals["ledger_receivable_minor"] - totals["receivable_minor"]
    totals["payable_difference_minor"] = totals["ledger_payable_minor"] - totals["payable_minor"]
    notes = [
        "Saldo dokumen per tanggal akhir, termasuk pembayaran/retur/memo yang efektif sampai tanggal itu. Saldo kredit negatif ditampilkan, tidak dipangkas.",
        "Selisih terhadap ledger ditampilkan karena jurnal manual tanpa alokasi kontak tidak otomatis menjadi tagihan.",
    ]
    if variant.endswith("invoice"):
        return _result(
            _columns(
                ("number", "Tagihan", "text"),
                ("contact", "Kontak", "text"),
                ("date", "Tanggal", "text"),
                ("due", "Jatuh tempo", "text"),
                ("total_minor", "Total", "money"),
                ("open_minor", "Sisa per tanggal akhir", "money"),
            ),
            [x for x in invoices if x["open_minor"]],
            totals,
            notes,
        )
    group: dict[tuple[str, str], dict[str, Any]] = {}
    for item in invoices:
        label = item["contact"]
        group_id = item["contact_id"] or ""
        if variant.endswith("term"):
            term_id = item["metadata"].get("term_id")
            term = (
                conn.execute(
                    "SELECT name FROM configuration_records WHERE id=? AND kind='term'", (term_id,)
                ).fetchone()
                if term_id
                else None
            )
            label = term[0] if term else "Tanpa termin terkonfigurasi"
            group_id = term_id or ""
        key = (item["side"], group_id)
        row = group.setdefault(
            key,
            {
                "side": item["side"],
                "group": label,
                "group_id": group_id,
                "open_minor": 0,
                "not_due_minor": 0,
                "days_1_30_minor": 0,
                "days_31_60_minor": 0,
                "days_61_90_minor": 0,
                "days_over_90_minor": 0,
                "documents": 0,
            },
        )
        if not item["open_minor"]:
            continue
        row["open_minor"] += item["open_minor"]
        row["documents"] += 1
        age = (date.fromisoformat(end) - date.fromisoformat(item["due"])).days
        bucket = (
            "not_due_minor"
            if age <= 0
            else "days_1_30_minor"
            if age <= 30
            else "days_31_60_minor"
            if age <= 60
            else "days_61_90_minor"
            if age <= 90
            else "days_over_90_minor"
        )
        row[bucket] += item["open_minor"]
    columns = _columns(
        ("side", "Sisi", "text"),
        ("group", "Kontak / termin", "text"),
        ("documents", "Tagihan terbuka", "integer"),
        ("open_minor", "Sisa", "money"),
    )
    if variant.endswith("aging"):
        columns += _columns(
            ("not_due_minor", "Belum jatuh tempo", "money"),
            ("days_1_30_minor", "1–30 hari", "money"),
            ("days_31_60_minor", "31–60 hari", "money"),
            ("days_61_90_minor", "61–90 hari", "money"),
            ("days_over_90_minor", ">90 hari", "money"),
        )
    return _result(columns, list(group.values()), totals, notes)


def _ledger(
    conn: sqlite3.Connection, variant: str, start: str, end: str, params: dict[str, Any]
) -> dict[str, Any]:
    tb = ac.trial_balance(conn, start, end)
    if variant == "trial":
        return _result(
            _columns(
                ("code", "Kode", "text"),
                ("name", "Akun", "text"),
                ("opening", "Awal D+/K−", "money"),
                ("debit", "Debit", "money"),
                ("credit", "Kredit", "money"),
                ("closing", "Akhir D+/K−", "money"),
            ),
            tb,
            {
                "opening_minor": sum(x["opening"] for x in tb),
                "debit_minor": sum(x["debit"] for x in tb),
                "credit_minor": sum(x["credit"] for x in tb),
                "closing_minor": sum(x["closing"] for x in tb),
            },
        )
    if variant in {"profit", "balance", "equity", "executive"}:
        from .periods import performance_trial_balance

        performance = performance_trial_balance(conn, start, end)
        revenue = sum(x["credit"] - x["debit"] for x in performance if x["kind"] == "revenue")
        expense = sum(x["debit"] - x["credit"] for x in performance if x["kind"] == "expense")
        profit = revenue - expense
        totals = {"revenue_minor": revenue, "expense_minor": expense, "profit_minor": profit}
        classification = financial_classification.metrics(conn, performance, profit)
        totals.update(classification["totals"])
        if variant == "profit":
            rows = [
                {
                    "kind": ac.KINDS[x["kind"]],
                    "code": x["code"],
                    "name": x["name"],
                    "amount_minor": x["credit"] - x["debit"]
                    if x["kind"] == "revenue"
                    else x["debit"] - x["credit"],
                    "_url": "/reports?report=ledger&account=" + x["id"] + "&start=" + start + "&end=" + end,
                }
                for x in performance
                if x["kind"] in {"revenue", "expense"}
            ]
            result = _result(
                _columns(
                    ("kind", "Kelompok", "text"),
                    ("code", "Kode", "text"),
                    ("name", "Akun", "text"),
                    ("amount_minor", "Nominal periode", "money"),
                ),
                rows,
                totals,
                [
                    "Laba rugi kinerja mengecualikan journal tutup/buka tahun; pemindahan hasil ke ekuitas tidak menghapus pendapatan/beban periode.",
                    classification["note"],
                ],
            )
            result["financial_classification"] = classification["snapshot"]
            return result
        assets = sum(x["closing"] for x in tb if x["kind"] == "asset")
        liabilities = -sum(x["closing"] for x in tb if x["kind"] == "liability")
        equity = -sum(x["closing"] for x in tb if x["kind"] == "equity")
        cumulative_profit = -sum(x["closing"] for x in tb if x["kind"] in {"revenue", "expense"})
        totals.update(
            {
                "assets_minor": assets,
                "liabilities_minor": liabilities,
                "capital_minor": equity,
                "cumulative_profit_minor": cumulative_profit,
                "balance_difference_minor": assets - liabilities - equity - cumulative_profit,
            }
        )
        if variant == "balance":
            rows = [
                {
                    "kind": ac.KINDS[x["kind"]],
                    "name": x["name"],
                    "amount_minor": x["closing"] if x["kind"] == "asset" else -x["closing"],
                }
                for x in tb
                if x["kind"] in {"asset", "liability", "equity"}
            ]
            rows.append(
                {
                    "kind": "Ekuitas",
                    "name": "Laba tersisa yang belum dipindahkan ke ekuitas",
                    "amount_minor": cumulative_profit,
                }
            )
            return _result(
                _columns(
                    ("kind", "Kelompok", "text"),
                    ("name", "Akun", "text"),
                    ("amount_minor", "Saldo akhir", "money"),
                ),
                rows,
                totals,
                [
                    "Posisi memakai trial balance asli termasuk tutup/buka tahun. Laba tersisa belum ditransfer ke ekuitas; laba yang sudah ditutup berada pada akun ekuitas sehingga tidak dihitung dua kali."
                ],
            )
        if variant == "equity":
            opening_capital = -sum(x["opening"] for x in tb if x["kind"] == "equity")
            opening_earnings = -sum(x["opening"] for x in tb if x["kind"] in {"revenue", "expense"})
            capital_movement = sum(x["credit"] - x["debit"] for x in performance if x["kind"] == "equity")
            rows = [
                {
                    "label": "Ekuitas awal termasuk laba kumulatif",
                    "amount_minor": opening_capital + opening_earnings,
                },
                {
                    "label": "Mutasi langsung ekuitas di luar tutup/buka tahun",
                    "amount_minor": capital_movement,
                },
                {"label": "Laba rugi periode", "amount_minor": profit},
                {
                    "label": "Ekuitas akhir termasuk laba kumulatif",
                    "amount_minor": equity + cumulative_profit,
                },
            ]
            totals["equity_bridge_difference_minor"] = (
                rows[0]["amount_minor"] + capital_movement + profit - rows[-1]["amount_minor"]
            )
            return _result(
                _columns(("label", "Komponen", "text"), ("amount_minor", "Nominal", "money")),
                rows,
                totals,
                [
                    "Ekuitas awal/akhir memakai posisi ledger asli. Mutasi langsung dan laba periode mengecualikan journal tutup/buka tahun; transfer laba ke ekuitas bukan setoran modal baru."
                ],
            )
        open_totals = _receivables(conn, "both", end)["totals"]
        totals.update(open_totals)
        return _result(
            _columns(("label", "Indikator", "text"), ("amount_minor", "Nilai", "money")),
            [{"label": key, "amount_minor": value} for key, value in totals.items()],
            totals,
        )
    account_id = str(
        params.get("account_id")
        or params.get("account")
        or ac.system_account(conn, "receivable" if variant == "subsidiary" else "bank")
    )
    if variant == "ledger":
        opening, rows = ac.ledger(conn, account_id, start, end)
        for row in rows:
            row["_url"] = "/documents/" + row["document_id"]
        return _result(
            _columns(
                ("effective_date", "Tanggal", "text"),
                ("number", "Sumber", "text"),
                ("description", "Keterangan", "text"),
                ("debit_minor", "Debit", "money"),
                ("credit_minor", "Kredit", "money"),
                ("balance", "Saldo D+/K−", "money"),
            ),
            rows,
            {"opening_minor": opening, "closing_minor": rows[-1]["balance"] if rows else opening},
        )
    if variant == "subsidiary":
        ac.account_for_reporting(conn, account_id)
        rows = [
            dict(x)
            for x in conn.execute(
                """SELECT COALESCE(c.name,'Tanpa kontak') contact,d.contact_id,
        COALESCE(SUM(CASE WHEN e.effective_date<? THEN l.debit_minor-l.credit_minor ELSE 0 END),0) opening_minor,
        COALESCE(SUM(CASE WHEN e.effective_date>=? THEN l.debit_minor ELSE 0 END),0) debit_minor,
        COALESCE(SUM(CASE WHEN e.effective_date>=? THEN l.credit_minor ELSE 0 END),0) credit_minor
        FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id
        LEFT JOIN contacts c ON c.id=d.contact_id WHERE l.account_id=? AND e.state='posted' AND e.effective_date<=?
        GROUP BY d.contact_id ORDER BY contact""",
                (start, start, start, account_id, end),
            )
        ]
        for row in rows:
            row["closing_minor"] = row["opening_minor"] + row["debit_minor"] - row["credit_minor"]
        return _result(
            _columns(
                ("contact", "Kontak", "text"),
                ("opening_minor", "Awal", "money"),
                ("debit_minor", "Debit", "money"),
                ("credit_minor", "Kredit", "money"),
                ("closing_minor", "Akhir D+/K−", "money"),
            ),
            rows,
            {"closing_minor": sum(x["closing_minor"] for x in rows)},
        )
    rows = [
        dict(x)
        for x in conn.execute(
            """SELECT e.effective_date,d.id document_id,d.number,a.code,a.name,l.description,l.debit_minor,l.credit_minor
       FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN documents d ON d.id=e.document_id
       JOIN accounts a ON a.id=l.account_id WHERE e.state='posted' AND e.effective_date BETWEEN ? AND ? ORDER BY e.effective_date,e.rowid,l.rowid""",
            (start, end),
        )
    ]
    for row in rows:
        row["_url"] = "/documents/" + row["document_id"]
    return _result(
        _columns(
            ("effective_date", "Tanggal", "text"),
            ("number", "Sumber", "text"),
            ("code", "Kode akun", "text"),
            ("name", "Akun", "text"),
            ("debit_minor", "Debit", "money"),
            ("credit_minor", "Kredit", "money"),
        ),
        rows,
        {
            "debit_minor": sum(x["debit_minor"] for x in rows),
            "credit_minor": sum(x["credit_minor"] for x in rows),
        },
    )


def _cash_account_category(row: dict[str, Any], fixed_accounts: set[str]) -> str:
    role = row.get("system_role") or ""
    if role == "provider_mock_suspense":
        return "unclassified"
    if row["account_id"] in fixed_accounts:
        return "investing"
    if row["kind"] == "equity":
        return "financing"
    if row["kind"] in {"revenue", "expense"} or role in {
        "inventory",
        "receivable",
        "payable",
        "grni",
        "customer_advance",
        "supplier_advance",
        "employee_claims",
        "expense_payable",
        "commission_payable",
        "tax_input",
        "tax_output",
        "withholding_receivable",
        "withholding_payable",
    }:
        return "operating"
    return "unclassified"


def _cash_entry_category(
    conn: sqlite3.Connection,
    entry: dict[str, Any],
    bank_ids: set[str],
    fixed_accounts: set[str],
    inventory_accounts: set[str],
    seen: set[str] | None = None,
) -> tuple[str, str]:
    seen = set() if seen is None else seen
    if entry["id"] in seen:
        return "unclassified", "Rantai pembalik tidak dapat ditelusuri secara unik."
    seen.add(entry["id"])
    if entry["reversal_of"]:
        original = conn.execute(
            "SELECT e.*,d.kind document_kind FROM journal_entries e JOIN documents d ON d.id=e.document_id WHERE e.id=?",
            (entry["reversal_of"],),
        ).fetchone()
        if not original:
            return "unclassified", "Sumber pembalik tidak ditemukan."
        category, basis = _cash_entry_category(
            conn, dict(original), bank_ids, fixed_accounts, inventory_accounts, seen
        )
        return category, "Pembalik mengikuti sumber: " + basis
    if entry["document_kind"] == "opening":
        return "opening", "Saldo pembukaan dipisahkan dari arus kas aktivitas."
    lines = [
        dict(x)
        for x in conn.execute(
            "SELECT l.*,a.kind,a.system_role FROM journal_lines l JOIN accounts a ON a.id=l.account_id WHERE entry_id=?",
            (entry["id"],),
        )
    ]
    counter = [x for x in lines if x["account_id"] not in bank_ids]
    if not counter:
        return "transfer", "Hanya rekening kas/bank: transfer internal, arus kas konsolidasi nol."
    if conn.execute(
        "SELECT 1 FROM provider_settlements WHERE ledger_document_id=?", (entry["document_id"],)
    ).fetchone():
        return (
            "unclassified",
            "Journal mock provider sintetis, bukan settlement nyata; tidak diasumsikan pendanaan.",
        )
    if conn.execute("SELECT 1 FROM asset_events WHERE document_id=?", (entry["document_id"],)).fetchone():
        return (
            "investing",
            "Peristiwa registrasi/upgrade/pelepasan aset terdaftar; gain/loss/akumulasi pendamping bersifat nonkas.",
        )
    source = conn.execute(
        "SELECT * FROM trade_documents WHERE ledger_document_id=?", (entry["document_id"],)
    ).fetchone()
    if source and source["kind"] == "payment":
        invoice_ids = [
            x[0]
            for x in conn.execute(
                "SELECT invoice_id FROM trade_allocations WHERE payment_id=? UNION SELECT invoice_id FROM trade_refunds WHERE refund_id=?",
                (source["id"], source["id"]),
            )
        ]
        categories: set[str] = set()
        for invoice_id in invoice_ids:
            for item in conn.execute(
                "SELECT l.account_id,a.kind,a.system_role FROM trade_lines l JOIN accounts a ON a.id=l.account_id WHERE trade_document_id=?",
                (invoice_id,),
            ):
                row = dict(item)
                categories.add(
                    "operating"
                    if row["account_id"] in inventory_accounts
                    else _cash_account_category(row, fixed_accounts)
                )
        if categories and categories != {"operating"}:
            # Even an allocated invoice can mix fixed assets and operating products. A partial
            # cash settlement/discount/fee supplies no exact allocation to those source lines.
            if categories == {"investing"} and not any(x["kind"] in {"revenue", "expense"} for x in counter):
                return (
                    "investing",
                    "Pembayaran invoice seluruhnya untuk akun aset tetap terdaftar, tanpa fee/diskon campuran.",
                )
            return (
                "unclassified",
                "Alokasi pembayaran/refund terkait invoice bercampur/tujuan aset belum jelas; tidak membagi kas ke baris invoice secara perkiraan.",
            )
    categories = {
        "operating" if x["account_id"] in inventory_accounts else _cash_account_category(x, fixed_accounts)
        for x in counter
    }
    banks = [x for x in lines if x["account_id"] in bank_ids]
    if (
        any(x["debit_minor"] for x in banks)
        and any(x["credit_minor"] for x in banks)
        and any(x["debit_minor"] for x in counter)
        and any(x["credit_minor"] for x in counter)
    ):
        return (
            "unclassified",
            "Bank masuk/keluar dan akun lawan dua arah dalam satu journal; alokasi transfer versus penerimaan/pembayaran ambigu.",
        )
    if len(categories) == 1 and "unclassified" not in categories:
        category = next(iter(categories))
        return category, {
            "operating": "Akun operasi (pendapatan/beban/perdagangan/pajak/klaim); uang muka dagang memakai kebijakan operasi lokal.",
            "investing": "Seluruh akun lawan merupakan aset tetap terdaftar.",
            "financing": "Seluruh akun lawan merupakan ekuitas: setoran/penarikan modal.",
        }[category]
    return (
        "unclassified",
        "Akun lawan campuran atau aset/liabilitas tanpa tujuan arus kas yang terbukti; tidak dialokasikan secara perkiraan.",
    )


def _direct_cashflow(
    conn: sqlite3.Connection, start: str, end: str, bank_ids: set[str], opening: int, closing: int
) -> dict[str, Any]:
    fixed_accounts = {
        x[0]
        for x in conn.execute(
            "SELECT p.asset_account_id FROM asset_profiles p JOIN documents d ON d.id=p.registration_document_id WHERE d.effective_date<=? UNION SELECT p.accumulated_account_id FROM asset_profiles p JOIN documents d ON d.id=p.registration_document_id WHERE d.effective_date<=?",
            (end, end),
        )
    }
    inventory_accounts = {x[0] for x in conn.execute("SELECT inventory_account_id FROM inventory_items")}
    inventory_accounts |= contact_controls.control_ids(conn)
    entries = [
        dict(x)
        for x in conn.execute(
            """SELECT e.*,d.kind document_kind,d.number,d.description document_description
        FROM journal_entries e JOIN documents d ON d.id=e.document_id
        WHERE e.state='posted' AND e.effective_date BETWEEN ? AND ? AND EXISTS(
          SELECT 1 FROM journal_lines l JOIN accounts a ON a.id=l.account_id WHERE l.entry_id=e.id
          AND (a.system_role='bank' OR EXISTS(SELECT 1 FROM bank_accounts b WHERE b.account_id=a.id)))
        ORDER BY e.effective_date,e.rowid""",
            (start, end),
        )
    ]
    labels = {
        "operating": "Operasi",
        "investing": "Investasi",
        "financing": "Pendanaan",
        "unclassified": "Belum terklasifikasi",
        "transfer": "Transfer internal",
        "opening": "Saldo pembukaan (bukan arus kas)",
    }
    rows = []
    for entry in entries:
        movements = [
            dict(x)
            for x in conn.execute(
                "SELECT l.id,l.account_id,a.code,a.name,l.debit_minor,l.credit_minor FROM journal_lines l JOIN accounts a ON a.id=l.account_id WHERE l.entry_id=? ORDER BY l.rowid",
                (entry["id"],),
            )
            if x["account_id"] in bank_ids
        ]
        amount = sum(x["debit_minor"] - x["credit_minor"] for x in movements)
        category, basis = _cash_entry_category(conn, entry, bank_ids, fixed_accounts, inventory_accounts)
        flow = amount if category not in {"opening", "transfer"} else 0
        rows.append(
            {
                "entry_id": entry["id"],
                "document_id": entry["document_id"],
                "effective_date": entry["effective_date"],
                "number": entry["number"],
                "description": entry["document_description"],
                "name": ", ".join(dict.fromkeys(x["code"] + " · " + x["name"] for x in movements)),
                "category": category,
                "classification": labels[category],
                "classification_basis": basis,
                "amount_minor": amount,
                "cash_in_minor": max(flow, 0),
                "cash_out_minor": max(-flow, 0),
                "bank_movements": movements,
                "_url": "/documents/" + entry["document_id"],
            }
        )
    totals = {
        "opening_minor": opening,
        "closing_minor": closing,
        "net_change_minor": sum(x["amount_minor"] for x in rows),
        "opening_adjustment_minor": sum(x["amount_minor"] for x in rows if x["category"] == "opening"),
        "internal_transfer_net_minor": sum(x["amount_minor"] for x in rows if x["category"] == "transfer"),
        "transfer_entries": sum(x["category"] == "transfer" for x in rows),
    }
    for category in ["operating", "investing", "financing", "unclassified"]:
        selected = [x for x in rows if x["category"] == category]
        totals[category + "_inflow_minor"] = sum(x["cash_in_minor"] for x in selected)
        totals[category + "_outflow_minor"] = sum(x["cash_out_minor"] for x in selected)
        totals[category + "_net_minor"] = sum(x["amount_minor"] for x in selected)
    totals["cash_flow_net_minor"] = sum(
        totals[x + "_net_minor"] for x in ["operating", "investing", "financing", "unclassified"]
    )
    totals["classification_difference_minor"] = (
        totals["cash_flow_net_minor"]
        + totals["opening_adjustment_minor"]
        + totals["internal_transfer_net_minor"]
        - totals["net_change_minor"]
    )
    totals["bridge_difference_minor"] = opening + totals["net_change_minor"] - closing
    totals["noncash_entries_excluded"] = conn.execute(
        "SELECT COUNT(*) FROM journal_entries WHERE state='posted' AND effective_date BETWEEN ? AND ?",
        (start, end),
    ).fetchone()[0] - len(entries)
    return _result(
        _columns(
            ("effective_date", "Tanggal", "text"),
            ("number", "Dokumen", "text"),
            ("classification", "Aktivitas", "text"),
            ("name", "Rekening sumber", "text"),
            ("description", "Keterangan", "text"),
            ("cash_in_minor", "Penerimaan neto journal", "money"),
            ("cash_out_minor", "Pembayaran neto journal", "money"),
            ("amount_minor", "Mutasi bank neto +/−", "money"),
            ("classification_basis", "Dasar klasifikasi", "text"),
        ),
        rows,
        totals,
        [
            "Metode langsung lokal: satu baris per journal kas/bank, neto seluruh rekening agar transfer internal tidak menggandakan arus. Rincian bank asli tersedia pada bank_movements dan drill-down sumber; bank masuk/keluar ambigu tidak ditebak pembagiannya.",
            "Operasi: perdagangan/inventori/AR/AP/GRNI/uang muka dagang/pajak/klaim dan pendapatan/beban. Investasi: peristiwa/aset tetap terdaftar. Pendanaan: ekuitas. Aset/liabilitas tanpa tujuan eksplisit, journal campuran antaraktivitas dan mock provider tetap Belum terklasifikasi.",
            "Saldo pembukaan dipisahkan dari aktivitas. Depresiasi, invoice kredit, tutup/buka tahun, rekonsiliasi dan transaksi tanpa baris bank tidak menjadi arus kas. Mutasi opening + aktivitas + transfer direkonsiliasi tepat ke saldo ledger.",
            "Kebijakan klasifikasi lokal ini bukan klaim kesetaraan laporan/algoritme sumber. Tidak ada alokasi kas parsial ke baris invoice/aset tanpa bukti; tagihan belum dibayar hanya muncul pada proyeksi, bukan arus kas aktual.",
        ],
    )


def _cash(conn: sqlite3.Connection, variant: str, start: str, end: str) -> dict[str, Any]:
    bank_ids = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM accounts a WHERE a.system_role='bank' OR EXISTS(SELECT 1 FROM bank_accounts b WHERE b.account_id=a.id)"
        )
    ]
    tb = ac.trial_balance(conn, start, end)
    rows = [x for x in tb if x["id"] in bank_ids]
    opening, closing = sum(x["opening"] for x in rows), sum(x["closing"] for x in rows)
    if variant == "bank":
        return _result(
            _columns(
                ("code", "Kode", "text"),
                ("name", "Rekening", "text"),
                ("opening", "Awal", "money"),
                ("debit", "Masuk", "money"),
                ("credit", "Keluar", "money"),
                ("closing", "Akhir", "money"),
            ),
            rows,
            {"opening_minor": opening, "closing_minor": closing},
        )
    if variant == "projection":
        invoices = _invoices(conn, end, include_claims=True)
        groups: dict[str, dict[str, Any]] = {}
        for invoice in invoices:
            if not invoice["open_minor"]:
                continue
            due = max(invoice["due"], end)
            item = groups.setdefault(due, {"due": due, "receipts_minor": 0, "payments_minor": 0})
            item["receipts_minor" if invoice["side"] == "sale" else "payments_minor"] += invoice["open_minor"]
        running = closing
        for item in sorted(groups.values(), key=lambda x: x["due"]):
            running += item["receipts_minor"] - item["payments_minor"]
            item["projected_minor"] = running
        return _result(
            _columns(
                ("due", "Jatuh tempo / tunggakan", "text"),
                ("receipts_minor", "Piutang terbuka", "money"),
                ("payments_minor", "Utang terbuka", "money"),
                ("projected_minor", "Proyeksi saldo", "money"),
            ),
            sorted(groups.values(), key=lambda x: x["due"]),
            {"cash_as_of_minor": closing, "projected_final_minor": running},
            [
                "Proyeksi deterministik dari sisa tagihan per tanggal akhir dan jatuh tempo, bukan prediksi penerimaan; saldo kredit tetap ditampilkan. Tidak mencakup komitmen non-tagihan."
            ],
        )
    return _direct_cashflow(conn, start, end, set(bank_ids), opening, closing)


def _trade_lines(
    conn: sqlite3.Connection, side: str, start: str, end: str, kinds: set[str] | None = None
) -> list[dict[str, Any]]:
    kinds = kinds or {"invoice", "return"}
    result = []
    records = [
        dict(row)
        for row in conn.execute(
            "SELECT d.*,c.name contact FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE side=? AND effective_date BETWEEN ? AND ? ORDER BY effective_date,d.rowid",
            (side, start, end),
        )
    ]
    for doc in records:
        meta = json.loads(doc["metadata_json"])
        source = doc
        sign = -1 if doc["kind"] == "return" else 1
        if meta.get("reversal"):
            source_row = conn.execute(
                "SELECT * FROM trade_documents WHERE id=?", (doc["source_id"],)
            ).fetchone()
            if not source_row or source_row["kind"] not in kinds:
                continue
            source = dict(source_row)
            sign = 1 if source["kind"] == "return" else -1
            meta = json.loads(source["metadata_json"])
        elif doc["kind"] not in kinds:
            continue
        if source["kind"] in {"quote", "order"}:
            if doc["status"] in {"cancelled", "rejected"}:
                continue
        elif doc["status"] not in {"posted", "void"}:
            continue
        for line in conn.execute(
            "SELECT l.*,p.name product,p.sku,p.unit FROM trade_lines l JOIN products p ON p.id=l.product_id WHERE trade_document_id=? ORDER BY sequence",
            (source["id"],),
        ):
            item = dict(line)
            item.update(
                {
                    "date": doc["effective_date"],
                    "document_id": doc["id"],
                    "number": doc["number"],
                    "contact_id": doc["contact_id"],
                    "contact": doc["contact"],
                    "kind": source["kind"],
                    "side": side,
                    "sign": sign,
                    "metadata": meta,
                    "shipping_minor": sign * doc["shipping_minor"],
                    "withholding_minor": sign * doc["withholding_minor"],
                    "_url": "/trade/" + doc["id"],
                }
            )
            invoice_source = (
                source["id"]
                if source["kind"] == "invoice"
                else source.get("source_id")
                if source["kind"] == "return"
                else None
            )
            invoice_header = (
                conn.execute(
                    "SELECT id,number FROM trade_documents WHERE id=? AND kind='invoice'", (invoice_source,)
                ).fetchone()
                if invoice_source
                else None
            )
            item["invoice_id"] = invoice_header["id"] if invoice_header else doc["id"]
            item["invoice_number"] = invoice_header["number"] if invoice_header else doc["number"]
            for field in ["quantity_milli", "net_minor", "tax_minor", "total_minor", "cost_minor"]:
                item[field] *= sign
            item["profit_minor"] = item["net_minor"] - item["cost_minor"]
            result.append(item)
    if side == "sale" and "invoice" in kinds:
        for doc in conn.execute(
            "SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.kind='invoice' AND effective_date BETWEEN ? AND ?",
            (start, end),
        ):
            for line in conn.execute(
                "SELECT l.*,p.name product,p.sku,p.unit FROM document_lines l LEFT JOIN products p ON p.id=l.product_id WHERE document_id=?",
                (doc["id"],),
            ):
                item = dict(line)
                item.update(
                    {
                        "date": doc["effective_date"],
                        "document_id": doc["id"],
                        "number": doc["number"],
                        "contact_id": doc["contact_id"],
                        "contact": doc["contact"] or "Tanpa kontak",
                        "kind": "invoice",
                        "side": "sale",
                        "sign": 1,
                        "metadata": {},
                        "net_minor": line["amount_minor"],
                        "tax_minor": 0,
                        "total_minor": line["amount_minor"],
                        "cost_minor": 0,
                        "profit_minor": line["amount_minor"],
                        "shipping_minor": 0,
                        "withholding_minor": 0,
                        "_url": "/documents/" + doc["id"],
                        "invoice_id": doc["id"],
                        "invoice_number": doc["number"],
                    }
                )
                result.append(item)
        # Preserve reversals in their own effective period for legacy service invoices.
        for doc in conn.execute(
            "SELECT r.*,o.id original_id,c.name contact FROM documents r JOIN journal_entries e ON e.document_id=r.id JOIN journal_entries oe ON oe.id=e.reversal_of JOIN documents o ON o.id=oe.document_id LEFT JOIN contacts c ON c.id=o.contact_id WHERE o.kind='invoice' AND r.effective_date BETWEEN ? AND ?",
            (start, end),
        ):
            for line in conn.execute(
                "SELECT l.*,p.name product,p.sku,p.unit FROM document_lines l LEFT JOIN products p ON p.id=l.product_id WHERE document_id=?",
                (doc["original_id"],),
            ):
                item = dict(line)
                item.update(
                    {
                        "date": doc["effective_date"],
                        "document_id": doc["id"],
                        "number": doc["number"],
                        "contact_id": doc["contact_id"],
                        "contact": doc["contact"] or "Tanpa kontak",
                        "kind": "invoice",
                        "side": "sale",
                        "sign": -1,
                        "metadata": {},
                        "quantity_milli": -line["quantity_milli"],
                        "net_minor": -line["amount_minor"],
                        "tax_minor": 0,
                        "total_minor": -line["amount_minor"],
                        "cost_minor": 0,
                        "profit_minor": -line["amount_minor"],
                        "shipping_minor": 0,
                        "withholding_minor": 0,
                        "_url": "/documents/" + doc["id"],
                        "invoice_id": doc["original_id"],
                        "invoice_number": conn.execute(
                            "SELECT number FROM documents WHERE id=?", (doc["original_id"],)
                        ).fetchone()[0],
                    }
                )
                result.append(item)
    return result


def _shipping_report(conn: sqlite3.Connection, start: str, end: str) -> dict[str, Any]:
    grouped: dict[str, dict[str, Any]] = {}
    for record in conn.execute(
        "SELECT * FROM trade_documents WHERE side='sale' AND status IN ('posted','void') AND effective_date BETWEEN ? AND ? ORDER BY effective_date,rowid",
        (start, end),
    ):
        doc = dict(record)
        source = doc
        sign = -1 if doc["kind"] == "return" else 1
        meta = json.loads(doc["metadata_json"])
        if meta.get("reversal"):
            original = conn.execute(
                "SELECT * FROM trade_documents WHERE id=?", (doc["source_id"],)
            ).fetchone()
            if not original:
                continue
            source = dict(original)
            sign = 1 if source["kind"] == "return" else -1
        if source["kind"] not in {"invoice", "return"} or not doc["shipping_minor"]:
            continue
        shipping = conn.execute(
            "SELECT * FROM trade_shipping WHERE trade_document_id=?", (source["id"],)
        ).fetchone()
        if not shipping and source["kind"] == "return":
            shipping = conn.execute(
                "SELECT * FROM trade_shipping WHERE trade_document_id=?", (source["source_id"],)
            ).fetchone()
        identity = (shipping["expedition_id"] or "without-carrier") if shipping else "unassigned"
        row = grouped.setdefault(
            identity,
            {
                "expedition": shipping["expedition_name"] if shipping else "Belum ditetapkan",
                "shipping_minor": 0,
                "events": 0,
                "unassigned": not bool(shipping),
            },
        )
        row["shipping_minor"] += sign * doc["shipping_minor"]
        row["events"] += 1
    return _result(
        _columns(
            ("expedition", "Ekspedisi snapshot", "text"),
            ("events", "Peristiwa dokumen", "integer"),
            ("shipping_minor", "Ongkir ditagih neto", "money"),
        ),
        list(grouped.values()),
        {
            "shipping_minor": sum(x["shipping_minor"] for x in grouped.values()),
            "unassigned_shipping_minor": sum(
                x["shipping_minor"] for x in grouped.values() if x["unassigned"]
            ),
        },
        [
            "Biaya kirim penjualan per tanggal efektif invoice/retur/pembalik. Nama ekspedisi disimpan sebagai snapshot sidecar berversi; nominal tanpa klasifikasi tidak dihilangkan. Ini ongkir yang ditagih pelanggan, bukan klaim biaya aktual ekspedisi."
        ],
    )


def _trade_report(
    conn: sqlite3.Connection, variant: str, start: str, end: str, params: dict[str, Any]
) -> dict[str, Any]:
    if variant == "shipping":
        return _shipping_report(conn, start, end)
    side = "purchase" if variant.startswith("purchase") else "sale"
    mode = variant.removeprefix(side + "_")
    if mode == "settlement":
        rows = _invoices(conn, end, side)
        if params.get("contact_id"):
            rows = [x for x in rows if x["contact_id"] == params["contact_id"]]
        for row in rows:
            row["paid_minor"] = row["total_minor"] - row["open_minor"]
            row["settlement"] = (
                "lunas/kredit"
                if row["open_minor"] <= 0
                else "sebagian"
                if row["paid_minor"]
                else "belum dibayar"
            )
        return _result(
            _columns(
                ("number", "Tagihan", "text"),
                ("contact", "Kontak", "text"),
                ("date", "Tanggal", "text"),
                ("total_minor", "Total", "money"),
                ("paid_minor", "Diterapkan sampai akhir", "money"),
                ("open_minor", "Sisa", "money"),
                ("settlement", "Status", "text"),
            ),
            rows,
            {"open_minor": sum(x["open_minor"] for x in rows)},
            [
                "Pembayaran/memo/retur efektif sampai tanggal akhir. Diterapkan bukan selalu penerimaan kas, misalnya alokasi uang muka atau retur."
            ],
        )
    if mode in {"payment", "memo"}:
        kind = "payment" if mode == "payment" else "memo"
        rows = []
        for doc in conn.execute(
            "SELECT d.*,c.name contact FROM trade_documents d JOIN contacts c ON c.id=d.contact_id WHERE d.side=? AND d.kind=? AND effective_date BETWEEN ? AND ? ORDER BY effective_date,d.rowid",
            (side, kind, start, end),
        ):
            if doc["status"] not in {"posted", "void"}:
                continue
            if params.get("contact_id") and doc["contact_id"] != params["contact_id"]:
                continue
            item = dict(doc)
            item["metadata"] = json.loads(doc["metadata_json"])
            if mode == "memo" and item["metadata"].get("memo_type") not in {"credit", "debit"}:
                continue
            item["_url"] = "/trade/" + doc["id"]
            item["date"] = doc["effective_date"]
            rows.append(item)
        if side == "sale" and mode == "payment":
            rows += [
                dict(x) | {"date": x["effective_date"], "_url": "/documents/" + x["id"]}
                for x in conn.execute(
                    "SELECT d.*,c.name contact FROM documents d LEFT JOIN contacts c ON c.id=d.contact_id WHERE d.kind='payment' AND effective_date BETWEEN ? AND ?",
                    (start, end),
                )
            ]
            if params.get("contact_id"):
                rows = [x for x in rows if x["contact_id"] == params["contact_id"]]
        return _result(
            _columns(
                ("number", "Dokumen", "text"),
                ("date", "Tanggal", "text"),
                ("contact", "Kontak", "text"),
                ("description", "Keterangan", "text"),
                ("status", "Status", "text"),
                ("total_minor", "Nominal dokumen", "money"),
            ),
            rows,
            {"document_total_minor": sum(x["total_minor"] for x in rows)},
            [
                "Riwayat dokumen sumber; original void tetap ditampilkan dengan status, nominal bukan total kas bersih. Gunakan Arus Kas untuk mutasi bersih termasuk pembalik/biaya."
            ],
        )
    kinds = (
        {"order"}
        if mode == "order_product"
        else {"delivery"}
        if mode == "delivery"
        else {"return"}
        if mode == "return_product"
        else {"invoice", "return"}
    )
    lines = _trade_lines(conn, side, start, end, kinds)

    def selected(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            x
            for x in items
            if (not params.get("contact_id") or x["contact_id"] == params["contact_id"])
            and (not params.get("product_id") or x["product_id"] == params["product_id"])
        ]

    lines = selected(lines)
    if mode in {"detail", "price_history", "delivery", "tax"} or variant == "withholding":
        if variant == "withholding":
            lines = selected(
                _trade_lines(conn, "sale", start, end) + _trade_lines(conn, "purchase", start, end)
            )
        if mode in {"tax"} or variant == "withholding":
            documents: dict[str, dict[str, Any]] = {}
            for line in lines:
                row = documents.setdefault(
                    line["document_id"],
                    {
                        "number": line["number"],
                        "date": line["date"],
                        "contact": line["contact"],
                        "side": line["side"],
                        "net_minor": 0,
                        "tax_minor": 0,
                        "withholding_minor": line["withholding_minor"],
                        "_url": line["_url"],
                    },
                )
                row["net_minor"] += line["net_minor"]
                row["tax_minor"] += line["tax_minor"]
            return _result(
                _columns(
                    ("number", "Sumber", "text"),
                    ("date", "Tanggal", "text"),
                    ("side", "Sisi", "text"),
                    ("contact", "Kontak", "text"),
                    ("net_minor", "Dasar neto", "money"),
                    ("tax_minor", "Pajak baris", "money"),
                    ("withholding_minor", "Pemotongan", "money"),
                ),
                list(documents.values()),
                {
                    "tax_minor": sum(x["tax_minor"] for x in documents.values()),
                    "withholding_minor": sum(x["withholding_minor"] for x in documents.values()),
                },
                [
                    "Snapshot pajak/pemotongan lokal per dokumen. Tidak menerbitkan faktur pajak/Coretax dan bukan laporan kepatuhan perpajakan resmi."
                ],
            )
        columns = _columns(
            ("date", "Tanggal", "text"),
            ("number", "Sumber", "text"),
            ("contact", "Kontak", "text"),
            ("sku", "SKU", "text"),
            ("product", "Produk", "text"),
            ("quantity_milli", "Qty dasar", "quantity"),
            ("unit_price_minor", "Harga satuan", "money"),
            ("net_minor", "Nilai neto", "money"),
            ("tax_minor", "Pajak", "money"),
        )
        return _result(
            columns,
            lines,
            {
                "net_minor": sum(x["net_minor"] for x in lines),
                "tax_minor": sum(x["tax_minor"] for x in lines),
            },
            [
                "Harga satuan dicatat saat transaksi; retur dan pembalik memiliki tanda negatif pada qty/nilai."
            ],
        )
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for line in lines:
        label = str(line.get("sku") or "") + " · " + str(line["product"])
        secondary = ""
        identity = str(line["product_id"])
        if mode in {"contact", "product_contact"}:
            label = line["contact"]
            secondary = line["product"] if mode == "product_contact" else ""
            identity = str(line["contact_id"]) + (
                ":" + str(line["product_id"]) if mode == "product_contact" else ""
            )
        elif mode == "period":
            label = line["date"][:7]
            identity = label
        elif mode == "salesperson":
            label = line["metadata"].get("sales_person") or "Tanpa sales"
            identity = label
        elif mode == "region":
            label = _metadata(conn, "contacts", line["contact_id"]).get("region") or "Tanpa region"
            identity = label
        elif mode == "category":
            label = _metadata(conn, "products", line["product_id"]).get("category") or "Tanpa kategori"
            identity = label
        elif mode == "profit_invoice":
            label = line["invoice_number"]
            identity = line["invoice_id"]
        key = (identity, secondary)
        row = grouped.setdefault(
            key,
            {
                "group": label,
                "secondary": secondary,
                "quantity_milli": 0,
                "net_minor": 0,
                "tax_minor": 0,
                "cost_minor": 0,
                "profit_minor": 0,
            },
        )
        for field in ["quantity_milli", "net_minor", "tax_minor", "cost_minor", "profit_minor"]:
            row[field] += line[field]
    columns = _columns(
        ("group", "Kelompok", "text"),
        ("secondary", "Produk", "text"),
        ("quantity_milli", "Qty dasar", "quantity"),
        ("net_minor", "Nilai neto", "money"),
        ("cost_minor", "HPP tercatat", "money"),
        ("profit_minor", "Laba kotor", "money"),
    )
    notes = [
        "Nilai neto produk tidak memasukkan ongkir/pemotongan/memo tanpa alokasi produk. Margin berasal dari snapshot HPP, tidak mengklaim laba bersih perusahaan."
    ]
    if mode in {"region", "category"}:
        notes.append(
            "Pengelompokan memakai metadata master saat laporan dijalankan; snapshot region/kategori transaksi historis belum tersedia."
        )
    if mode in {"contact", "period", "salesperson", "region", "category", "profit_invoice"}:
        columns = [column for column in columns if column["key"] != "quantity_milli"]
        notes.append("Kuantitas lintas produk/satuan tidak dijumlahkan pada tabel agregat nonproduk.")
    return _result(
        columns,
        list(grouped.values()),
        {
            field: sum(x[field] for x in grouped.values())
            for field in ["net_minor", "cost_minor", "profit_minor"]
        },
        notes,
    )


def _assets(conn: sqlite3.Connection, variant: str, start: str, end: str) -> dict[str, Any]:
    if variant == "disposal":
        rows = [
            dict(x)
            for x in conn.execute(
                "SELECT a.name,e.*,d.description,d.metadata_json,doc.number FROM asset_events e JOIN assets a ON a.id=e.asset_id JOIN asset_lifecycle_details d ON d.event_id=e.id LEFT JOIN documents doc ON doc.id=e.document_id WHERE e.event_type='disposal' AND e.effective_date BETWEEN ? AND ? ORDER BY e.effective_date,e.rowid",
                (start, end),
            )
        ]
        for row in rows:
            row.update(json.loads(row["metadata_json"]))
            row["event_type"] = "disposal"
            row["_url"] = "/assets/" + row["asset_id"]
        for restored in conn.execute(
            "SELECT c.*,a.name,d.metadata_json,doc.number FROM asset_corrections c JOIN assets a ON a.id=c.asset_id JOIN asset_lifecycle_details d ON d.event_id=c.original_event_id JOIN documents doc ON doc.id=c.document_id WHERE c.kind='restore_disposal' AND c.effective_date BETWEEN ? AND ? ORDER BY c.effective_date,c.rowid",
            (start, end),
        ):
            row = dict(restored)
            original = conn.execute(
                "SELECT amount_minor FROM asset_events WHERE id=?", (row["original_event_id"],)
            ).fetchone()
            row.update(
                {
                    field: -value
                    for field, value in json.loads(row["metadata_json"]).items()
                    if field in {"cost_minor", "accumulated_minor", "book_value_minor", "gain_loss_minor"}
                }
            )
            row.update(
                event_type="restore_disposal", amount_minor=-original[0], _url="/assets/" + row["asset_id"]
            )
            rows.append(row)
        rows.sort(key=lambda row: (row["effective_date"], row["id"]))
        return _result(
            _columns(
                ("effective_date", "Tanggal", "text"),
                ("event_type", "Peristiwa", "text"),
                ("name", "Aset", "text"),
                ("number", "Sumber", "text"),
                ("cost_minor", "Biaya", "money"),
                ("accumulated_minor", "Akumulasi", "money"),
                ("book_value_minor", "Buku sebelum lepas", "money"),
                ("amount_minor", "Hasil pelepasan", "money"),
                ("gain_loss_minor", "Laba/rugi", "money"),
            ),
            rows,
            {"gain_loss_minor": sum(x["gain_loss_minor"] for x in rows)},
        )
    rows = []
    for asset in conn.execute(
        "SELECT a.*,p.prior_accumulated_minor,p.asset_account_id,p.start_month,d.effective_date registered_date FROM assets a JOIN asset_profiles p ON p.asset_id=a.id JOIN documents d ON d.id=p.registration_document_id WHERE d.effective_date<=? ORDER BY a.name",
        (end,),
    ):
        item = dict(asset)
        cost = asset["cost_minor"]
        accumulated = asset["prior_accumulated_minor"]
        disposed = False
        for event in conn.execute(
            "SELECT * FROM asset_events WHERE asset_id=? AND effective_date<=? ORDER BY effective_date,rowid",
            (asset["id"], end),
        ):
            if event["event_type"] == "upgrade":
                cost += event["amount_minor"]
            elif event["event_type"] == "depreciation":
                accumulated += event["amount_minor"]
            elif event["event_type"] == "disposal":
                disposed = not bool(
                    conn.execute(
                        "SELECT 1 FROM asset_corrections WHERE original_event_id=? AND kind='restore_disposal' AND effective_date<=?",
                        (event["id"], end),
                    ).fetchone()
                )
        cost += conn.execute(
            "SELECT COALESCE(SUM(amount_minor),0) FROM asset_corrections WHERE asset_id=? AND kind='cost_correction' AND effective_date<=?",
            (asset["id"], end),
        ).fetchone()[0]
        item.update(
            {
                "cost_minor": cost,
                "accumulated_minor": accumulated,
                "book_value_minor": 0 if disposed else cost - accumulated,
                "status": "disposed" if disposed else "active",
                "_url": "/assets/" + asset["id"],
            }
        )
        rows.append(item)
    totals = {
        field: sum(x[field] for x in rows if x["status"] == "active")
        for field in ["cost_minor", "accumulated_minor", "book_value_minor"]
    }
    if variant == "summary":
        groups: dict[tuple[str, str], dict[str, Any]] = {}
        for item in rows:
            account = conn.execute(
                "SELECT name FROM accounts WHERE id=?", (item["asset_account_id"],)
            ).fetchone()[0]
            group = groups.setdefault(
                (account, item["status"]),
                {
                    "name": account,
                    "status": item["status"],
                    "count": 0,
                    "cost_minor": 0,
                    "accumulated_minor": 0,
                    "book_value_minor": 0,
                },
            )
            group["count"] += 1
            for field in ["cost_minor", "accumulated_minor", "book_value_minor"]:
                group[field] += item[field]
        rows = list(groups.values())
    return _result(
        _columns(
            ("name", "Aset / akun", "text"),
            ("status", "Status per tanggal akhir", "text"),
            ("cost_minor", "Biaya", "money"),
            ("accumulated_minor", "Akumulasi", "money"),
            ("book_value_minor", "Nilai buku", "money"),
        ),
        rows,
        totals,
        [
            "Posisi dihitung ulang dari event sampai tanggal akhir, bukan status terkini; pelepasan masa depan tidak menghapus posisi periode sebelumnya. Totals hanya aset aktif."
        ],
    )


def _inventory(
    conn: sqlite3.Connection, variant: str, start: str, end: str, params: dict[str, Any]
) -> dict[str, Any]:
    warehouse_id = params.get("warehouse_id") or None
    product_id = params.get("product_id") or None
    if variant == "quota":
        from .enhancements import quota_positions

        rows = [
            x
            for x in quota_positions(conn, end)
            if (not warehouse_id or x["warehouse_id"] == warehouse_id)
            and (not product_id or x["product_id"] == product_id)
        ]
        return _result(
            _columns(
                ("sku", "SKU", "text"),
                ("name", "Produk", "text"),
                ("warehouse", "Gudang", "text"),
                ("minimum_milli", "Minimum", "quantity"),
                ("maximum_milli", "Maksimum (opsional)", "quantity"),
                ("quantity_milli", "Stok per tanggal akhir", "quantity"),
                ("quota_status", "Posisi kuota", "text"),
                ("effective_date", "Versi efektif", "text"),
            ),
            rows,
            {"configured_pairs": len(rows)},
            [
                "Batas minimum/maksimum lokal per pasangan produk-gudang, berversi efektif. Tidak mengubah stok atau menganggap kuota sebagai reservasi/algoritme sumber."
            ],
        )
    if variant in {"summary", "warehouse", "low_stock", "turnover"}:
        rows = inventory.stock_as_of(conn, end, warehouse_id)
        if product_id:
            rows = [x for x in rows if x["product_id"] == product_id]
        if variant == "low_stock":
            if not warehouse_id:
                grouped_stock: dict[str, dict[str, Any]] = {}
                for item in rows:
                    group = grouped_stock.setdefault(
                        item["product_id"],
                        {**item, "warehouse": "Semua gudang", "quantity_milli": 0, "value_minor": 0},
                    )
                    group["quantity_milli"] += item["quantity_milli"]
                    group["value_minor"] += item["value_minor"]
                rows = list(grouped_stock.values())
            rows = [x for x in rows if x["quantity_milli"] <= x["minimum_quantity_milli"]]
        if variant == "turnover":
            if warehouse_id or product_id:
                raise ac.ValidationError(
                    "Rasio perputaran terfilter belum didukung; HPP ledger tidak dialokasikan per gudang/produk. Jalankan tanpa filter."
                )
            before = (
                (date.fromisoformat(start) - timedelta(days=1)).isoformat() if start > "0001-01-01" else start
            )
            opening = inventory.stock_as_of(conn, before, warehouse_id)
            opening_value = sum(
                x["value_minor"] for x in opening if not product_id or x["product_id"] == product_id
            )
            closing_value = sum(x["value_minor"] for x in rows)
            cost_accounts = {
                x["cogs_account_id"] for x in conn.execute("SELECT cogs_account_id FROM inventory_items")
            }
            tb = ac.trial_balance(conn, start, end)
            cogs = sum(x["debit"] - x["credit"] for x in tb if x["id"] in cost_accounts)
            average_twice = opening_value + closing_value
            ratio = (
                str(
                    (Decimal(cogs) * 2 / Decimal(average_twice)).quantize(
                        Decimal("0.0001"), rounding=ROUND_HALF_UP
                    )
                )
                if average_twice
                else "Tidak terdefinisi (persediaan rata-rata nol)"
            )
            return _result(
                _columns(
                    ("opening_minor", "Nilai awal", "money"),
                    ("closing_minor", "Nilai akhir", "money"),
                    ("cogs_minor", "HPP ledger periode", "money"),
                    ("turnover_ratio", "Perputaran periode", "text"),
                ),
                [
                    {
                        "opening_minor": opening_value,
                        "closing_minor": closing_value,
                        "cogs_minor": cogs,
                        "turnover_ratio": ratio,
                    }
                ],
                {"opening_minor": opening_value, "closing_minor": closing_value, "cogs_minor": cogs},
                [
                    "Rasio HPP / rata-rata nilai awal-akhir, tidak diannualisasi. HPP memakai akun COGS ledger seluruh perusahaan; filter gudang/produk tidak diterapkan pada HPP sehingga rasio difilter belum didukung."
                ]
                if warehouse_id or product_id
                else ["Rasio HPP / rata-rata nilai awal-akhir, tidak diannualisasi."],
            )
        for row in rows:
            row["_url"] = "/inventory/" + row["product_id"]
        return _result(
            _columns(
                ("sku", "SKU", "text"),
                ("name", "Produk", "text"),
                ("warehouse", "Gudang", "text"),
                ("quantity_milli", "Qty dasar", "quantity"),
                ("value_minor", "Nilai stok", "money"),
                ("minimum_quantity_milli", "Minimum produk", "quantity"),
            ),
            rows,
            {
                "value_minor": sum(x["value_minor"] for x in rows),
            },
            [
                "Averaging lokal per gudang; seluruh posisi dihitung dari mutasi sampai akhir periode. Stok minimum produk bukan kuota khusus gudang."
            ],
        )
    if variant == "unit_prices":
        rows = []
        for product in conn.execute("SELECT * FROM products ORDER BY name"):
            rows.append(
                {
                    "sku": product["sku"],
                    "name": product["name"],
                    "unit": product["unit"],
                    "numerator": 1,
                    "denominator": 1,
                    "price_minor": product["price_minor"],
                }
            )
            for conversion in conn.execute(
                "SELECT * FROM inventory_unit_conversions WHERE product_id=?", (product["id"],)
            ):
                price = int(
                    (
                        Decimal(product["price_minor"]) * conversion["numerator"] / conversion["denominator"]
                    ).quantize(Decimal(1), rounding=ROUND_HALF_UP)
                )
                rows.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "unit": conversion["unit_name"],
                        "numerator": conversion["numerator"],
                        "denominator": conversion["denominator"],
                        "price_minor": price,
                    }
                )
        return _result(
            _columns(
                ("sku", "SKU", "text"),
                ("name", "Produk", "text"),
                ("unit", "Satuan", "text"),
                ("numerator", "Faktor pembilang", "integer"),
                ("denominator", "Faktor penyebut", "integer"),
                ("price_minor", "Harga saat ini per satuan", "money"),
            ),
            rows,
            notes=[
                "Daftar harga master saat ini dan faktor satuan; bukan histori harga efektif. Gunakan riwayat transaksi untuk harga historis."
            ],
        )
    if variant in {"material_fulfillment", "material_usage", "material_tags"}:
        if variant == "material_fulfillment":
            from .material_workflow import fulfillment_rows

            rows = fulfillment_rows(conn, end)
            return _result(
                _columns(
                    ("request", "Permintaan", "text"),
                    ("sku", "SKU", "text"),
                    ("name", "Material", "text"),
                    ("warehouse", "Gudang", "text"),
                    ("revision", "Versi", "text"),
                    ("workflow_state", "Pengajuan", "text"),
                    ("quantity_milli", "Diminta saat versi", "quantity"),
                    ("issued_milli", "Dipenuhi neto", "quantity"),
                    ("remaining_milli", "Belum dipenuhi", "quantity"),
                    ("active_remaining_milli", "Sisa permintaan aktif", "quantity"),
                ),
                rows,
                notes=[
                    "Versi permintaan dan pemenuhan mengikuti tanggal akhir. Draf/dibatalkan tidak dapat dikeluarkan dan bukan reservasi stok."
                ],
            )
        rows = inventory.material_usage(conn, start, end, params.get("tag_id") or None)
        if variant == "material_tags":
            groups: dict[str, dict[str, Any]] = {}
            for row in rows:
                tags = conn.execute(
                    "SELECT tag_id,name_snapshot FROM inventory_material_issue_tags WHERE operation_id=?",
                    (row["issue_operation_id"],),
                ).fetchall()
                for tag in tags or [{"tag_id": "", "name_snapshot": "Tanpa tag"}]:
                    group = groups.setdefault(
                        tag["tag_id"], {"tag": tag["name_snapshot"], "quantity_milli": 0, "cost_minor": 0}
                    )
                    group["quantity_milli"] += row["quantity_milli"]
                    group["cost_minor"] += row["cost_minor"]
            return _result(
                _columns(
                    ("tag", "Tag", "text"),
                    ("quantity_milli", "Pemakaian neto", "quantity"),
                    ("cost_minor", "Biaya neto", "money"),
                ),
                list(groups.values()),
                {"unique_usage_cost_minor": sum(x["cost_minor"] for x in rows)},
                [
                    "Transaksi multi-tag masuk penuh pada masing-masing tag; jangan menjumlahkan baris tag sebagai total perusahaan. Total unik disediakan terpisah."
                ],
            )
        return _result(
            _columns(
                ("effective_date", "Tanggal", "text"),
                ("event_type", "Peristiwa", "text"),
                ("sku", "SKU", "text"),
                ("name", "Material", "text"),
                ("warehouse", "Gudang", "text"),
                ("quantity_milli", "Qty bertanda", "quantity"),
                ("cost_minor", "Biaya bertanda", "money"),
                ("tags", "Tag", "text"),
            ),
            rows,
            {"cost_minor": sum(x["cost_minor"] for x in rows)},
        )
    rows = [
        dict(x)
        for x in conn.execute(
            "SELECT m.*,p.sku,p.name,w.name warehouse,o.kind operation_kind,o.description,d.number FROM inventory_movements m JOIN products p ON p.id=m.product_id JOIN inventory_warehouses w ON w.id=m.warehouse_id LEFT JOIN inventory_operations o ON o.id=m.operation_id LEFT JOIN documents d ON d.id=m.document_id WHERE m.effective_date BETWEEN ? AND ? AND (? IS NULL OR m.warehouse_id=?) AND (? IS NULL OR m.product_id=?) ORDER BY m.effective_date,m.rowid",
            (start, end, warehouse_id, warehouse_id, product_id, product_id),
        )
    ]
    if variant in {"adjustment", "transfer", "production"}:
        kinds = (
            {"adjustment"}
            if variant == "adjustment"
            else {"transfer"}
            if variant == "transfer"
            else {"manufacture", "conversion"}
        )
        rows = [x for x in rows if x["operation_kind"] in kinds]
    if variant == "production_audit":
        rows = [
            dict(x)
            for x in conn.execute(
                "SELECT e.*,u.name actor FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE (e.action LIKE 'inventory.manufacture%' OR e.action LIKE 'inventory.production%' OR e.action LIKE 'inventory.bom%') AND SUBSTR(e.created_at,1,10) BETWEEN ? AND ? ORDER BY e.sequence",
                (start, end),
            )
        ]
        return _result(
            _columns(
                ("created_at", "Waktu UTC", "text"),
                ("actor", "Pelaku", "text"),
                ("action", "Aksi", "text"),
                ("entity_id", "Entitas", "text"),
                ("payload_json", "Rincian", "text"),
            ),
            rows,
            notes=["Filter tanggal audit memakai waktu pencatatan UTC, bukan tanggal efektif mutasi."],
        )
    for row in rows:
        sign = 1 if row["direction"] == "in" else -1
        row["signed_quantity_milli"] = sign * row["quantity_milli"]
        row["signed_value_minor"] = sign * row["value_minor"]
        row["_url"] = (
            "/inventory/operations/" + row["operation_id"]
            if row["operation_id"]
            else "/documents/" + row["document_id"]
        )
    return _result(
        _columns(
            ("effective_date", "Tanggal", "text"),
            ("sku", "SKU", "text"),
            ("name", "Produk", "text"),
            ("warehouse", "Gudang", "text"),
            ("operation_kind", "Operasi", "text"),
            ("number", "Dokumen", "text"),
            ("signed_quantity_milli", "Qty masuk+/keluar−", "quantity"),
            ("signed_value_minor", "Nilai masuk+/keluar−", "money"),
            ("value_after_minor", "Nilai setelah mutasi", "money"),
        ),
        rows,
        {"net_value_minor": sum(x["signed_value_minor"] for x in rows)},
    )


def _history(conn: sqlite3.Connection, variant: str, start: str, end: str) -> dict[str, Any]:
    if variant == "export":
        rows = [
            dict(x)
            for x in conn.execute(
                "SELECT e.*,u.name actor FROM report_export_jobs e LEFT JOIN users u ON u.id=e.actor_id WHERE SUBSTR(e.created_at,1,10) BETWEEN ? AND ? ORDER BY e.created_at,e.rowid",
                (start, end),
            )
        ]
        return _result(
            _columns(
                ("created_at", "Waktu UTC", "text"),
                ("actor", "Pelaku", "text"),
                ("title", "Laporan", "text"),
                ("format", "Format", "text"),
                ("filters_json", "Filter", "text"),
                ("row_count", "Baris", "integer"),
                ("byte_length", "Byte", "integer"),
                ("content_sha256", "SHA256", "text"),
            ),
            rows,
            {"exports": len(rows), "rows": sum(x["row_count"] for x in rows)},
            [
                "Riwayat download yang benar-benar dirender melalui exporter Lajur; tidak menyatakan histori ekspor sumber Kledo tersedia."
            ],
        )
    if variant == "attachment":
        rows = [
            dict(x)
            for x in conn.execute(
                "SELECT a.*,i.created_at,i.content_type,t.trade_document_id,COALESCE(td.number,d.number) number FROM attachments a JOIN attachment_info i ON i.attachment_id=a.id LEFT JOIN documents d ON d.id=a.document_id LEFT JOIN attachment_trade_targets t ON t.attachment_id=a.id LEFT JOIN trade_documents td ON td.id=t.trade_document_id WHERE SUBSTR(i.created_at,1,10) BETWEEN ? AND ? ORDER BY i.created_at",
                (start, end),
            )
        ]
        for row in rows:
            row["_url"] = "/files/" + row["id"] + "/download"
        return _result(
            _columns(
                ("created_at", "Diarsipkan UTC", "text"),
                ("number", "Dokumen", "text"),
                ("filename", "Nama berkas", "text"),
                ("content_type", "Tipe", "text"),
                ("byte_length", "Byte", "integer"),
                ("content_sha256", "SHA256", "text"),
            ),
            rows,
            {"files": len(rows), "bytes": sum(x["byte_length"] for x in rows)},
            ["Filter berdasarkan waktu arsip, bukan tanggal transaksi; semua file privat per perusahaan."],
        )
    if variant == "import":
        rows = [
            dict(x)
            for x in conn.execute(
                "SELECT b.*,s.errors_json,s.imported_at,s.content_sha256 FROM import_batches b JOIN synthetic_stage_batches s ON s.batch_id=b.id WHERE SUBSTR(b.created_at,1,10) BETWEEN ? AND ? ORDER BY b.created_at",
                (start, end),
            )
        ]
        for row in rows:
            row["_url"] = "/staging/" + row["id"]
        return _result(
            _columns(
                ("created_at", "Dibuat UTC", "text"),
                ("source_company", "Perusahaan fixture", "text"),
                ("authority", "Otoritas", "text"),
                ("status", "Status", "text"),
                ("errors_json", "Kesalahan", "text"),
                ("content_sha256", "SHA256", "text"),
            ),
            rows,
            {"batches": len(rows)},
            ["Hanya pekerjaan fixture sintetis Lajur; tidak menyatakan data sumber nyata telah diimpor."],
        )
    rows = [
        dict(x)
        for x in conn.execute(
            "SELECT e.*,u.name actor FROM audit_events e LEFT JOIN users u ON u.id=e.actor_id WHERE SUBSTR(e.created_at,1,10) BETWEEN ? AND ? ORDER BY e.sequence",
            (start, end),
        )
    ]
    return _result(
        _columns(
            ("created_at", "Waktu UTC", "text"),
            ("actor", "Pelaku", "text"),
            ("action", "Aksi", "text"),
            ("entity_type", "Jenis entitas", "text"),
            ("entity_id", "ID", "text"),
            ("payload_json", "Rincian", "text"),
        ),
        rows,
        {"events": len(rows)},
        ["Filter memakai waktu pencatatan UTC. Tidak berisi audit Kledo."],
    )


def _expenses(
    conn: sqlite3.Connection, start: str, end: str, variant: str, params: dict[str, Any]
) -> dict[str, Any]:
    if variant == "claims":
        from .enhancements import list_claims

        rows = [
            x
            for x in list_claims(conn, end)
            if x["claim_date"] <= end
            and (not params.get("contact_id") or x["contact_id"] == params["contact_id"])
        ]
        for row in rows:
            row["_url"] = "/claims/" + row["id"]
        return _result(
            _columns(
                ("number", "Nomor", "text"),
                ("kind", "Jenis", "text"),
                ("claim_date", "Tanggal pengajuan/biaya", "text"),
                ("contact", "Penerima", "text"),
                ("description", "Keterangan", "text"),
                ("status", "Status per akhir", "text"),
                ("amount_minor", "Diajukan", "money"),
                ("recognized_minor", "Diakui", "money"),
                ("paid_minor", "Dibayar neto", "money"),
                ("open_minor", "Utang tersisa", "money"),
            ),
            rows,
            {
                "recognized_minor": sum(x["recognized_minor"] for x in rows),
                "paid_minor": sum(x["paid_minor"] for x in rows),
                "open_minor": sum(x["open_minor"] for x in rows),
            },
            [
                "Posisi semua pengajuan/biaya sampai tanggal akhir, termasuk pending/rejected tanpa journal. Pengakuan dan pembayaran terpisah; pembalik efektif masa depan tidak menghapus saldo periode sebelumnya."
            ],
        )
    rows = [
        dict(x)
        for x in conn.execute(
            """SELECT COALESCE(c.name,'Tanpa kontak') contact,SUM(l.debit_minor-l.credit_minor) amount_minor
      FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN accounts a ON a.id=l.account_id JOIN documents d ON d.id=e.document_id
      LEFT JOIN contacts c ON c.id=d.contact_id WHERE e.state='posted' AND a.kind='expense' AND e.effective_date BETWEEN ? AND ? GROUP BY d.contact_id ORDER BY contact""",
            (start, end),
        )
    ]
    if params.get("contact_id"):
        contact = conn.execute("SELECT name FROM contacts WHERE id=?", (params["contact_id"],)).fetchone()
        # Keep identity-based filtering before aggregation via a separate parameterized query.
        amount = conn.execute(
            "SELECT COALESCE(SUM(l.debit_minor-l.credit_minor),0) FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN accounts a ON a.id=l.account_id JOIN documents d ON d.id=e.document_id WHERE e.state='posted' AND a.kind='expense' AND e.effective_date BETWEEN ? AND ? AND d.contact_id=?",
            (start, end, params["contact_id"]),
        ).fetchone()[0]
        rows = [{"contact": contact["name"], "amount_minor": amount}] if contact else []
    return _result(
        _columns(("contact", "Kontak", "text"), ("amount_minor", "Beban neto ledger", "money")),
        rows,
        {"expense_minor": sum(x["amount_minor"] for x in rows)},
        [
            "Seluruh akun beban menurut kontak sumber, termasuk HPP/penyusutan/biaya bank bila diposting ke beban. Ini bukan detail klaim pegawai."
        ],
    )


def _provider_report(conn: sqlite3.Connection, variant: str, start: str, end: str) -> dict[str, Any]:
    from . import providers

    provider = {"settlements": "payment_connect", "gateway": "gateway", "stamps": "e_meterai"}[variant]
    kind = {"settlements": "settlement", "gateway": "payment", "stamps": "stamp"}[variant]
    rows = [x for x in providers.list_events(conn, provider, start, end) if x["kind"] == kind]
    for row in rows:
        row["_url"] = "/providers/" + row["id"]
        row["simulation_label"] = providers.STAMP_LABEL if variant == "stamps" else providers.SIMULATION_LABEL
        row["document_number"] = row["payload"].get("document_number", "")
        row["ledger_document_id"] = (row["settlement"] or {}).get("ledger_document_id") or ""
        row["post_mock"] = "Ya — journal sintetis" if row["ledger_document_id"] else "Tidak"
    columns = _columns(
        ("source_id", "Kasus sintetis", "text"),
        ("effective_date", "Tanggal simulasi", "text"),
        ("status", "Status simulasi per akhir", "text"),
        ("reference", "Referensi lokal", "text"),
        ("simulation_label", "Batas verifikasi", "text"),
    )
    totals: dict[str, Any] = {"case_count": len(rows)}
    if variant == "settlements":
        columns += _columns(
            ("amount_minor", "Bruto simulasi", "money"),
            ("fee_minor", "Fee simulasi", "money"),
            ("net_minor", "Neto simulasi", "money"),
            ("post_mock", "Journal mock dibuat", "text"),
            ("ledger_document_id", "Dokumen journal mock", "text"),
        )
        active = [x for x in rows if x["status"] == "settled"]
        totals.update(
            {
                "simulated_gross_minor": sum(x["amount_minor"] for x in active),
                "simulated_fee_minor": sum(x["fee_minor"] for x in active),
                "simulated_net_minor": sum(x["net_minor"] for x in active),
                "ledger_posted_net_minor": sum(x["net_minor"] for x in active if x["ledger_document_id"]),
            }
        )
    elif variant == "gateway":
        columns += _columns(("amount_minor", "Nominal simulasi", "money"))
        totals["simulated_amount_minor"] = sum(x["amount_minor"] for x in rows)
    else:
        columns += _columns(("document_number", "Dokumen lokal", "text"))
    result = _result(
        columns,
        rows,
        totals,
        [
            providers.SIMULATION_LABEL
            + ". Tidak ada koneksi, token, pembayaran, settlement, atau penerbitan meterai dari provider nyata.",
            "Kasus pembayaran tidak melunasi tagihan. Journal mock hanya dibuat lewat pilihan eksplisit pemilik dan memakai akun suspense simulasi; bukan pendapatan atau pelunasan piutang.",
            "Total settlement menampilkan kasus aktif per tanggal akhir dalam rentang tanggal asal; pembalik masa depan tidak menghapus posisi periode sebelumnya.",
        ],
    )
    if variant == "stamps":
        result["notes"].insert(
            0,
            providers.STAMP_LABEL
            + ": preview teks inert, bukan e-meterai resmi; tidak ada segel/tanda tangan kriptografis atau akibat hukum.",
        )
    result.update(
        {
            "data_mode": "synthetic_provider_simulation",
            "live_verified": False,
            "verification": "synthetic_adapter_only",
        }
    )
    return result


def run_report(
    conn: sqlite3.Connection, report_id: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    descriptor = next(
        (item for item in catalog() if item["id"] == report_id or item["name"] == report_id), None
    )
    if not descriptor:
        raise ac.ValidationError("Laporan tidak ditemukan pada katalog.")
    if descriptor["status"] not in {"implemented", "synthetic_adapter_only"}:
        return {
            "id": descriptor["id"],
            "title": descriptor["name"],
            "status": descriptor["status"],
            "columns": [],
            "rows": [],
            "totals": {},
            "notes": [descriptor["blocker"]],
            "money_columns": [],
            "quantity_columns": [],
        }
    params = params or {}
    supported = set(descriptor["supported_filters"])
    for field in {"account_id", "account", "warehouse_id", "product_id", "contact_id", "tag_id"}:
        canonical = "account_id" if field == "account" else field
        if params.get(field) and canonical not in supported:
            raise ac.ValidationError(
                "Filter " + field + " belum didukung untuk laporan ini; pilihan tidak diabaikan diam-diam."
            )
    today = (
        datetime.now(UTC).date().isoformat()
        if descriptor["date_basis"] == "recorded_utc"
        else date.today().isoformat()
    )
    end = ac.iso_date(params.get("end") or params.get("as_of") or today)
    start = ac.iso_date(params.get("start") or end[:7] + "-01")
    if start > end:
        raise ac.ValidationError("Awal periode harus sebelum akhir periode.")
    family, variant = descriptor["family"], descriptor["variant"]
    if family == "ledger":
        result = _ledger(conn, variant, start, end, params)
    elif family == "cash":
        result = _cash(conn, variant, start, end)
    elif family == "receivables":
        result = _receivables(conn, variant, end)
    elif family == "trade":
        result = _trade_report(conn, variant, start, end, params)
    elif family == "assets":
        result = _assets(conn, variant, start, end)
    elif family == "inventory":
        result = _inventory(conn, variant, start, end, params)
    elif family == "history":
        result = _history(conn, variant, start, end)
    elif family == "provider":
        result = _provider_report(conn, variant, start, end)
    else:
        result = _expenses(conn, start, end, variant, params)
    result.update(
        {
            "id": descriptor["id"],
            "title": descriptor["name"] + (" — SIMULASI" if family == "provider" else ""),
            "status": descriptor["status"],
            "period": {"start": start, "end": end},
            "source_leaf": descriptor["name"],
            "supported_filters": descriptor["supported_filters"],
        }
    )
    result["notes"].append(
        "Angka berasal dari data lokal perusahaan yang aktif; kelengkapan/sejarah Kledo belum dibuktikan."
    )
    return result
