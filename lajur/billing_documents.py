"""Read-only contract/consolidation snapshots, print and full-filter CSV exports."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from typing import Any

from . import combined_billing, history, progress_billing, progress_lines
from . import operations_ui as ui
from . import views as v

COLUMNS = [
    (name, label)
    for name, label in [
        ("record", "Jenis baris"),
        ("id", "ID sumber"),
        ("parent", "ID induk"),
        ("number", "Nomor"),
        ("date", "Tanggal"),
        ("due", "Jatuh tempo"),
        ("revision", "Versi plafon"),
        ("status", "Status"),
        ("description", "Keterangan"),
        ("original_net", "Bersih awal"),
        ("net", "Bersih/plafon kini"),
        ("gross", "Total termasuk pajak"),
        ("tax", "Pajak"),
        ("planned", "Bersih direncanakan"),
        ("earned", "Bersih diinvoiskan"),
        ("open", "Saldo/sisa"),
        ("credit", "Kredit"),
        ("source", "ID dokumen terkait"),
        ("basis", "Dasar saldo"),
        ("snapshot", "Snapshot JSON"),
    ]
]


def contract_records(conn: sqlite3.Connection, identity: str) -> Iterator[dict[str, Any]]:
    item = progress_billing.get_contract(conn, identity)
    common = {"parent": identity, "basis": "last_recorded_revision_and_all_committed_documents"}
    yield {
        **common,
        "record": "contract",
        "id": identity,
        "number": item["number"],
        "date": item["effective_date"],
        "revision": item["revision"],
        "status": item["status"],
        "description": item["description"],
        "original_net": ui.dec(item["original_net_minor"]),
        "net": ui.dec(item["net_minor"]),
        "gross": ui.dec(item["gross_minor"]),
        "planned": ui.dec(item["net_minor"] - item["remaining_plan_minor"]),
        "earned": ui.dec(item["earned_net_minor"]),
        "tax": ui.dec(item["earned_tax_minor"]),
        "open": ui.dec(item["advance_available_minor"]),
        "snapshot": json.dumps(item["snapshot"], ensure_ascii=False, sort_keys=True),
    }
    for line in item["lines"]:
        yield {
            **common,
            "record": "contract_line",
            "id": line["id"],
            "revision": line["introduced_revision"],
            "description": line["snapshot"]["name"],
            "original_net": ui.dec(line["original_net_minor"]),
            "net": ui.dec(line["net_minor"]),
            "gross": ui.dec(line["net_minor"] + progress_lines.tax_total(line, line["net_minor"])),
            "tax": progress_lines.tax_label(line),
            "planned": ui.dec(line["planned_minor"]),
            "earned": ui.dec(line["earned_minor"]),
            "source": line["product_id"],
            "snapshot": json.dumps(line["snapshot"], ensure_ascii=False, sort_keys=True),
        }
    for stage in item["stages"]:
        invoice = stage["invoice"]
        yield {
            **common,
            "record": "stage",
            "id": stage["id"],
            "due": stage["due_date"],
            "revision": stage["contract_revision"],
            "status": stage["status"],
            "description": stage["description"],
            "gross" if stage["kind"] == "dp" else "net": ui.dec(stage["amount_minor"]),
            "source": invoice["id"] if invoice else "",
            "number": invoice["number"] if invoice else "",
            "open": ui.dec(stage["open_minor"]),
            "snapshot": json.dumps({"kind": stage["kind"], "void_date": stage["void_date"]}, sort_keys=True),
        }
        for advance in stage["advances"]:
            yield {
                **common,
                "record": "advance",
                "id": advance["id"],
                "parent": stage["id"],
                "number": advance["number"],
                "date": advance["effective_date"],
                "status": advance["status"],
                "gross": ui.dec(advance["total_minor"]),
                "open": ui.dec(advance["available_minor"]),
                "snapshot": json.dumps({key: advance[key] for key in ["used_minor", "refunded_minor"]}),
            }
    for event in item["amendments"]:
        yield {
            **common,
            "record": "amendment",
            "id": event["id"],
            "revision": event["revision"],
            "date": event["effective_date"],
            "description": event["reason"],
            "original_net": ui.dec(event["old_net_minor"]),
            "net": ui.dec(event["new_net_minor"]),
            "gross": ui.dec(event["new_gross_minor"]),
        }
        for line in event["lines"]:
            yield {
                **common,
                "record": "amendment_line",
                "id": line["line_id"],
                "parent": event["id"],
                "revision": event["revision"],
                "original_net": ui.dec(line["old_net_minor"]),
                "net": ui.dec(line["new_net_minor"]),
                "status": "added" if line["added"] else "revised",
            }


def group_records(conn: sqlite3.Connection, identity: str, as_of: str | None) -> Iterator[dict[str, Any]]:
    item = combined_billing.get_group(conn, identity, as_of)
    common = {"parent": identity, "basis": item["balance_mode"] + (":" + item["as_of"] if as_of else "")}
    yield {
        **common,
        "record": "consolidation_nonposting",
        "id": identity,
        "number": item["number"],
        "date": item["effective_date"],
        "due": item["due_date"],
        "status": item["status"],
        "description": item["description"],
        "original_net": ui.dec(item["original_open_minor"]),
        "open": ui.dec(item["open_minor"]),
        "credit": ui.dec(item["credit_minor"]),
        "snapshot": json.dumps(item["snapshot"], ensure_ascii=False, sort_keys=True),
    }
    for row in item["invoices"]:
        yield {
            **common,
            "record": "source_invoice",
            "id": row["invoice_id"],
            "number": row["snapshot"]["number"],
            "date": row["snapshot"]["effective_date"],
            "due": row["snapshot"]["due_date"],
            "gross": ui.dec(row["original_total_minor"]),
            "original_net": ui.dec(row["original_open_minor"]),
            "open": ui.dec(row["balance_minor"]),
            "snapshot": json.dumps(row["snapshot"], ensure_ascii=False, sort_keys=True),
        }
    for row in item["receipts"]:
        yield {
            **common,
            "record": "consolidation_payment",
            "id": row["id"],
            "number": row["number"],
            "date": row["effective_date"],
            "status": row["status"],
            "gross": ui.dec(row["total_minor"]),
        }


def export(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    kind: str,
    params: dict[str, str],
    identity: str | None = None,
) -> ui.UIResult:
    def records() -> Iterator[dict[str, Any]]:
        # Fetch only after csv_stream opens its consistent transaction; no cursor
        # or live database remains attached to the response body.
        ids = (
            [identity]
            if identity
            else (
                row["id"]
                for row in history.iter_records(
                    conn, "progress_contracts" if kind == "contracts" else "billing_groups", params
                )
            )
        )
        for item_id in ids:
            yield from (
                contract_records(conn, item_id)
                if kind == "contracts"
                else group_records(conn, item_id, params.get("as_of"))
            )

    return ui.UIResult(
        stream=history.csv_stream(conn, actor, kind, params, records(), COLUMNS),
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", 'attachment; filename="' + kind + '.csv"')],
    )


def print_contract(conn: sqlite3.Connection, identity: str) -> ui.UIResult:
    item = progress_billing.get_contract(conn, identity)
    records = list(contract_records(conn, identity))
    parties = item["snapshot"]
    body = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + v.h(item["number"])
        + '</title><link rel="stylesheet" href="/static/billing-print.css"></head><body class="billing-print"><p class="eyebrow">LAJUR · KONTRAK JASA / NONPOSTING</p><h1>'
        + v.h(item["number"])
        + "</h1><p>"
        + v.h(item["description"])
        + "</p><p>"
        + v.h(parties["company"]["name"])
        + " → "
        + v.h(parties["contact"]["name"])
        + "</p><p>Versi terakhir tercatat "
        + str(item["revision"])
        + '. Ringkasan mencakup seluruh posting termasuk bertanggal masa depan; bukan posisi historis as-of. Invoice/jurnal asal tetap otoritatif. Nilai DP termasuk pajak; progres/final bersih. Tidak menerbitkan invoice/jurnal baru.</p><p class="screen-only">'
        + v.link("/contracts/" + identity, "Kembali ke kontrak")
        + " · Gunakan menu cetak browser untuk mencetak/menyimpan PDF.</p>"
    )
    for kind, title, keys in [
        (
            "contract",
            "Ringkasan kontrak",
            ["date", "status", "original_net", "net", "gross", "earned", "tax", "open"],
        ),
        (
            "contract_line",
            "Rincian jasa — snapshot awal dan plafon kini",
            ["description", "revision", "original_net", "net", "tax", "planned", "earned"],
        ),
        (
            "stage",
            "Tahap dan sumber invoice",
            ["description", "revision", "due", "status", "net", "gross", "number", "open"],
        ),
        ("advance", "Uang muka", ["number", "date", "status", "gross", "open"]),
        (
            "amendment",
            "Revisi plafon nonposting",
            ["revision", "date", "description", "original_net", "net", "gross"],
        ),
    ]:
        labels = dict(COLUMNS)
        body += (
            "<h2>"
            + v.h(title)
            + "</h2>"
            + v.table(
                [labels[k] for k in keys],
                [[v.h(row.get(k, "")) for k in keys] for row in records if row["record"] == kind],
            )
        )
    body += '<h2>Pihak saat kontrak dibuat</h2><div class="parties">'
    for key, title in [("company", "Perusahaan"), ("contact", "Pelanggan")]:
        party = parties[key]
        body += "<section><h3>" + title + "</h3><strong>" + v.h(party["name"]) + "</strong><dl>"
        for field, label in [
            ("country", "Negara"),
            ("email", "Email"),
            ("phone", "Telepon"),
            ("billing_address", "Alamat penagihan"),
            ("shipping_address", "Alamat pengiriman"),
            ("address", "Alamat"),
            ("tax_number", "NPWP"),
        ]:
            if party.get(field):
                body += "<dt>" + label + "</dt><dd>" + v.h(party[field]) + "</dd>"
        body += "</dl></section>"
    body += "</div></body></html>"
    return ui.UIResult(body=body.encode(), content_type="text/html; charset=utf-8")
