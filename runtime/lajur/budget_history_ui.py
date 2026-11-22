"""Read-only recorded budget observations, separate from current/revision reports."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import budget_history, budget_observation_print, budgets, business_policy, history
from . import operations_ui as ui
from . import views as v
from .db import transaction

ROOT = "/budgets/history"
NOTICE = "Histori ini menyimpan kondisi yang diketahui saat transaksi berhasil dicatat. Periode pembukuan berbeda dari waktu observasi UTC. Komitmen memakai PO dalam periode dan invoice efektif sampai akhir periode, dengan status PO/pengiriman yang diketahui saat observasi tersebut. Riwayat sebelum observasi pertama tidak direkonstruksi; komitmen hanya net PO jasa akun beban, sebelum pajak/ongkir."


def _row(item: dict[str, Any]) -> dict[str, Any]:
    report = item["snapshot"]["report"]
    return {
        "id": item["id"],
        "period": item["period"],
        "sequence": item["sequence"],
        "recorded_at": item["recorded_at"],
        "revision": report["version"]["revision"],
        "actual_minor": sum(x["actual_minor"] for x in report["lines"] if x["kind"] == "expense"),
        "commitment_minor": sum(x["commitment_minor"] for x in report["lines"] if x["kind"] == "expense"),
        "order_count": len({x["order_id"] for x in item["snapshot"]["commitments"]}),
        "sha256": item["snapshot_sha256"],
    }


def dispatch(
    conn: sqlite3.Connection, path: str, params: dict[str, str], actor: sqlite3.Row, method: str
) -> ui.UIResult:
    business_policy._no_tenant(params)
    if method != "GET":
        return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET")])
    period = params.get("period") or date.today().strftime("%Y-%m")
    budgets.period_dates(period)
    if path in {ROOT, ROOT + "/export.csv"}:
        if path.endswith(".csv"):
            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "budget_observations",
                    params,
                    (_row(x) for x in budget_history.records(conn, period, params)),
                    [
                        ("id", "ID observasi"),
                        ("period", "Periode buku"),
                        ("sequence", "Urutan periode"),
                        ("recorded_at", "Diketahui saat UTC"),
                        ("revision", "Revisi rencana"),
                        ("actual_minor", "Aktual beban minor IDR"),
                        ("commitment_minor", "Komitmen beban minor IDR"),
                        ("order_count", "Jumlah PO aktif"),
                        ("sha256", "SHA256 snapshot"),
                    ],
                ),
                content_type="text/csv; charset=utf-8",
                headers=[
                    ("Content-Disposition", 'attachment; filename="histori-anggaran-' + period + '.csv"')
                ],
            )
        with transaction(conn):
            page = history.collect_page(budget_history.records(conn, period, params), params)
        html = v.page_heading(
            "ANGGARAN / HISTORI TERSIMPAN",
            "Histori komitmen dan realisasi",
            NOTICE,
            v.link("/budgets?" + urlencode({"period": period}), "Laporan periode", "button secondary"),
        )
        html += history.filters(
            ROOT, params, extra=ui.entry("Periode pembukuan", "period", {"period": period}, type_="month")
        )
        html += v.link(
            ROOT + "/export.csv?" + urlencode({**params, "period": period}),
            "Ekspor seluruh observasi CSV",
            "button secondary",
        )
        if not page.total:
            html += '<section class="empty-state" role="status"><h2>Belum ada observasi periode ini</h2><p>Observasi mulai tersimpan pada perubahan rencana atau transaksi setelah fitur tersedia. Tidak ada histori lama yang dibuat-buat dari keadaan hari ini.</p></section>'
        html += ui.panel(
            "Kondisi saat dicatat",
            ["Urutan", "Diketahui saat UTC", "Rencana", "Aktual beban", "Komitmen beban", "PO aktif"],
            [
                [
                    v.link(ROOT + "/" + row["id"], str(row["sequence"])),
                    v.h(row["recorded_at"]),
                    "Revisi " + str(row["revision"]),
                    ac.amount_display(row["actual_minor"]),
                    ac.amount_display(row["commitment_minor"]),
                    str(row["order_count"]),
                ]
                for row in (_row(x) for x in page.items)
            ],
        )
        return ui.UIResult(
            "Histori anggaran", html + history.pager(ROOT, {**params, "period": period}, page), "Anggaran"
        )
    match = re.fullmatch(ROOT + r"/([^/]+)", path)
    if not match:
        raise LookupError()
    item = budget_history.get(conn, match[1])
    snapshot = item["snapshot"]
    report = snapshot["report"]
    if params.get("format") == "print":
        return ui.UIResult(
            body=budget_observation_print.render(item, NOTICE), content_type="text/html; charset=utf-8"
        )
    if params.get("format") == "commitments.csv":
        accounts = {line["id"]: line for line in report["lines"]}
        records = (
            {
                **line,
                "format": "lajur-budget-commitments-v1",
                "observation_id": item["id"],
                "period": item["period"],
                "sequence": item["sequence"],
                "recorded_at": item["recorded_at"],
                "budget_revision": report["version"]["revision"],
                "snapshot_sha256": item["snapshot_sha256"],
                "account_code": accounts[line["account_id"]]["code"],
                "account_name": accounts[line["account_id"]]["name"],
                "invoice_ids_json": json.dumps(line["invoice_ids"], ensure_ascii=False),
            }
            for line in snapshot["commitments"]
        )
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "budget_observation_commitments",
                {"id": item["id"]},
                records,
                [
                    ("format", "Format"),
                    ("observation_id", "ID observasi"),
                    ("period", "Periode buku"),
                    ("sequence", "Urutan observasi"),
                    ("recorded_at", "Diketahui saat UTC"),
                    ("budget_revision", "Revisi rencana"),
                    ("snapshot_sha256", "SHA256 snapshot"),
                    ("order_id", "ID PO"),
                    ("number", "Nomor PO snapshot"),
                    ("description", "Keterangan PO snapshot"),
                    ("date", "Tanggal PO"),
                    ("status", "Status PO snapshot"),
                    ("line_id", "ID baris PO"),
                    ("product_id", "ID produk"),
                    ("account_id", "ID akun"),
                    ("account_code", "Kode akun snapshot"),
                    ("account_name", "Nama akun snapshot"),
                    ("quantity_milli", "Qty dasar miliunit"),
                    ("consumed_quantity_milli", "Qty direalisasi miliunit"),
                    ("remaining_quantity_milli", "Qty sisa miliunit"),
                    ("net_minor", "Net dasar minor IDR"),
                    ("remaining_minor", "Sisa net minor IDR"),
                    ("invoice_ids_json", "ID invoice realisasi JSON"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="snapshot-komitmen-anggaran-v1.csv"')],
        )
    if params.get("format") == "csv":
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "budget_observation_lines",
                {"id": item["id"]},
                report["lines"],
                [
                    ("code", "Kode snapshot"),
                    ("name", "Nama akun snapshot"),
                    ("kind", "Jenis"),
                    ("amount_minor", "Rencana minor IDR"),
                    ("actual_minor", "Aktual minor IDR"),
                    ("commitment_minor", "Komitmen minor IDR"),
                    ("remaining_minor", "Sisa minor IDR"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="snapshot-anggaran.csv"')],
        )
    html = v.page_heading(
        "ANGGARAN / SNAPSHOT IMMUTABLE",
        report["period"] + " · observasi " + str(item["sequence"]),
        NOTICE,
        v.link(ROOT + "?" + urlencode({"period": item["period"]}), "Kembali ke histori", "button secondary"),
    )
    html += (
        '<section class="panel editor"><h2>'
        + v.h(snapshot["company"]["name"])
        + "</h2><p>Diketahui saat "
        + v.h(item["recorded_at"])
        + " UTC · rencana revisi "
        + str(report["version"]["revision"])
        + " · "
        + v.h(report["version"]["reason"])
        + '</p><p>Nilai, nama akun dan kondisi PO berikut berasal dari snapshot; tidak diganti dengan nama/status saat ini.</p><p class="muted snapshot-hash">SHA256 '
        + v.h(item["snapshot_sha256"])
        + "</p></section>"
    )
    html += v.link(path + "?format=print", "Cetak snapshot anggaran", "button secondary")
    html += v.link(path + "?format=csv", "Ekspor semua akun snapshot CSV", "button secondary")
    html += v.link(path + "?format=commitments.csv", "Ekspor rincian komitmen PO CSV", "button secondary")
    html += ui.panel(
        "Akun saat observasi",
        ["Kode / nama snapshot", "Rencana", "Aktual", "Komitmen", "Sisa"],
        [
            [
                v.h(x["code"] + " · " + x["name"]),
                *[
                    ac.amount_display(x[k])
                    for k in ["amount_minor", "actual_minor", "commitment_minor", "remaining_minor"]
                ],
            ]
            for x in report["lines"]
        ],
    )
    html += ui.panel(
        "PO jasa dan realisasi saat observasi",
        ["Pesanan snapshot", "Status saat itu", "Baris sumber", "Qty dasar / direalisasi", "Sisa net IDR"],
        [
            [
                v.link("/trade/" + x["order_id"], x["number"]),
                v.h(x["status"]),
                v.h(x["line_id"]),
                ui.quantity(x["quantity_milli"]) + " / " + ui.quantity(x["consumed_quantity_milli"]),
                ac.amount_display(x["remaining_minor"]),
            ]
            for x in snapshot["commitments"]
        ],
    )
    return ui.UIResult("Snapshot anggaran", html, "Anggaran")
