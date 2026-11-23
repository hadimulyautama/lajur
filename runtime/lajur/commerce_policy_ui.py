"""Real commission settlement and product variant generation forms; no external actions."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import banking
from . import commerce_policy as cp
from . import configuration as cfg
from . import views as v
from .configuration_ui import UIResult
from .security import AccessDenied, require_role


def _optional_select(label: str, name: str, options: list[tuple[str, str]], selected: str = "") -> str:
    return (
        f'<label>{v.h(label)}<select name="{v.h(name)}" aria-label="{v.h(label)}"><option value="">Tidak dipilih</option>'
        + "".join(
            f'<option value="{v.h(value)}" {"selected" if selected == value else ""}>{v.h(title)}</option>'
            for value, title in options
        )
        + "</select></label>"
    )


def _commission_list(conn: sqlite3.Connection) -> str:
    rows = cp.list_commissions(conn)
    result = v.page_heading(
        "PENJUALAN / KOMISI",
        "Komisi sales",
        "Akrual hanya dibuat bila kebijakan komisi dan penerima dipilih saat tagihan. Tidak ada pembayaran eksternal otomatis.",
    )
    result += (
        '<section class="panel">'
        + v.table(
            [
                "Tagihan",
                "Penerima",
                "Akrual",
                "Pengurangan retur",
                "Dibayar bersih",
                "Terutang / lebih bayar",
                "Status",
            ],
            [
                [
                    v.link("/commissions/" + row["id"], row["number"]),
                    v.h(row["beneficiary_name"]),
                    ac.amount_display(row["active_amount_minor"]),
                    ac.amount_display(row["adjusted_minor"]),
                    ac.amount_display(row["paid_minor"]),
                    ac.amount_display(row["outstanding_minor"]),
                    v.badge(
                        "Aktif" if row["status"] == "posted" else "Sumber dibatalkan",
                        "mint" if row["status"] == "posted" else "amber",
                    ),
                ]
                for row in rows
            ],
        )
        + "</section>"
    )
    return result


def _commission_detail(
    conn: sqlite3.Connection, user: sqlite3.Row, csrf: str, accrual_id: str, values: dict[str, Any]
) -> str:
    state = cp.commission_balance(conn, accrual_id)
    result = v.page_heading(
        "KOMISI / HISTORI TERHUBUNG",
        state["number"],
        state["beneficiary_name"],
        v.link("/trade/" + state["trade_document_id"], "Buka tagihan sumber →", "button secondary"),
    )
    result += (
        '<section class="panel editor"><dl><dt>Akrual aktif</dt><dd>'
        + ac.amount_display(state["active_amount_minor"])
        + "</dd><dt>Pengurangan retur</dt><dd>"
        + ac.amount_display(state["adjusted_minor"])
        + "</dd><dt>Dibayar bersih</dt><dd>"
        + ac.amount_display(state["paid_minor"])
        + "</dd><dt>Terutang / lebih bayar</dt><dd>"
        + ac.amount_display(state["outstanding_minor"])
        + '</dd></dl><p class="muted">Nilai negatif berarti komisi sudah dibayar berlebih setelah retur; catat penerimaan pemulihan bila uang benar-benar diterima.</p><details><summary>Kebijakan saat posting</summary><pre>'
        + v.h(json.dumps(state["snapshot"], ensure_ascii=False, indent=2))
        + "</pre></details></section>"
    )
    if user["role"] != "viewer" and state["status"] == "posted" and state["outstanding_minor"]:
        direction = "pay" if state["outstanding_minor"] > 0 else "refund"
        amount = abs(state["outstanding_minor"])
        result += (
            '<section class="panel editor"><h2>'
            + ("Bayar komisi" if direction == "pay" else "Terima pemulihan lebih bayar")
            + "</h2>"
        )
        result += f'<form method="post" action="/commissions/{v.h(accrual_id)}/{direction}">{v.hidden(csrf, values.get("key"))}<div class="form-grid">'
        result += v.input_field(
            "Tanggal transaksi",
            "date",
            values.get("date", max(date.today().isoformat(), cp._last_event_date(conn, accrual_id))),
            "date",
        )
        result += v.input_field(
            "Nominal IDR",
            "amount",
            values.get("amount", v.decimal_value(amount)),
            "number",
            'min="0.01" step="0.01"',
        )
        result += v.select(
            "Akun kas/bank",
            "bank_account_id",
            [(x["id"], x["code"] + " · " + x["name"]) for x in banking.accounts(conn)],
            values.get("bank_account_id", ac.system_account(conn, "bank")),
        )
        result += v.input_field(
            "Keterangan",
            "description",
            values.get(
                "description", "Pembayaran komisi" if direction == "pay" else "Pemulihan lebih bayar komisi"
            ),
            extra='maxlength="500"',
        )
        result += (
            '</div><button class="button primary" type="submit">'
            + ("Posting pembayaran" if direction == "pay" else "Posting penerimaan pemulihan")
            + "</button></form></section>"
        )
    rows = conn.execute(
        "SELECT p.*,d.number,r.id reversal_id,r.effective_date reversed_date FROM commission_payments p JOIN documents d ON d.id=p.document_id LEFT JOIN commission_payment_reversals r ON r.payment_id=p.id WHERE p.accrual_id=? ORDER BY p.effective_date,p.created_at,p.id",
        (accrual_id,),
    ).fetchall()
    table_rows = []
    for row in rows:
        reverse = ""
        if user["role"] != "viewer" and not row["reversal_id"]:
            reverse = (
                f'<details><summary>Balikkan</summary><form method="post" action="/commissions/payments/{v.h(row["id"])}/reverse">{v.hidden(csrf)}'
                + v.input_field(
                    "Tanggal pembalik",
                    "date",
                    max(date.today().isoformat(), cp._last_event_date(conn, accrual_id)),
                    "date",
                )
                + v.input_field("Alasan pembalik", "reason", extra='maxlength="500"')
                + '<button class="button danger" type="submit">Posting pembalik</button></form></details>'
            )
        table_rows.append(
            [
                v.h(row["effective_date"]),
                v.h("Pembayaran" if row["direction"] == "pay" else "Pemulihan"),
                ac.amount_display(row["amount_minor"]),
                v.link("/documents/" + row["document_id"], row["number"]),
                v.badge(
                    "Dibalik" if row["reversal_id"] else "Terposting",
                    "amber" if row["reversal_id"] else "mint",
                ),
                reverse or "—",
            ]
        )
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Pembayaran & pembalik</h2></div>'
        + v.table(["Tanggal", "Jenis", "Nominal", "Jurnal", "Status", "Aksi"], table_rows)
        + "</section>"
    )
    adjustments = conn.execute(
        "SELECT a.*,d.number,d.status FROM commission_adjustments a JOIN trade_documents d ON d.id=a.return_trade_id WHERE a.accrual_id=? ORDER BY a.effective_date,a.id",
        (accrual_id,),
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Pengurangan karena retur</h2></div>'
        + v.table(
            ["Tanggal", "Retur sumber", "Pengurangan", "Status sumber"],
            [
                [
                    v.h(x["effective_date"]),
                    v.link("/trade/" + x["return_trade_id"], x["number"]),
                    ac.amount_display(x["amount_minor"]),
                    v.h(x["status"]),
                ]
                for x in adjustments
            ],
        )
        + "</section>"
    )
    return result


def _variant_list(conn: sqlite3.Connection, user: sqlite3.Row) -> str:
    action = (
        v.link("/variants/new", "+ Generasikan varian", "button primary")
        if user["role"] != "viewer"
        else v.badge("Baca saja")
    )
    result = v.page_heading(
        "PRODUK / VARIAN",
        "Kombinasi produk",
        "SKU anak nyata dengan snapshot opsi; produk induk dan histori transaksi tidak direklasifikasi.",
        action,
    )
    result += (
        '<section class="panel">'
        + v.table(
            ["Induk", "SKU induk", "Kombinasi", "Dibuat UTC", "Aksi"],
            [
                [
                    v.h(row["parent_name"]),
                    v.h(row["parent_sku"]),
                    v.h(len(row["products"])),
                    v.h(row["created_at"]),
                    v.link("/variants/" + row["id"], "Lihat varian →"),
                ]
                for row in cp.list_variant_groups(conn)
            ],
        )
        + "</section>"
    )
    return result


def _variant_form(conn: sqlite3.Connection, csrf: str, params: dict[str, str], values: dict[str, Any]) -> str:
    result = v.page_heading(
        "VARIAN / GENERASI NYATA",
        "Generasikan SKU anak",
        "Pilih sampai tiga dimensi. Maksimal 200 kombinasi per generasi, dan tidak ada stok awal yang dibuat otomatis.",
    )
    result += (
        '<form class="panel editor" method="post" action="/variants/new">'
        + v.hidden(csrf, str(values.get("key") or params.get("intent") or secrets.token_urlsafe(24)))
        + '<div class="form-grid">'
    )
    products = [
        (x["id"], x["sku"] + " · " + x["name"])
        for x in conn.execute("SELECT * FROM products ORDER BY name")
        if cfg.master_is_active(conn, "products", x["id"])
    ]
    definitions = [
        (x["id"], x["name"] + " · " + ", ".join(x["attributes"]["options"]))
        for x in cfg.list_records(conn, "variant")
    ]
    result += v.select("Produk induk", "parent_product_id", products, values.get("parent_product_id", ""))
    for i in range(1, 4):
        result += _optional_select(
            f"Dimensi varian {i}" + (" (wajib)" if i == 1 else " (opsional)"),
            f"variant_{i}",
            definitions,
            str(values.get(f"variant_{i}", "")),
        )
    result += v.input_field(
        "Awalan SKU (opsional, maks. 16 karakter)",
        "sku_prefix",
        values.get("sku_prefix", ""),
        extra='maxlength="16"',
        required=False,
    )
    result += v.input_field(
        "Harga anak baru IDR (kosong = harga induk)",
        "price",
        values.get("price", ""),
        "number",
        'min="0" step="0.01"',
        required=False,
    )
    result += _optional_select(
        "Pelacakan persediaan anak (kosong = ikut induk)",
        "stock",
        [("true", "Aktifkan stok baru tanpa saldo"), ("false", "Jasa / nonstok")],
        str(values.get("stock", "")),
    )
    result += (
        '</div><div class="alert info">Kombinasi yang sudah ada digunakan ulang, tanpa mengubah harga/jenis stok/histori anak lama. Perubahan opsi menjadi generasi baru. Definisi dibuat di Pengaturan → Varian produk.</div><div class="form-actions">'
        + v.link("/variants", "Batal", "button secondary")
        + '<button class="button primary" type="submit">Generasikan varian</button></div></form>'
    )
    return result


def _variant_detail(conn: sqlite3.Connection, group_id: str, user: sqlite3.Row) -> str:
    group = cp.get_variant_group(conn, group_id)
    result = v.page_heading(
        "VARIAN / SNAPSHOT GENERASI",
        group["parent_name"],
        group["parent_sku"],
        v.link("/variants", "← Kembali", "button secondary"),
    )
    result += (
        '<section class="panel">'
        + v.table(
            ["SKU", "Nama", "Pilihan saat dibuat", "Harga jual", "Pelacakan", "Master"],
            [
                [
                    v.h(x["sku"]),
                    v.h(x["name"]),
                    v.h(" · ".join(p["name"] + ": " + p["value"] for p in x["options"])),
                    ac.amount_display(x["price_minor"]),
                    v.badge("Inventori" if x["stock"] else "Jasa / nonstok", "mint"),
                    v.link("/master/products/" + x["id"] + "/edit", "Ubah master")
                    if user["role"] != "viewer"
                    else "—",
                ]
                for x in group["products"]
            ],
        )
        + '</section><section class="panel editor"><details><summary>Versi definisi yang digunakan</summary><pre>'
        + v.h(json.dumps(group["definitions"], ensure_ascii=False, indent=2))
        + "</pre></details></section>"
    )
    return result


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    if (
        path not in {"/commissions", "/variants"}
        and not path.startswith("/commissions/")
        and not path.startswith("/variants/")
    ):
        return None
    result = UIResult(
        title="Komisi & varian", current="Penjualan" if path.startswith("/commissions") else "Produk"
    )
    try:
        if path == "/commissions" and method == "GET":
            result.content = _commission_list(conn)
        elif path.startswith("/commissions/payments/") and path.endswith("/reverse") and method == "POST":
            require_role(user)
            payment_id = path.split("/")[3]
            payment = conn.execute(
                "SELECT accrual_id FROM commission_payments WHERE id=?", (payment_id,)
            ).fetchone()
            if not payment:
                raise ac.ValidationError("Pembayaran komisi tidak ditemukan.")
            cp.reverse_commission_payment(
                conn,
                user,
                {"payment_id": payment_id, "date": values.get("date"), "reason": values.get("reason")},
                str(values.get("key", "")),
            )
            return UIResult(redirect="/commissions/" + payment["accrual_id"] + "?saved=1")
        elif path.startswith("/commissions/") and len(path.split("/")) in {3, 4}:
            accrual_id = path.split("/")[2]
            if method == "POST" and len(path.split("/")) == 4:
                require_role(user)
                action = path.split("/")[3]
                if action not in {"pay", "refund"}:
                    return None
                data = {
                    k: v_
                    for k, v_ in values.items()
                    if k in {"date", "amount", "bank_account_id", "description"}
                } | {"accrual_id": accrual_id}
                (cp.pay_commission if action == "pay" else cp.refund_commission)(
                    conn, user, data, str(values.get("key", ""))
                )
                return UIResult(redirect="/commissions/" + accrual_id + "?saved=1")
            result.content = _commission_detail(conn, user, csrf, accrual_id, values)
        elif path == "/variants" and method == "GET":
            result.content = _variant_list(conn, user)
        elif path == "/variants/new":
            require_role(user)
            if method == "GET":
                if not params.get("intent"):
                    return UIResult(redirect=path + "?intent=" + secrets.token_urlsafe(24))
                if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", params["intent"]):
                    raise ac.ValidationError("Identitas form tidak valid.")
                previous = conn.execute(
                    "SELECT result_id FROM idempotency_keys WHERE key=? AND actor_id=? AND action='variants.generate'",
                    (params["intent"], user["id"]),
                ).fetchone()
                if previous:
                    return UIResult(redirect="/variants/" + previous["result_id"] + "?saved=1")
                result.content = _variant_form(conn, csrf, params, values)
            else:
                data = {
                    k: v_ for k, v_ in values.items() if k in {"parent_product_id", "price", "sku_prefix"}
                }
                data["variant_ids"] = [
                    values.get("variant_" + str(i)) for i in range(1, 4) if values.get("variant_" + str(i))
                ]
                if values.get("stock") not in {None, ""}:
                    data["stock"] = values["stock"]
                group_id = cp.generate_variants(conn, user, data, str(values.get("key", "")))
                return UIResult(redirect="/variants/" + group_id + "?saved=1")
        elif path.startswith("/variants/") and len(path.split("/")) == 3 and method == "GET":
            result.content = _variant_detail(conn, path.split("/")[2], user)
        else:
            return None
    except AccessDenied:
        raise
    except (ac.ValidationError, sqlite3.IntegrityError) as error:
        result.status = "422 Unprocessable Content"
        message = (
            str(error)
            if isinstance(error, ac.ValidationError)
            else "Referensi atau SKU berbenturan; tidak ada perubahan parsial yang disimpan."
        )
        try:
            if path == "/variants/new":
                result.content = _variant_form(conn, csrf, params, values)
            elif path.startswith("/commissions/") and not path.startswith("/commissions/payments/"):
                result.content = _commission_detail(conn, user, csrf, path.split("/")[2], values)
            else:
                result.content = v.page_heading("VALIDASI", "Permintaan tidak disimpan", message)
        except (ac.ValidationError, KeyError, ValueError):
            result.content = v.page_heading("VALIDASI", "Periksa data Anda", message)
        result.content = '<div class="alert error" role="alert">' + v.h(message) + "</div>" + result.content
    return result
