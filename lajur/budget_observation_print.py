"""Printable budget evidence from a verified immutable observation only."""

from __future__ import annotations

from typing import Any

from . import accounting as ac
from . import export_formats
from . import views as v


def render(item: dict[str, Any], notice: str) -> bytes:
    snapshot = item["snapshot"]
    report = snapshot["report"]
    accounts = {line["id"]: line for line in report["lines"]}
    html = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Snapshot anggaran " + v.h(item["period"]) + "</title>"
        '<link rel="stylesheet" href="/static/billing-print.css"></head><body class="billing-print">'
        '<p class="eyebrow">LAJUR · BUKTI ANGGARAN TERSIMPAN / NONPOSTING</p>'
        "<h1>Snapshot anggaran " + v.h(item["period"]) + "</h1>"
        '<p class="screen-only">'
        + v.link("/budgets/history/" + item["id"], "Kembali ke snapshot")
        + " · Gunakan menu cetak browser untuk mencetak atau menyimpan PDF.</p>"
        "<p>" + v.h(notice) + "</p><dl>"
    )
    for label, value in [
        ("Perusahaan saat observasi", snapshot["company"]["name"]),
        ("ID observasi", item["id"]),
        ("Urutan observasi", item["sequence"]),
        ("Diketahui saat UTC", item["recorded_at"]),
        ("Revisi rencana", report["version"]["revision"]),
        ("Alasan rencana tersimpan", report["version"]["reason"]),
        ("SHA256 snapshot", item["snapshot_sha256"]),
    ]:
        html += "<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>"
    html += (
        "</dl><p>Nama, nilai dan status berikut berasal dari observasi tersimpan, bukan keadaan saat ini. "
    )
    html += "Ringkasan ini tidak memberi hak persetujuan dan tidak menerbitkan jurnal.</p><h2>Akun saat observasi</h2>"
    html += v.table(
        ["Akun snapshot", "Rencana", "Aktual", "Komitmen", "Sisa"],
        [
            [
                v.h(line["code"] + " · " + line["name"]) + "<br>" + v.h(line["id"]),
                *[
                    ac.amount_display(line[key])
                    for key in ["amount_minor", "actual_minor", "commitment_minor", "remaining_minor"]
                ],
            ]
            for line in report["lines"]
        ],
    )
    html += "<h2>Seluruh PO jasa dan realisasi saat observasi</h2>"
    rows = []
    for line in snapshot["commitments"]:
        account = accounts[line["account_id"]]
        rows.append(
            [
                v.h(line["number"])
                + "<br>"
                + v.h(line["description"])
                + "<br>"
                + v.h(line["date"] + " · " + line["status"])
                + "<br>ID PO: "
                + v.h(line["order_id"]),
                "Baris: "
                + v.h(line["line_id"])
                + "<br>Produk: "
                + v.h(line["product_id"])
                + "<br>"
                + v.h(account["code"] + " · " + account["name"])
                + "<br>Akun: "
                + v.h(line["account_id"]),
                " / ".join(
                    export_formats.exact_decimal(line[key], 1000).rstrip("0").rstrip(".").replace(".", ",")
                    for key in ["quantity_milli", "consumed_quantity_milli", "remaining_quantity_milli"]
                ),
                ac.amount_display(line["net_minor"]) + " / " + ac.amount_display(line["remaining_minor"]),
                "<br>".join(v.h(identity) for identity in line["invoice_ids"]) or "Tidak ada pada observasi",
            ]
        )
    html += v.table(
        [
            "Pesanan snapshot",
            "Identitas sumber",
            "Qty dasar / realisasi / sisa",
            "Net dasar / sisa IDR",
            "ID invoice realisasi",
        ],
        rows,
    )
    return (html + "</body></html>").encode("utf-8")
