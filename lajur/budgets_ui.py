"""Budget revision editor and reports with explicit mixed commitment time basis."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import budget_history_ui, budgets, business_policy, history
from . import operations_ui as ui
from . import views as v
from .security import require_role

WARNING = "Tambahan Lajur · anggaran bulanan per akun beban dan target pendapatan. Aktual memakai jurnal periode. Komitmen periode mencakup net PO jasa bertanggal pada bulan pilihan, sebelum pajak/ongkir, dikurangi kuantitas invoice yang efektif sampai akhir bulan. Status PO/pengiriman mengikuti kondisi saat laporan dibaca. Ini bukan rekonstruksi lengkap kondisi historis, stok, WIP atau kas."
STATUS_BASIS = "Terkini saat laporan dibaca"
CSV_FORMAT = "lajur-budget-period-v2"


def _editor(
    conn: sqlite3.Connection, csrf: str, data: dict[str, Any], period: str, error: str = ""
) -> ui.UIResult:
    report = budgets.report(conn, period)
    revision = report["version"]["revision"] if report["version"] else 0
    included = {row["id"]: row["amount_minor"] for row in report["lines"]}
    fields = (
        "<p>"
        + v.h(WARNING)
        + '</p><input type="hidden" name="period" value="'
        + v.h(period)
        + '"><input type="hidden" name="expected_revision" value="'
        + v.h(data.get("expected_revision", revision))
        + '"><div class="form-grid">'
    )
    fields += ui.choose(
        "Kebijakan batas beban",
        "mode",
        [
            ("warning", "Peringatan + audit; transaksi tetap diposting"),
            ("block", "Blok transaksi/komitmen yang melewati batas"),
        ],
        data,
        report["version"]["mode"] if report["version"] else "warning",
    )
    fields += ui.entry("Alasan rencana / revisi", "reason", data)
    fields += (
        "</div><p>Periode "
        + v.h(period)
        + " · revisi dasar "
        + str(revision)
        + ". Nominal kosong berarti akun tidak dibatasi pada revisi baru. Nol adalah batas nol, bukan menonaktifkan. Target pendapatan tidak memblok penjualan. Simpan adalah penggantian lengkap rencana periode, dengan histori revisi tetap utuh.</p>"
    )
    rows = []
    for account in conn.execute(
        "SELECT * FROM accounts WHERE kind IN ('expense','revenue') AND active=1 ORDER BY code,id"
    ):
        name = "budget_" + account["id"]
        value = progress_decimal(included[account["id"]]) if account["id"] in included else ""
        rows.append(
            [
                v.h(account["code"]),
                v.h(account["name"]),
                "Batas beban" if account["kind"] == "expense" else "Target pendapatan",
                ui.entry(
                    account["code"] + " · " + account["name"],
                    name,
                    data,
                    value,
                    "number",
                    required=False,
                    extra='min="0" step="0.01"',
                ),
            ]
        )
    fields += v.table(["Kode", "Akun", "Penggunaan", "Anggaran / target"], rows)
    return ui.form(
        "Revisi anggaran " + period,
        "Revisi immutable; hanya owner perusahaan aktif. Kebijakan blok diperiksa dalam transaksi ledger yang sama.",
        csrf,
        "/budgets/revise",
        fields,
        data,
        "/budgets?" + urlencode({"period": period}),
        "Simpan revisi anggaran",
        error,
        focus_error=True,
        form_class="panel editor budget-editor",
    )


def progress_decimal(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path.startswith("/budgets/history"):
        business_policy._no_tenant(values)
        return budget_history_ui.dispatch(conn, path, params, actor, method)
    if path not in {"/budgets", "/budgets/revise"}:
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    period = str(values.get("period") or params.get("period") or date.today().strftime("%Y-%m"))
    budgets.period_dates(period)
    if path == "/budgets/revise":
        require_role(actor, "admin")
        if method == "GET":
            data, previous = ui._intent(
                conn, path, {**params, "period": period}, actor, "/budgets?period=" + period
            )
            return previous or _editor(conn, csrf, data, period)
        lines = [
            {"account_id": str(key)[7:], "amount": value}
            for key, value in values.items()
            if str(key).startswith("budget_") and str(value).strip()
        ]
        try:
            budgets.save_budget(
                conn,
                actor,
                {
                    "period": period,
                    "expected_revision": values.get("expected_revision"),
                    "mode": values.get("mode"),
                    "reason": values.get("reason"),
                    "lines": lines,
                },
                str(values.get("key", "")),
            )
            return ui.UIResult(redirect="/budgets?period=" + period)
        except ac.ValidationError as exc:
            return _editor(conn, csrf, values, period, str(exc))
    if method != "GET":
        raise LookupError()
    revision = None
    if params.get("revision"):
        try:
            revision = int(params["revision"])
            if revision < 1:
                raise ValueError()
        except ValueError:
            raise ac.ValidationError("Revisi anggaran harus bilangan positif.") from None
    report = budgets.report(conn, period, revision)
    if revision and not report["version"]:
        raise ac.ValidationError("Revisi anggaran tidak ditemukan pada perusahaan/periode ini.")
    if params.get("format") == "csv":
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "budget",
                {"period": period, "revision": revision},
                (
                    {
                        **row,
                        "csv_format": CSV_FORMAT,
                        "period": report["period"],
                        "revision": report["version"]["revision"],
                        "commitment_cutoff": report["end"],
                        "order_status_basis": STATUS_BASIS,
                    }
                    for row in report["lines"]
                ),
                [
                    ("csv_format", "Format"),
                    ("period", "Periode"),
                    ("revision", "Revisi rencana"),
                    ("commitment_cutoff", "Batas realisasi invoice"),
                    ("order_status_basis", "Basis status PO/pengiriman"),
                    ("code", "Kode"),
                    ("name", "Akun"),
                    ("kind", "Jenis"),
                    ("amount_minor", "Anggaran minor IDR"),
                    ("actual_minor", "Aktual minor IDR"),
                    ("commitment_minor", "Komitmen periode minor IDR"),
                    ("remaining_minor", "Sisa minor IDR"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="anggaran-' + period + '-v2.csv"')],
        )
    action = (
        v.link("/budgets/revise?period=" + period, "+ Rencana / revisi anggaran", "button primary")
        if actor["role"] == "owner" and ui.can_write("/budgets/revise?period=" + period)
        else ""
    )
    html = v.page_heading("ANGGARAN / TAMBAHAN LAJUR", "Anggaran dan realisasi", WARNING, action)
    html += (
        '<form class="report-filters" method="get">'
        + ui.entry("Periode", "period", {"period": period}, type_="month")
        + '<button class="button secondary">Tampilkan periode</button></form>'
    )
    html += (
        '<p class="alert info" role="note">Tanggal PO: '
        + v.h(report["start"])
        + " sampai "
        + v.h(report["end"])
        + ". Batas realisasi invoice: "
        + v.h(report["end"])
        + "; status PO/pengiriman saat laporan dibaca. Invoice sesudah batas ini belum mengurangi komitmen periode tersebut. Pembatalan PO/pengiriman yang diketahui kemudian dapat mengubah laporan ini. Gunakan histori tersimpan untuk kondisi yang benar-benar pernah dicatat.</p>"
    )
    html += v.link(
        "/budgets?" + urlencode({"period": period, "revision": revision or "", "format": "csv"}),
        "Ekspor semua akun anggaran CSV",
        "button secondary",
    )
    html += v.link(
        "/budgets/history?" + urlencode({"period": period}),
        "Histori komitmen dan realisasi tersimpan",
        "button secondary",
    )
    if report["version"]:
        html += (
            '<section class="panel editor"><p>Revisi '
            + str(report["version"]["revision"])
            + " · kebijakan "
            + v.h(report["version"]["mode"])
            + " · "
            + v.h(report["version"]["reason"])
            + "</p><p>Memilih revisi lama membandingkan rencana lama dengan jurnal periode dan komitmen berbatas tanggal yang sama, memakai status PO/pengiriman saat laporan dibaca; bukan snapshot laporan pada saat revisi diterbitkan.</p></section>"
        )
    else:
        html += '<div class="empty-state" role="status"><h2>Belum ada anggaran periode ini</h2><p>Tidak ada batas anggaran otomatis sampai owner menyimpan rencana. Seluruh jurnal tetap tersedia pada laporan pembukuan.</p></div>'
    html += ui.panel(
        "Perbandingan per akun",
        [
            "Akun",
            "Jenis",
            "Anggaran / target",
            "Aktual jurnal",
            "Komitmen periode",
            "Aktual + komitmen",
            "Sisa / selisih target",
            "Status",
        ],
        [
            [
                v.h(row["code"] + " · " + row["name"]),
                v.h(row["kind"]),
                *[
                    ac.amount_display(row[field])
                    for field in (
                        "amount_minor",
                        "actual_minor",
                        "commitment_minor",
                        "used_minor",
                        "remaining_minor",
                    )
                ],
                "Melebihi batas"
                if row["over_budget"]
                else "Target pendapatan"
                if row["kind"] == "revenue"
                else "Dalam batas",
            ]
            for row in report["lines"]
        ],
    )
    page = history.page_records(conn, "budget_versions", {**params, "period": period})
    html += ui.panel(
        "Histori revisi immutable",
        ["Revisi", "Dibuat", "Mode", "Alasan"],
        [
            [
                v.link(
                    "/budgets?" + urlencode({"period": period, "revision": row["revision"]}),
                    str(row["revision"]),
                ),
                v.h(row["created_at"]),
                v.h(row["mode"]),
                v.h(row["reason"]),
            ]
            for row in page.items
        ],
    )
    html += history.pager("/budgets", {**params, "period": period}, page)
    return ui.UIResult("Anggaran dan realisasi", html, "Anggaran")
