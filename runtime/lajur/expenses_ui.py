"""Expense fields shared by the original discoverable create/detail routes."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import configuration, expenses, local_files
from . import views as v


def editor(conn: sqlite3.Connection, data: dict[str, Any], actor: sqlite3.Row | None = None) -> str:
    from .operations_ui import _bank_options, _configuration_inputs

    banks = _bank_options(conn)
    taxes = configuration.list_records(conn, "tax")
    purchases = [(x["id"], x["name"]) for x in taxes if x["attributes"]["scope"] in {"both", "purchase"}]
    withholding = [(x["id"], x["name"]) for x in taxes if x["attributes"]["scope"] == "withholding"]

    def optional(label: str, name: str, choices: list[tuple[str, str]], value: str) -> str:
        return v.select(label, name, choices, value).replace(" required>", ">", 1)

    result = '<div class="form-grid">'
    result += v.select(
        "Cara pembayaran",
        "payment_mode",
        [("direct", "Bayar langsung"), ("deferred", "Bayar nanti — catat utang biaya")],
        data.get("payment_mode", "direct"),
    )
    result += optional(
        "Dibayar dari (untuk bayar langsung)",
        "bank_account_id",
        banks,
        data.get("bank_account_id", ac.system_account(conn, "bank")),
    )
    from .expense_policy import STANDARD_METHODS, STANDARD_TERMS

    result += optional(
        "Metode pembayaran (catatan)",
        "payment_method_id",
        [(key, value[0]) for key, value in STANDARD_METHODS.items()]
        + [
            (x["id"], x["name"] + " · perusahaan") for x in configuration.list_records(conn, "payment_method")
        ],
        data.get("payment_method_id", ""),
    )
    terms = [(key, value[0], value[1]) for key, value in STANDARD_TERMS.items()] + [
        (x["id"], x["name"] + " · perusahaan", x["attributes"]["days"])
        for x in configuration.list_records(conn, "term")
    ]
    result += (
        '<label>Termin (untuk Bayar nanti)<select name="term_id" data-expense-term><option value="">Custom · tanggal manual</option>'
        + "".join(
            '<option value="'
            + v.h(identity)
            + '" data-days="'
            + str(days)
            + '" '
            + ("selected" if identity == data.get("term_id") else "")
            + ">"
            + v.h(name)
            + "</option>"
            for identity, name, days in terms
        )
        + "</select></label>"
    )
    result += v.input_field(
        "Jatuh tempo (untuk bayar nanti)",
        "due_date",
        data.get("due_date", data.get("date", date.today().isoformat())),
        "date",
        required=False,
    )
    result += v.input_field(
        "Nomor", "number_display", "Otomatis sesuai pengaturan penomoran", extra="readonly", required=False
    )
    result += v.input_field(
        "Referensi", "reference", data.get("reference", ""), extra='maxlength="200"', required=False
    )
    result += optional(
        "Pajak pemotongan (opsional)", "withholding_tax_id", withholding, data.get("withholding_tax_id", "")
    )
    result += v.select(
        "Nominal baris",
        "tax_mode",
        [("exclusive", "Sebelum pajak"), ("inclusive", "Harga termasuk pajak")],
        data.get("tax_mode", "exclusive"),
    )
    result += v.input_field(
        "Pesan", "message", data.get("message", ""), extra='maxlength="2000"', required=False
    )
    result += '</div><p class="muted">Pilih apakah nominal sudah termasuk pajak. Untuk harga termasuk pajak, dasar dibulatkan per baris dan pajak menjadi selisih agar jumlah tetap tepat. Pemotongan dihitung atas dasar sebelum pajak. Metode pembayaran hanya catatan, tanpa koneksi provider atau data kartu.</p>'
    result += '<div class="line-editor" data-line-editor><div data-rows>'
    rows = data.get("lines") or [{"account_id": data.get("account_id", ""), "amount": data.get("amount", "")}]
    for item in rows:
        result += '<div class="line-row expense-row">'
        result += v.select(
            "Akun beban", "line_account_id", v.account_options(conn, "expense"), item.get("account_id", "")
        )
        result += v.input_field(
            "Keterangan baris (opsional)",
            "line_description",
            item.get("description", ""),
            extra='maxlength="500"',
            required=False,
        )
        result += v.input_field(
            "Nominal baris (IDR)",
            "line_amount",
            item.get("amount", ""),
            "number",
            'min="0.01" step="0.01"',
        )
        result += optional("Pajak masukan (opsional)", "line_tax_id", purchases, item.get("tax_id", ""))
        result += '<button type="button" class="remove-line" aria-label="Hapus baris">×</button></div>'
    result += (
        '</div><button type="button" class="button secondary" data-add-line>+ Tambah baris</button></div>'
    )
    # Custom fields use the existing typed renderer. Common trade-only inputs
    # are intentionally omitted; tags remain company-local configuration IDs.
    result += (
        '<div class="form-grid">' + _configuration_inputs(conn, "expense", data, common=False) + "</div>"
    )
    tags = configuration.list_records(conn, "tag")
    if tags:
        result += "<fieldset><legend>Tag biaya</legend>"
        for tag in tags:
            selected = tag["id"] in data.get("tag_ids", []) or data.get("tag_" + tag["id"])
            result += f'<label><input type="checkbox" name="tag_{v.h(tag["id"])}" value="1" {"checked" if selected else ""}>{v.h(tag["name"])}</label>'
        result += "</fieldset>"
    if local_files.upload_unavailable(conn):
        result += '<p class="muted">' + local_files.UNAVAILABLE_NOTICE + ' Biaya tetap dapat disimpan tanpa lampiran.</p>'
    elif v.can_write("/files/upload"):
        result += '<fieldset><legend>Bukti biaya (opsional)</legend><label>PDF pasif, TXT/CSV, PNG/JPEG/WebP; maksimal10MiB<input type="file" name="proof" accept=".pdf,.txt,.csv,.png,.jpg,.jpeg,.webp"></label><p class="muted">Bukti ditampung privat sebelum review; kaitan ke biaya disimpan atomik saat posting. Batal tidak membuat jurnal.</p>'
        if data.get("upload_id") and actor is not None:
            from .adjustment_uploads import owned

            meta = owned(conn, actor, str(data["upload_id"]), str(data.get("key", "")))
            result += (
                '<input type="hidden" name="upload_id" value="'
                + v.h(meta["id"])
                + '"><p>Bukti tertampung: '
                + v.link("/expense-proofs/uploads/" + meta["id"] + "/download", meta["filename"])
                + " · SHA256 "
                + v.h(meta["content_sha256"])
                + "</p>"
            )
        result += "</fieldset>"
    else:
        result += '<p class="muted">Izin menulis Lampiran diperlukan untuk unggah bukti; biaya dapat dibuat tanpa berkas.</p>'
    return (
        result
        + '<p class="muted">Koreksi memakai pembalik dan dokumen pengganti; bukti dan jurnal asal tetap tersimpan.</p>'
    )


def detail(conn: sqlite3.Connection, document: str) -> str:
    item = expenses.profile(conn, document)
    if not item:
        return ""
    snapshot = item["snapshot"]
    position = expenses.payment_position(conn, document)
    result = (
        '<section class="panel expense-detail"><div class="panel-heading"><h2>Rincian biaya</h2>'
        + v.badge("Bayar nanti" if item["mode"] == "deferred" else "Bayar langsung")
        + "</div>"
    )
    result += v.table(
        ["Akun pada saat posting", "Keterangan", "Sebelum pajak", "Pajak masukan"],
        [
            [
                v.h(line["account_code"] + " · " + line["account_name"]),
                v.h(line["description"]),
                ac.amount_display(line["net_minor"]),
                ac.amount_display((line["tax"] or {}).get("tax_minor", 0)),
            ]
            for line in item["lines"]
        ],
    )
    result += v.table(
        ["Status pembayaran saat ini", "Dibayar", "Sisa utang"],
        [
            [
                v.h(
                    {
                        "paid": "Lunas",
                        "partial": "Sebagian",
                        "unpaid": "Belum dibayar",
                        "void": "Dibatalkan",
                    }.get(position["status"], position["status"])
                ),
                ac.amount_display(position["paid_minor"]),
                ac.amount_display(position["open_minor"]),
            ]
        ],
    )
    result += (
        "<dl><dt>Nominal masukan</dt><dd>"
        + v.h("Termasuk pajak" if snapshot.get("tax_mode") == "inclusive" else "Sebelum pajak")
        + "</dd><dt>Termin saat dibuat</dt><dd>"
        + v.h((snapshot.get("term") or {}).get("name", "—"))
        + "</dd><dt>Metode (catatan)</dt><dd>"
        + v.h((snapshot.get("payment_method") or {}).get("name", "—"))
        + "</dd></dl>"
    )
    result += v.table(
        ["Dasar biaya", "Pajak masukan", "Pemotongan", "Kas / utang kepada penerima"],
        [
            [
                ac.amount_display(item[name])
                for name in ["net_minor", "tax_minor", "withholding_minor", "payable_minor"]
            ]
        ],
    )
    result += (
        "<dl><dt>Referensi</dt><dd>"
        + v.h(snapshot["reference"] or "—")
        + "</dd><dt>Pesan</dt><dd>"
        + v.h(snapshot["message"] or "—")
        + "</dd><dt>Tag saat posting</dt><dd>"
        + v.h(", ".join(x["name"] for x in snapshot["tags"]) or "—")
        + "</dd></dl>"
    )
    if item["claim_id"]:
        result += v.link(
            "/claims/" + item["claim_id"], "Lihat utang, pembayaran sebagian & pembalik", "button secondary"
        )
    if snapshot.get("custom_fields"):
        names = {record["id"]: record["name"] for record in snapshot.get("custom_field_definitions", [])}
        result += v.table(
            ["Custom field saat posting", "Nilai"],
            [[v.h(names.get(key, key)), v.h(value)] for key, value in snapshot["custom_fields"].items()],
        )
    if local_files.upload_unavailable(conn):
        result += '<p class="muted">' + local_files.UNAVAILABLE_NOTICE + '</p>'
    else:
        result += v.link("/files?document_id=" + document, "Lampiran dokumen", "button secondary")
    from .expense_proofs import proofs

    evidence = proofs(conn, document)
    if evidence:
        result += v.table(
            ["Bukti awal immutable", "Ukuran", "SHA256"],
            [
                [
                    v.link("/expense-proofs/uploads/" + meta["id"] + "/download", meta["filename"]),
                    str(meta["byte_length"]),
                    v.h(meta["content_sha256"]),
                ]
                for meta in evidence
            ],
        )
    result += '<p class="muted">Nilai dan kebijakan tersimpan saat posting; master tidak menghitung ulang jurnal lama. Posisi pembayaran saat ini berasal dari alokasi aktif, bukan posisi as-of tanggal dokumen. Kesetaraan seluruh perhitungan pajak sumber belum dibuktikan.</p></section>'
    return result


def status_cards(conn: sqlite3.Connection, params: dict[str, str]) -> str:
    records = expenses.summary(conn, params)
    labels = {"paid": "Lunas", "partial": "Sebagian", "unpaid": "Belum dibayar", "void": "Dibatalkan"}
    return (
        '<section class="metrics" aria-label="Ringkasan status Biaya saat ini">'
        + "".join(
            '<article class="metric"><span>'
            + v.h(labels[status])
            + "</span><strong>"
            + str(item["count"])
            + "</strong><small>Nominal "
            + ac.amount_display(item["total_minor"])
            + " · sisa "
            + ac.amount_display(item["open_minor"])
            + "</small></article>"
            for status, item in records.items()
        )
        + '</section><p class="muted">Ringkasan mengikuti seluruh filter, bukan hanya halaman tampak. Status pembayaran saat ini; tanggal filter membatasi tanggal biaya.</p>'
    )
