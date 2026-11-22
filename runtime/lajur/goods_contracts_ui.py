"""Company-scoped goods contract planning, source allocations and immutable history."""
# SQL structure uses only fixed history._criteria fragments; values stay bound.
# ruff: noqa: S608

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from datetime import date
from typing import Any

from . import accounting as ac
from . import business_policy, history, trade
from . import goods_agreements as agreement
from . import goods_contracts as model
from . import goods_execution as execution
from . import operations_ui as ui
from . import views as v
from .security import require_role

ROOT = "/goods-contracts"
LABELS = {"dp": "Uang muka (DP)", "progress": "Progres", "final": "Final"}
WARNING = "Tambahan Lajur · kontrak barang dari order baru. Pengiriman mencatat stok/HPP; invoice termin hanya mencatat piutang, pendapatan dan pajak. DP adalah liabilitas. Satu termin dapat memiliki beberapa invoice sumber dan satu ringkasan gabungan nonposting."
LIMITS = "Saat ini: barang stok nonpaket, tanpa jasa/ongkir/potongan header. Revisi sisa memakai kontrak penerus; bagian yang sudah dikirim mempertahankan basis original. Pajak DP khusus dan kesetaraan algoritme Kledo belum diverifikasi."


def detail_data(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    current = execution.state(conn, identity)
    item = current["contract"]
    for stage in item["stages"]:
        stage["execution"] = None
        row = conn.execute(
            "SELECT e.*,v.effective_date void_date,v.reason void_reason FROM goods_stage_executions e LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE e.stage_id=?",
            (stage["id"],),
        ).fetchone()
        if row:
            event = dict(row)
            event["invoices"] = [
                trade.get_document(conn, x[0])
                for x in conn.execute(
                    "SELECT invoice_id FROM goods_stage_invoices WHERE execution_id=? ORDER BY invoice_id",
                    (event["id"],),
                )
            ]
            for invoice in event["invoices"]:
                invoice["open_minor"] = trade.open_amount(conn, invoice["id"])
            stage["execution"] = event
        stage["advances"] = []
        for row in conn.execute(
            "SELECT d.* FROM goods_advances a JOIN trade_documents d ON d.id=a.advance_id WHERE a.stage_id=? ORDER BY d.created_at,d.id",
            (stage["id"],),
        ):
            advance = dict(row)
            advance["refunded_minor"] = trade.advance_refunded(conn, advance["id"])
            advance["used_minor"] = conn.execute(
                "SELECT COALESCE(SUM(a.amount_minor),0) FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? AND d.status='posted'",
                (advance["id"],),
            ).fetchone()[0]
            advance["available_minor"] = (
                max(0, advance["total_minor"] - advance["refunded_minor"] - advance["used_minor"])
                if advance["status"] == "posted"
                else 0
            )
            stage["advances"].append(advance)
    return current


def _records(conn: sqlite3.Connection, params: dict[str, Any]) -> Iterator[dict[str, Any]]:
    criteria, values = history._criteria(params, "number||' '||description", "effective_date")
    for row in conn.execute(
        "SELECT * FROM goods_contracts WHERE "
        + criteria
        + " ORDER BY effective_date DESC,created_at DESC,id DESC",
        values,
    ):  # noqa: S608
        yield dict(row)


def _version_export(conn: sqlite3.Connection, identity: str) -> Iterator[dict[str, Any]]:
    current = detail_data(conn, identity)
    item = current["contract"]
    common = {"contract": item["number"]}
    yield {
        **common,
        "record": "contract",
        "id": item["id"],
        "date": item["effective_date"],
        "description": item["description"],
        "net_minor": item["net_minor"],
        "tax_minor": item["tax_minor"],
        "snapshot": json.dumps(
            {"company": item["company"], "source": item["source"]}, ensure_ascii=False, sort_keys=True
        ),
    }
    for line in item["lines"]:
        yield {
            **common,
            "record": "line",
            "id": line["id"],
            "description": line["snapshot"]["product"]["name"],
            "quantity_milli": line["quantity_milli"],
            "net_minor": line["net_minor"],
            "tax_minor": line["tax_minor"],
            "snapshot": json.dumps(line["snapshot"], ensure_ascii=False, sort_keys=True),
        }
    documents = {item["order_id"]}
    for stage in item["stages"]:
        yield {
            **common,
            "record": "stage",
            "id": stage["id"],
            "date": stage["due_date"],
            "description": stage["kind"] + " · " + stage["description"],
            "amount_minor": stage["amount_minor"],
            "status": "cancelled" if stage["cancelled_date"] else "planned",
            "snapshot": json.dumps(
                {name: stage[name] for name in ("cancelled_date", "cancel_reason")}, ensure_ascii=False
            ),
        }
        event = stage["execution"]
        if event:
            yield {
                **common,
                "record": "execution",
                "id": event["id"],
                "date": event["effective_date"],
                "description": stage["description"],
                "status": "void" if event["void_date"] else "active",
                "snapshot": json.dumps(
                    {
                        name: event[name]
                        for name in ("source_hash", "billing_group_id", "void_date", "void_reason")
                    },
                    ensure_ascii=False,
                ),
            }
            for allocation in conn.execute(
                "SELECT * FROM goods_delivery_allocations WHERE execution_id=? ORDER BY rowid", (event["id"],)
            ):
                yield {
                    **common,
                    "record": "allocation",
                    "id": allocation["id"],
                    "description": allocation["delivery_line_id"],
                    "quantity_milli": allocation["quantity_milli"],
                    "net_minor": allocation["net_minor"],
                    "tax_minor": allocation["tax_minor"],
                    "status": "void" if event["void_date"] else "active",
                    "snapshot": json.dumps(
                        dict(
                            conn.execute(
                                "SELECT input_quantity,input_unit,numerator,denominator FROM goods_allocation_inputs WHERE allocation_id=?",
                                (allocation["id"],),
                            ).fetchone()
                        ),
                        ensure_ascii=False,
                    ),
                }
            documents.update(x["id"] for x in event["invoices"])
        for advance in stage["advances"]:
            documents.add(advance["id"])
            for application in conn.execute(
                "SELECT a.*,d.status FROM trade_advance_applications a JOIN trade_documents d ON d.id=a.document_id WHERE a.advance_id=? ORDER BY a.rowid",
                (advance["id"],),
            ):
                documents.add(application["document_id"])
                yield {
                    **common,
                    "record": "dp_application",
                    "id": application["id"],
                    "description": application["invoice_id"],
                    "amount_minor": application["amount_minor"],
                    "status": application["status"],
                }
    documents.update(x["trade_document_id"] for x in current["deliveries"])
    # Related source/settlement headers only; never traverse an allocation from
    # a combined payment into unrelated invoices or another contract.
    linked = set(documents)
    for document_id in sorted(documents):
        document = trade.get_document(conn, document_id)
        linked.update(x["id"] for x in document["related"] if x["kind"] in {"payment", "memo", "return"})
    for document_id in sorted(linked):
        document = trade.get_document(conn, document_id)
        yield {
            **common,
            "record": "trade_document",
            "id": document_id,
            "date": document["effective_date"],
            "description": document["number"] + " · " + document["kind"],
            "net_minor": document["subtotal_minor"],
            "tax_minor": document["tax_minor"],
            "amount_minor": document["total_minor"],
            "status": document["status"],
            "snapshot": json.dumps(
                {"source_id": document["source_id"], "ledger_document_id": document["ledger_document_id"]},
                sort_keys=True,
            ),
        }


def _export_records(conn: sqlite3.Connection, identity: str) -> Iterator[dict[str, Any]]:
    root = agreement.root(conn, identity)
    for contract in agreement.nodes(conn, identity):
        yield from _version_export(conn, contract)
        for event in conn.execute("SELECT * FROM goods_amendments WHERE parent_contract_id=?", (contract,)):
            yield {
                "record": "amendment",
                "contract": model.get(conn, contract)["number"],
                "id": event["id"],
                "date": event["effective_date"],
                "description": event["reason"],
                "snapshot": event["snapshot_json"],
            }
            for limit in conn.execute(
                "SELECT * FROM goods_fulfillment_limits WHERE amendment_id=?", (event["id"],)
            ):
                yield {
                    "record": "fulfillment_limit",
                    "contract": model.get(conn, contract)["number"],
                    "id": limit["contract_line_id"],
                    "quantity_milli": limit["quantity_milli"],
                    "description": event["id"],
                }
    for event in conn.execute(
        "SELECT * FROM goods_agreement_events WHERE root_contract_id=? ORDER BY sequence", (root,)
    ):
        yield {
            "record": "agreement_event",
            "contract": model.get(conn, root)["number"],
            "id": event["id"],
            "date": event["effective_date"],
            "description": event["reason"],
            "status": event["kind"],
            "snapshot": event["snapshot_json"],
        }
        for limit in conn.execute("SELECT * FROM goods_fulfillment_limits WHERE event_id=?", (event["id"],)):
            yield {
                "record": "fulfillment_limit",
                "contract": model.get(conn, root)["number"],
                "id": limit["contract_line_id"],
                "quantity_milli": limit["quantity_milli"],
                "description": event["id"],
            }


def _detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, printing: bool = False
) -> ui.UIResult:
    current = detail_data(conn, identity)
    item = current["contract"]
    root = ROOT + "/" + identity
    actions = v.link(
        root if printing else root + "/print",
        "Kembali ke kontrak" if printing else "Cetak kontrak",
        "button secondary",
    )
    opened = item["agreement_status"]["kind"] == "reopen"
    ids = agreement.nodes(conn, identity)
    available = sum(x["available_minor"] for x in agreement.advances(conn, identity))
    if not printing:
        if opened:
            actions += ui.action_link(root + "/stages/new", "+ Rencanakan tahap", actor)
            if available:
                actions += ui.action_link(root + "/apply", "Terapkan DP", actor) + ui.action_link(
                    root + "/refund", "Refund DP", actor
                )
        actions += v.link(root + "/export.csv", "CSV kontrak", "button secondary")
        if actor["role"] == "owner":
            if opened and identity == ids[-1] and not item["amendment"]:
                actions += ui.action_link(root + "/amend", "Revisi sisa belum dikirim", actor)
            actions += ui.action_link(
                root + "/lifecycle",
                "Tutup / batalkan agreement" if opened else "Buka kembali agreement",
                actor,
            )
    html = v.page_heading("PENAGIHAN BERTAHAP / BARANG", item["number"], WARNING, actions)
    html += (
        '<section class="panel editor"><h2>'
        + v.h(item["description"])
        + "</h2><p>"
        + v.h(item["company"]["name"])
        + " · "
        + v.h(item["effective_date"])
        + " · "
        + v.h(item["source"]["contact_name"])
        + "</p><p>Order sumber: "
        + v.link("/trade/" + item["order_id"] + "?side=sale", item["source"]["number"])
        + "</p><p>"
        + v.h(LIMITS)
        + "</p></section>"
    )
    html += ui.panel(
        "Agreement lintas versi",
        ["Versi sumber", "Status agreement", "Plafon bruto kini", "Cash neto diterima", "DP tersedia"],
        [
            [
                " → ".join(v.link(ROOT + "/" + x, model.get(conn, x)["number"]) for x in ids),
                "Aktif"
                if opened
                else v.h(
                    {"close": "Ditutup — selesai", "cancel": "Ditutup — sisa dibatalkan"}.get(
                        item["agreement_status"]["kind"], "Aktif"
                    )
                    + " · "
                    + item["agreement_status"]["effective_date"]
                ),
                ac.amount_display(agreement.gross(conn, identity)),
                ac.amount_display(agreement.cash_exposure(conn, identity)),
                ac.amount_display(available),
            ]
        ],
    )
    html += ui.panel(
        "Plafon dan penagihan aktif — seluruh histori, termasuk tanggal masa depan",
        ["Bersih kontrak", "Pajak kontrak", "Belum direncanakan", "Bersih ditagih", "Pajak ditagih"],
        [
            [
                ac.amount_display(item["net_minor"]),
                ac.amount_display(item["tax_minor"]),
                ac.amount_display(item["remaining_plan_minor"]),
                ac.amount_display(sum(x["net_minor"] for x in current["allocations"])),
                ac.amount_display(sum(x["tax_minor"] for x in current["allocations"])),
            ]
        ],
    )
    html += ui.panel(
        "Rincian dan kuantitas dasar — snapshot saat kontrak",
        [
            "Produk",
            "Unit dasar",
            "Qty original",
            "Batas versi kini",
            "Dikirim aktif",
            "Ditagih aktif",
            "Bersih original",
            "Pajak original",
        ],
        [
            [
                v.h(line["snapshot"]["product"]["sku"] + " · " + line["snapshot"]["product"]["name"]),
                v.h(line["snapshot"]["product"]["unit"]),
                ui.quantity(line["quantity_milli"]),
                ui.quantity(line["fulfillment_cap_milli"]),
                ui.quantity(
                    sum(
                        x["quantity_milli"]
                        for x in current["deliveries"]
                        if x["order_line_id"] == line["order_line_id"]
                    )
                ),
                ui.quantity(
                    sum(
                        x["quantity_milli"]
                        for x in current["allocations"]
                        if x["contract_line_id"] == line["id"]
                    )
                ),
                ac.amount_display(line["net_minor"]),
                ac.amount_display(line["tax_minor"]),
            ]
            for line in item["lines"]
        ],
    )
    rows, advances = [], []
    for stage in item["stages"]:
        event = stage["execution"]
        status = (
            "Dibatalkan " + stage["cancelled_date"]
            if stage["cancelled_date"]
            else "Dibalik " + event["void_date"]
            if event and event["void_date"]
            else "Ditagih"
            if event
            else "Direncanakan"
        )
        choices = ""
        if not printing and opened and not stage["cancelled_date"]:
            if not event:
                action, label = (
                    ("receive", "Terima DP") if stage["kind"] == "dp" else ("issue", "Tagih pengiriman")
                )
                received = sum(a["total_minor"] for a in stage["advances"] if a["status"] == "posted")
                if stage["kind"] != "dp" or (
                    not item["amendment"]
                    and received < stage["amount_minor"]
                    and agreement.cash_exposure(conn, identity) < agreement.gross(conn, identity)
                ):
                    choices += ui.action_link("/goods-stages/" + stage["id"] + "/" + action, label, actor)
            if event and not event["void_date"]:
                choices += ui.action_link(
                    "/goods-executions/" + event["id"] + "/void", "Balikkan seluruh termin", actor
                )
            else:
                choices += ui.action_link(
                    "/goods-stages/" + stage["id"] + "/cancel", "Batalkan rencana", actor
                )
        links = ""
        if event:
            links = (
                " ".join(v.link("/trade/" + x["id"] + "?side=sale", x["number"]) for x in event["invoices"])
                or "Tanpa invoice: alokasi bernilai nol"
            )
            if event["billing_group_id"]:
                links += " · " + v.link(
                    "/billing-groups/" + event["billing_group_id"], "Ringkasan gabungan nonposting"
                )
            if event["void_date"]:
                links += " · Alasan: " + v.h(event["void_reason"])
        rows.append(
            [
                str(stage["sequence"]),
                v.h(LABELS[stage["kind"]] + " · " + stage["description"]),
                v.h(stage["due_date"]),
                ac.amount_display(stage["amount_minor"]),
                v.h(status),
                links,
                choices,
            ]
        )
        for advance in stage["advances"]:
            advances.append(
                [
                    v.h(stage["description"]),
                    v.link("/trade/" + advance["id"] + "?side=sale", advance["number"]),
                    ac.amount_display(advance["total_minor"]),
                    ac.amount_display(advance["used_minor"]),
                    ac.amount_display(advance["refunded_minor"]),
                    ac.amount_display(advance["available_minor"]),
                    v.h(advance["status"]),
                ]
            )
    html += ui.panel(
        "Tahap — DP nominal bruto; progres/final nilai bersih",
        ["Urut", "Tahap", "Jatuh tempo", "Rencana", "Status", "Dokumen terkait", "Tindakan"],
        rows,
    )
    html += ui.panel(
        "Penerimaan DP dan saldo",
        ["Tahap", "Dokumen DP", "Diterima", "Diterapkan", "Refund", "Tersedia", "Status"],
        advances,
    )
    html += ui.panel(
        "Pengiriman terposting — buat melalui order sumber",
        ["Pengiriman", "Tanggal", "Qty dasar", "Sudah ditagih", "Sisa"],
        [
            [
                v.link("/trade/" + x["trade_document_id"] + "?side=sale", x["delivery_number"]),
                v.h(x["effective_date"]),
                ui.quantity(x["quantity_milli"]),
                ui.quantity(x["allocated_quantity_milli"]),
                ui.quantity(x["available_quantity_milli"]),
            ]
            for x in current["deliveries"]
        ],
    )
    html += ui.panel(
        "Histori alokasi dan unit input",
        ["Tahap", "Pengiriman", "Input", "Qty dasar", "Bersih", "Pajak", "Status"],
        [
            [
                v.h(x["stage_name"]),
                v.h(x["delivery_number"]),
                v.h(x["input_quantity"] + " " + x["input_unit"]),
                ui.quantity(x["quantity_milli"]),
                ac.amount_display(x["net_minor"]),
                ac.amount_display(x["tax_minor"]),
                "Dibalik " + v.h(x["void_date"]) if x["void_date"] else "Aktif",
            ]
            for x in conn.execute(
                "SELECT a.*,i.input_quantity,i.input_unit,d.number delivery_number,s.description stage_name,v.effective_date void_date FROM goods_delivery_allocations a JOIN goods_allocation_inputs i ON i.allocation_id=a.id JOIN goods_stage_executions e ON e.id=a.execution_id JOIN goods_stages s ON s.id=e.stage_id JOIN trade_lines l ON l.id=a.delivery_line_id JOIN trade_documents d ON d.id=l.trade_document_id LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE s.contract_id=? ORDER BY a.rowid",
                (identity,),
            )
        ],
    )
    html += "<p>Invoice dibalik secara utuh per termin dari urutan terbaru. Pembayaran/pemakaian DP harus dilepas terlebih dahulu. Pembalikan invoice tidak membalik pengiriman atau HPP. Jurnal asli dan pembalik tetap tersedia melalui dokumen terkait.</p>"
    html += v.link(ROOT, "Semua kontrak barang", "button secondary")
    if printing:
        body = (
            '<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
            + v.h(item["number"])
            + '</title><link rel="stylesheet" href="/static/billing-print.css"><body class="billing-print">'
            + html
            + "</body></html>"
        )
        return ui.UIResult(body=body.encode(), content_type="text/html; charset=utf-8")
    return ui.UIResult(item["number"], html, "Penagihan bertahap")


def _form(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    csrf: str,
    path: str,
    item: dict[str, Any] | None,
    stage: dict[str, Any] | None,
    data: dict[str, Any],
    error: str = "",
    quoted: dict[str, Any] | None = None,
) -> ui.UIResult:
    target = ROOT + "/" + item["id"] if item else ROOT
    fields = '<div class="form-grid">'
    title, submit = "Kontrak barang dari order", "Simpan kontrak tanpa jurnal"
    action = path.rsplit("/", 1)[-1]
    if path == ROOT + "/new":
        orders = [
            (x["id"], x["number"] + " · " + x["description"])
            for x in conn.execute(
                "SELECT d.* FROM trade_documents d WHERE d.side='sale' AND d.kind='order' AND d.status IN('open','accepted') AND NOT EXISTS(SELECT 1 FROM goods_contracts g WHERE g.order_id=d.id) ORDER BY d.effective_date DESC,d.id"
            )
        ]
        fields += ui.choose("Order penjualan belum dipenuhi", "order_id", orders, data)
        fields += ui.entry("Tanggal kontrak", "date", data, date.today().isoformat(), "date") + ui.entry(
            "Nama kontrak", "description", data
        )
    elif action == "new":
        title, submit = "Rencanakan tahap barang", "Simpan rencana tanpa jurnal"
        choices = [
            (k, label) for k, label in LABELS.items() if not item or not item["amendment"] or k != "dp"
        ]
        fields += ui.choose("Jenis tahap", "kind", choices, data)
        fields += ui.entry(
            "Nominal rencana (final kosong = sisa bersih)",
            "amount",
            data,
            type_="number",
            required=False,
            extra='min="0" step="0.01"',
        )
        fields += ui.entry("Jatuh tempo", "due_date", data, date.today().isoformat(), "date") + ui.entry(
            "Uraian tahap", "description", data
        )
    elif action == "issue" and item and stage:
        title, submit = "Tagih pengiriman untuk " + stage["description"], "Terbitkan invoice termin"
        fields += ui.entry(
            "Tanggal invoice", "date", data, min(date.today().isoformat(), stage["due_date"]), "date"
        )
        fields += (
            "</div><p>Rencana bersih: "
            + ac.amount_display(stage["amount_minor"])
            + ". Unit memakai snapshot kontrak; pratinjau/invoice menampilkan hasil tepat dalam unit dasar. Kosongkan rincian yang tidak ditagih.</p>"
        )
        current = execution.state(conn, item["id"])
        lines = {x["order_line_id"]: x for x in item["lines"]}
        fields += ui.panel(
            "Pilih rincian pengiriman",
            ["Sumber", "Produk snapshot", "Unit dasar", "Tersedia", "Qty / unit ditagih"],
            [
                [
                    v.h(x["delivery_number"]),
                    v.h(lines[x["order_line_id"]]["snapshot"]["product"]["name"]),
                    v.h(lines[x["order_line_id"]]["snapshot"]["product"]["unit"]),
                    ui.quantity(x["available_quantity_milli"]),
                    ui.entry(
                        "Qty " + x["delivery_number"] + " rincian " + str(x["sequence"]),
                        "qty_" + x["id"],
                        data,
                        required=False,
                        type_="number",
                        extra='min="0.001" step="0.001"',
                    )
                    + ui.choose(
                        "Satuan " + x["delivery_number"] + " rincian " + str(x["sequence"]),
                        "unit_" + x["id"],
                        [
                            (
                                lines[x["order_line_id"]]["snapshot"]["product"]["unit"],
                                lines[x["order_line_id"]]["snapshot"]["product"]["unit"],
                            ),
                            *[
                                (c["unit_name"], c["unit_name"])
                                for c in lines[x["order_line_id"]]["snapshot"]["unit_conversions"]
                            ],
                        ],
                        data,
                        default=lines[x["order_line_id"]]["snapshot"]["product"]["unit"],
                    ),
                ]
                for x in current["deliveries"]
                if x["available_quantity_milli"] > 0
            ],
        )
        fields += ui.entry("Referensi", "reference", data, required=False) + ui.entry(
            "Sales", "sales_person", data, required=False
        )
        fields += ui._tag_fields(conn, data, data.get("tag_ids")) + ui._configuration_inputs(
            conn, "invoice", data, common=False
        )
        fields += '<button class="button secondary" name="operation" value="preview" type="submit">Pratinjau alokasi</button>'
        if quoted:
            fields += (
                '<input type="hidden" name="expected_state_hash" value="' + v.h(quoted["state_hash"]) + '">'
            )
            fields += ui.panel(
                "Pratinjau nonposting — pembulatan kumulatif",
                ["Pengiriman", "Produk", "Qty dasar", "Bersih", "Pajak"],
                [
                    [
                        v.h(x["delivery_number"]),
                        v.h(x["sku"] + " · " + x["name"]),
                        ui.quantity(x["quantity_milli"]),
                        ac.amount_display(x["net_minor"]),
                        ac.amount_display(x["tax_minor"]),
                    ]
                    for x in quoted["lines"]
                ],
            )
            fields += (
                "<p>"
                + str(quoted["child_count"])
                + " invoice sumber; nilai bersih "
                + ac.amount_display(quoted["net_minor"])
                + ", pajak "
                + ac.amount_display(quoted["tax_minor"])
                + ". "
                + (
                    "Nilai cocok dengan rencana."
                    if quoted["ready"]
                    else "Belum cocok dengan rencana atau final belum mencakup seluruh qty. Ubah qty lalu pratinjau ulang."
                )
                + "</p>"
            )
        result = ui.form(title, WARNING, csrf, path, fields, data, target, submit, error)
        result.content = result.content.replace(
            'type="submit">' + submit,
            'name="operation" value="issue" type="submit"'
            + ("" if quoted and quoted["ready"] else " disabled")
            + ">"
            + submit,
        )
        result.current = "Penagihan bertahap"
        return result
    else:
        fields += ui.entry("Tanggal", "date", data, date.today().isoformat(), "date")
        if action == "receive":
            title, submit = "Terima DP barang", "Catat penerimaan DP"
            fields += ui.entry("Nominal DP bruto", "amount", data, type_="number")
            fields += ui.choose(
                "Rekening kas / bank",
                "bank_account_id",
                ui._bank_options(conn),
                data,
                ac.system_account(conn, "bank"),
            )
            fields += "<p>DP masuk ke rekening yang dipilih dan dicatat sebagai liabilitas; bukan pendapatan atau pengiriman.</p>"
        elif action in {"void", "cancel"}:
            title, submit = (
                ("Balikkan seluruh invoice termin", "Posting pembalik termin")
                if action == "void"
                else ("Batalkan rencana tahap", "Batalkan rencana")
            )
            fields += ui.entry("Alasan", "reason", data)
        elif action in {"apply", "refund"} and item:
            current = detail_data(conn, item["id"])["contract"]
            title, submit = (
                ("Terapkan DP barang", "Terapkan DP")
                if action == "apply"
                else ("Refund DP barang", "Posting refund DP")
            )
            advances = [a for a in agreement.advances(conn, item["id"]) if a["available_minor"] > 0]
            fields += ui.choose(
                "DP tersedia",
                "advance_id",
                [(a["id"], a["number"] + " · " + ac.amount_display(a["available_minor"])) for a in advances],
                data,
            )
            if action == "apply":
                invoices = [
                    a
                    for contract in agreement.nodes(conn, item["id"])
                    for s in detail_data(conn, contract)["contract"]["stages"]
                    if s["execution"] and not s["execution"]["void_date"]
                    for a in s["execution"]["invoices"]
                    if a["status"] == "posted" and a["open_minor"] > 0
                ]
                fields += ui.choose(
                    "Invoice kontrak ini",
                    "invoice_id",
                    [(a["id"], a["number"] + " · " + ac.amount_display(a["open_minor"])) for a in invoices],
                    data,
                )
            fields += ui.entry("Nominal", "amount", data, type_="number")
            if action == "refund":
                fields += ui.entry("Alasan refund", "reason", data)
                fields += ui.choose(
                    "Rekening kas / bank",
                    "bank_account_id",
                    ui._bank_options(conn),
                    data,
                    ac.system_account(conn, "bank"),
                )
    result = ui.form(title, WARNING, csrf, path, fields + "</div>", data, target, submit, error)
    result.current = "Penagihan bertahap"
    return result


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path != ROOT and not path.startswith((ROOT + "/", "/goods-stages/", "/goods-executions/")):
        return None
    if path.endswith(("/amend", "/lifecycle")):
        from .goods_lifecycle_ui import dispatch as lifecycle_dispatch

        return lifecycle_dispatch(conn, path, params, actor, csrf, method, values)
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    if method not in {"GET", "POST"}:
        return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
    if path in {ROOT, ROOT + "/export.csv"} and method == "GET":
        if path.endswith(".csv"):
            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "goods_contracts",
                    params,
                    _records(conn, params),
                    [
                        ("number", "Nomor"),
                        ("effective_date", "Tanggal"),
                        ("description", "Kontrak"),
                        ("order_id", "ID order sumber"),
                    ],
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="kontrak-barang.csv"')],
            )
        page = history.collect_page(_records(conn, params), params)
        html = v.page_heading(
            "TAMBAHAN LAJUR",
            "Kontrak barang bertahap",
            WARNING,
            ui.action_link(ROOT + "/new", "+ Kontrak barang", actor),
        )
        html += (
            v.link("/contracts", "Kontrak jasa", "button secondary")
            + v.link(ui.url(ROOT + "/export.csv", **params), "Ekspor seluruh hasil CSV", "button secondary")
            + history.filters(ROOT, params)
        )
        html += ui.panel(
            "Kontrak perusahaan aktif",
            ["Nomor", "Tanggal", "Nama"],
            [
                [v.link(ROOT + "/" + x["id"], x["number"]), v.h(x["effective_date"]), v.h(x["description"])]
                for x in page.items
            ],
        )
        return ui.UIResult(
            "Kontrak barang bertahap", html + history.pager(ROOT, params, page), "Penagihan bertahap"
        )
    match = re.fullmatch(r"/goods-contracts/([^/]+)(?:/(stages/new|apply|refund|print|export\.csv))?", path)
    stage_match = re.fullmatch(r"/goods-stages/([^/]+)/(issue|receive|cancel)", path)
    void_match = re.fullmatch(r"/goods-executions/([^/]+)/void", path)
    item, stage = None, None
    if path == ROOT + "/new":
        identity, action = "", "create"
    elif match:
        identity, action = match.groups()
        item = model.get(conn, identity)
        if not action and method == "GET":
            return _detail(conn, actor, identity)
        if action == "print" and method == "GET":
            return _detail(conn, actor, identity, True)
        if action == "export.csv" and method == "GET":
            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "goods_contract_detail",
                    params,
                    _export_records(conn, identity),
                    [
                        ("record", "Jenis catatan"),
                        ("contract", "Kontrak"),
                        ("id", "ID sumber"),
                        ("date", "Tanggal / jatuh tempo"),
                        ("description", "Uraian / relasi sumber"),
                        ("status", "Status seluruh histori"),
                        ("amount_minor", "Nominal minor"),
                        ("snapshot", "Snapshot JSON"),
                        ("quantity_milli", "Qty milli dasar"),
                        ("net_minor", "Bersih minor"),
                        ("tax_minor", "Pajak minor"),
                    ],
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="kontrak-barang-rincian.csv"')],
            )
        if action not in {"stages/new", "apply", "refund"}:
            raise LookupError()
    elif stage_match:
        stage_id, action = stage_match.groups()
        row = conn.execute("SELECT contract_id FROM goods_stages WHERE id=?", (stage_id,)).fetchone()
        if not row:
            raise ac.ValidationError("Tahap tidak ditemukan pada perusahaan aktif.")
        item = model.get(conn, row[0])
        stage = next(x for x in item["stages"] if x["id"] == stage_id)
        identity = item["id"]
    elif void_match:
        row = conn.execute(
            "SELECT s.contract_id FROM goods_stage_executions e JOIN goods_stages s ON s.id=e.stage_id WHERE e.id=?",
            (void_match[1],),
        ).fetchone()
        if not row:
            raise ac.ValidationError("Eksekusi tidak ditemukan pada perusahaan aktif.")
        identity, action = row[0], "void"
        item = model.get(conn, identity)
    else:
        raise LookupError()
    require_role(actor)
    target = ROOT + "/" + identity if identity else ROOT + "/{id}"
    data, error, quoted = dict(values), "", None
    if method == "GET":
        data, replay = ui._intent(conn, path, params, actor, target)
        if action == "create" and "order_id" in params:
            order_id = str(params["order_id"])
            prior = conn.execute(
                "SELECT action,result_id FROM idempotency_keys WHERE key=? AND actor_id=?",
                (params.get("intent", ""), actor["id"]),
            ).fetchone()
            if prior:
                saved = conn.execute(
                    "SELECT order_id FROM goods_contracts WHERE id=?", (prior["result_id"],)
                ).fetchone()
                if prior["action"] != "goods.contract" or not saved or saved["order_id"] != order_id:
                    raise ac.ValidationError("Identitas form tidak cocok dengan order sumber.")
            elif not model.order_eligible(conn, order_id):
                raise ac.ValidationError("Order tidak tersedia atau tidak memenuhi syarat kontrak barang.")
        if replay:
            return replay
        if action == "issue" and item:
            data = {
                "reference": item["number"],
                "sales_person": item["source"]["metadata"].get("sales_person", ""),
                "tag_ids": item["source"]["metadata"].get("tag_ids", []),
                **data,
            }
        pending = conn.execute(
            "SELECT request_id FROM approval_request_keys WHERE actor_id=? AND key=?",
            (actor["id"], data["key"]),
        ).fetchone()
        if pending:
            return ui.UIResult(redirect="/approvals/" + pending[0])
    else:
        try:
            key = str(values.get("key", ""))
            if action == "create":
                identity = model.create(
                    conn, actor, {name: values.get(name) for name in ("order_id", "date", "description")}, key
                )
            elif action == "stages/new":
                model.add_stage(
                    conn,
                    actor,
                    identity,
                    {name: values.get(name) for name in ("kind", "amount", "due_date", "description")},
                    key,
                )
            elif action == "issue" and stage:
                quantities = {
                    name.removeprefix("qty_"): value
                    for name, value in values.items()
                    if name.startswith("qty_") and str(value).strip()
                }
                metadata = ui._editor_metadata(values)
                payload = {
                    name: metadata.get(name)
                    for name in ("date", "reference", "sales_person", "tag_ids", "custom_fields")
                }
                payload["quantities"] = quantities
                payload["units"] = {
                    identity: values["unit_" + identity]
                    for identity in quantities
                    if "unit_" + identity in values
                }
                if values.get("operation") == "preview":
                    quoted = execution.quote(conn, stage["id"], payload)
                    return _form(conn, actor, csrf, path, item, stage, data, quoted=quoted)
                if values.get("operation") != "issue":
                    raise ac.ValidationError("Pratinjau alokasi dahulu.")
                payload["expected_state_hash"] = values.get("expected_state_hash", "")
                execution.issue(conn, actor, stage["id"], payload, key)
            elif action == "receive" and stage:
                receipt = {name: values.get(name) for name in ("date", "amount")}
                if "bank_account_id" in values:
                    receipt["bank_account_id"] = values["bank_account_id"]
                execution.receive_dp(conn, actor, stage["id"], receipt, key)
            elif action == "cancel" and stage:
                execution.cancel_stage(
                    conn, actor, stage["id"], {name: values.get(name) for name in ("date", "reason")}, key
                )
            elif action == "void" and void_match:
                execution.void_execution(
                    conn, actor, void_match[1], {name: values.get(name) for name in ("date", "reason")}, key
                )
            elif action in {"apply", "refund"}:
                fields = (
                    ("advance_id", "invoice_id", "date", "amount")
                    if action == "apply"
                    else ("advance_id", "date", "amount", "reason")
                )
                operation = execution.apply_dp if action == "apply" else execution.refund_dp
                payload = {name: values.get(name) for name in fields}
                if action == "refund" and "bank_account_id" in values:
                    payload["bank_account_id"] = values["bank_account_id"]
                operation(conn, actor, identity, payload, key)
            return ui.UIResult(redirect=ROOT + "/" + identity)
        except ac.ValidationError as exc:
            error = str(exc)
    return _form(conn, actor, csrf, path, item, stage, data, error, quoted)
