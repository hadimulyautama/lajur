"""Read-only expense print documents, frozen identities and current allocations."""

from __future__ import annotations

import sqlite3
import tempfile
from collections.abc import Iterator
from urllib.parse import urlencode

from . import accounting as ac
from . import expense_proofs, expenses, history
from . import views as v
from .db import now, transaction
from .document_snapshots import identity_for

LABELS = {"paid": "Lunas", "partial": "Dibayar sebagian", "unpaid": "Belum dibayar", "void": "Dibatalkan"}


def _start(title: str) -> str:
    return (
        '<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(title)
        + '</title><link rel="stylesheet" href="/static/expense-print.css"><body><main><div class="screen-only"><p>Gunakan menu Cetak browser untuk cetak atau simpan PDF. Tampilan ini hanya membaca data.</p></div>'
    )


def _finish() -> str:
    return (
        "<footer>Lajur · Dokumen lokal sintetis · IDR · Dicetak UTC "
        + v.h(now())
        + "</footer></main></body></html>"
    )


def document(conn: sqlite3.Connection, document_id: str) -> str:
    with transaction(conn):
        doc = conn.execute("SELECT * FROM documents WHERE id=? AND kind='expense'", (document_id,)).fetchone()
        if not doc:
            raise ac.ValidationError("Biaya tidak ditemukan pada perusahaan ini.")
        identity = identity_for(conn, "financial", document_id)
        item = expenses.profile(conn, document_id)
        position = expenses.payment_position(conn, document_id)
        company, contact = identity["company"], identity["contact"] or {}
        result = _start("Bukti Biaya " + doc["number"])
        result += (
            '<nav class="screen-only">'
            + v.link("/documents/" + document_id, "← Kembali ke Biaya")
            + '</nav><header><div><strong class="brand">lajur.</strong><h1>Bukti Biaya</h1><p>'
            + v.h(company["name"])
            + "</p><p>"
            + v.h(company.get("billing_address") or "")
            + "</p><p>"
            + v.h(company.get("email") or "")
            + "</p></div><dl><dt>Nomor</dt><dd>"
            + v.h(doc["number"])
            + "</dd><dt>Tanggal</dt><dd>"
            + v.h(doc["effective_date"])
            + "</dd><dt>Jatuh tempo</dt><dd>"
            + v.h(doc["due_date"] or "—")
            + "</dd><dt>Penerima saat dibuat</dt><dd>"
            + v.h(contact.get("name") or "—")
            + "</dd><dt>Status saat cetak</dt><dd>"
            + v.h(LABELS[position["status"]])
            + "</dd></dl></header><p>"
            + v.h(doc["description"])
            + "</p>"
        )
        if identity["notice"]:
            result += '<p class="notice">' + v.h(identity["notice"]) + "</p>"
        if item:
            snapshot = item["snapshot"]
            result += v.table(
                ["Akun saat posting", "Keterangan", "Masukan", "Dasar", "Pajak masukan"],
                [
                    [
                        v.h(line["account_code"] + " · " + line["account_name"]),
                        v.h(line["description"]),
                        ac.amount_display(line.get("input_minor", line["net_minor"])),
                        ac.amount_display(line["net_minor"]),
                        ac.amount_display((line["tax"] or {}).get("tax_minor", 0)),
                    ]
                    for line in item["lines"]
                ],
            )
            result += (
                "<p>Masukan: "
                + v.h("termasuk pajak" if snapshot.get("tax_mode") == "inclusive" else "sebelum pajak")
                + " · Termin: "
                + v.h((snapshot.get("term") or {}).get("name", "—"))
                + " · Metode (catatan): "
                + v.h((snapshot.get("payment_method") or {}).get("name", "—"))
                + "</p>"
            )
            result += v.table(
                ["Dasar", "Pajak", "Pemotongan", "Kepada penerima"],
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
                + v.h(", ".join(tag["name"] for tag in snapshot["tags"]) or "—")
                + "</dd></dl>"
            )
            fields = {record["id"]: record["name"] for record in snapshot.get("custom_field_definitions", [])}
            if snapshot.get("custom_fields"):
                result += v.table(
                    ["Custom field saat posting", "Nilai"],
                    [
                        [v.h(fields.get(key, key)), v.h(value)]
                        for key, value in snapshot["custom_fields"].items()
                    ],
                )
        else:
            result += '<p class="notice">Dokumen lama tidak mempunyai snapshot rincian pajak/metode. Nilai tidak dihitung ulang atau ditebak. Nama akun pada tabel jurnal di bawah mengikuti master saat ini.</p>'
        result += "<h2>Posisi pembayaran saat cetak</h2>" + v.table(
            ["Nominal kepada penerima", "Dibayar aktif", "Sisa utang"],
            [
                [
                    ac.amount_display(doc["total_minor"]),
                    ac.amount_display(position["paid_minor"]),
                    ac.amount_display(position["open_minor"]),
                ]
            ],
        )
        reversed_documents = {event["source_document_id"] for event in position["reversals"]}
        if position["payments"]:
            result += v.table(
                ["Tanggal", "Dokumen bayar", "Nominal", "Status"],
                [
                    [
                        v.h(payment["effective_date"]),
                        v.h(payment["number"]),
                        ac.amount_display(payment["amount_minor"]),
                        "Dibalik" if payment["document_id"] in reversed_documents else "Aktif",
                    ]
                    for payment in position["payments"]
                ],
            )
        if position["reversals"]:
            result += v.table(
                ["Tanggal pembalik", "Dokumen", "Alasan"],
                [
                    [v.h(event["effective_date"]), v.h(event["document_id"]), v.h(event["reason"])]
                    for event in position["reversals"]
                ],
            )
        journal = conn.execute(
            "SELECT a.code,a.name,l.description,l.debit_minor,l.credit_minor FROM journal_lines l JOIN journal_entries e ON e.id=l.entry_id JOIN accounts a ON a.id=l.account_id WHERE e.document_id=? ORDER BY l.rowid",
            (document_id,),
        ).fetchall()
        result += "<h2>Jurnal sumber immutable</h2>" + v.table(
            ["Kode akun", "Nama master saat ini", "Keterangan", "Debit", "Kredit"],
            [
                [
                    v.h(row["code"]),
                    v.h(row["name"]),
                    v.h(row["description"]),
                    ac.amount_display(row["debit_minor"]),
                    ac.amount_display(row["credit_minor"]),
                ]
                for row in journal
            ],
        )
        proof = expense_proofs.proofs(conn, document_id)
        if proof:
            result += "<h2>Bukti awal</h2>" + v.table(
                ["Nama berkas", "Bytes", "SHA256"],
                [
                    [v.h(record["filename"]), str(record["byte_length"]), v.h(record["content_sha256"])]
                    for record in proof
                ],
            )
        result += (
            '<p class="notice">Identitas/rincian yang tersedia memakai snapshot saat posting; posisi pembayaran memakai alokasi aktif saat cetak. Ini bukan laporan as-of dan tidak mengubah jurnal. Bukti pembatalan tetap terhubung melalui pembalik.</p>'
            + _finish()
        )
        return result


def listing(conn: sqlite3.Connection, params: dict[str, str]) -> Iterator[bytes]:
    spool = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")

    def write(html: str) -> None:
        spool.write(html.encode())

    try:
        with transaction(conn):
            totals = expenses.summary(conn, params)
            write(_start("Daftar Biaya"))
            write(
                '<nav class="screen-only">'
                + v.link("/documents?" + urlencode({**params, "kind": "expense"}), "← Kembali ke daftar")
                + "</nav><h1>Daftar Biaya</h1><p>Seluruh hasil filter, bukan halaman tampak. Status pembayaran saat ini; tanggal filter membatasi tanggal biaya.</p>"
            )
            write(
                v.table(
                    ["Filter", "Nilai"],
                    [
                        [v.h(key), v.h(value)]
                        for key, value in params.items()
                        if key in {"q", "start", "end", "contact_id", "expense_status"}
                    ],
                )
            )
            write(
                v.table(
                    ["Status", "Jumlah", "Nominal", "Dibayar aktif", "Sisa"],
                    [
                        [
                            v.h(LABELS[status]),
                            str(item["count"]),
                            ac.amount_display(item["total_minor"]),
                            ac.amount_display(item["paid_minor"]),
                            ac.amount_display(item["open_minor"]),
                        ]
                        for status, item in totals.items()
                    ],
                )
            )
            write(
                "<table><thead><tr><th>Nomor</th><th>Tanggal</th><th>Penerima / keterangan</th><th>Status</th><th>Nominal</th><th>Dibayar</th><th>Sisa</th></tr></thead><tbody>"
            )
            for row in history.iter_records(conn, "documents", {**params, "kind": "expense"}):
                write(
                    "<tr><td>"
                    + v.h(row["number"])
                    + "</td><td>"
                    + v.h(row["effective_date"])
                    + "</td><td>"
                    + v.h((row["contact"] + " · " if row["contact"] else "") + row["description"])
                    + "</td><td>"
                    + v.h(LABELS[row["expense_payment_status"]])
                    + "</td><td>"
                    + ac.amount_display(row["total_minor"])
                    + "</td><td>"
                    + ac.amount_display(row["expense_paid_minor"])
                    + "</td><td>"
                    + ac.amount_display(
                        0 if row["status"] == "void" else row["total_minor"] - row["expense_paid_minor"]
                    )
                    + "</td></tr>"
                )
            write("</tbody></table>" + _finish())
        spool.seek(0)
    except BaseException:
        spool.close()
        raise
    return history.FileChunks(spool)
