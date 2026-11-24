from __future__ import annotations

import csv
import io
import re
import secrets
import sqlite3
from datetime import date
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import comparative_comparison, export_formats, periods
from . import views as v
from .configuration_ui import UIResult, textarea
from .security import AccessDenied, require_role


def _lines(values: dict[str, Any]) -> list[dict[str, Any]]:
    columns = values.get("_columns", {})
    if columns:
        names = ["account_id", "debit", "credit"]
        arrays = [columns.get("line_" + key, []) for key in names]
        if len({len(x) for x in arrays}) != 1:
            raise ac.ValidationError("Jumlah kolom saldo tidak cocok.")
        return [dict(zip(names, row, strict=True)) for row in zip(*arrays, strict=True)]
    raw = values.get("lines", [])
    if not isinstance(raw, list):
        raise ac.ValidationError("Baris saldo tidak valid.")
    return raw


def _intent(path: str, params: dict[str, str], values: dict[str, Any]) -> str:
    return str(values.get("key") or params.get("intent") or secrets.token_urlsafe(24))


def _line_editor(conn: sqlite3.Connection, lines: list[dict[str, Any]], *, historical: bool = False) -> str:
    options = [
        (x["id"], x["code"] + " · " + x["name"] + (" (arsip)" if not x["active"] else ""))
        for x in conn.execute("SELECT * FROM accounts WHERE active=1 OR ? ORDER BY code", (historical,))
    ]
    result = '<div class="line-editor" data-line-editor><div data-rows>'
    for line in lines or [{}, {}]:
        result += (
            '<div class="line-row">'
            + v.select("Akun", "line_account_id", options, line.get("account_id", ""))
            + v.input_field(
                "Debit IDR", "line_debit", line.get("debit", "0"), "number", 'min="0" step="0.01"'
            )
            + v.input_field(
                "Kredit IDR", "line_credit", line.get("credit", "0"), "number", 'min="0" step="0.01"'
            )
            + '<button class="remove-line" type="button" aria-label="Hapus baris">×</button></div>'
        )
    return (
        result
        + '</div><button class="button secondary" type="button" data-add-line>+ Tambah baris</button></div>'
    )


def _form(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    values: dict[str, Any],
    *,
    form_error: bool = False,
) -> str:
    titles = {
        "/periods/opening": "Saldo pembukaan & konversi",
        "/periods/comparative": "Saldo pembanding non-posting",
        "/periods/close": "Tutup tahun",
        "/periods/reopen": "Buka kembali tahun",
    }
    result = v.page_heading(
        "PERIODE / KONTROL PEMILIK",
        titles[path],
        "Operasi ini hanya berlaku pada perusahaan aktif; histori dan audit tetap dipertahankan.",
    )
    described = ' aria-describedby="period-form-error"' if form_error else ""
    result += (
        f'<form class="panel editor" aria-label="{v.h(titles[path])}"{described} method="post" action="{path}">'
        + v.hidden(csrf, _intent(path, params, values))
        + '<div class="form-grid">'
    )
    if path == "/periods/opening":
        result += (
            v.input_field("Saldo per tanggal", "date", values.get("date", "2022-06-30"), "date")
            + v.input_field(
                "Tanggal konversi (tanggal 1 sesudah saldo)",
                "conversion_date",
                values.get("conversion_date", "2022-07-01"),
                "date",
            )
            + v.input_field(
                "Keterangan",
                "description",
                values.get("description", "Saldo pembukaan sintetis"),
                extra='maxlength="500"',
            )
            + '</div><div class="alert info">Hanya untuk ledger yang belum terisi. Bila ledger historis sudah ada, saldo pembukaan tambahan akan ditolak agar tidak terjadi posting ganda. Tidak ada penyeimbang ekuitas otomatis.</div>'
        )
        result += _line_editor(conn, _lines(values))
        result += '<input type="hidden" name="authority" value="opening_balances">'
    elif path == "/periods/comparative":
        result += (
            v.input_field(
                "Akhir periode pembanding", "period_end", values.get("period_end", "2021-12-31"), "date"
            )
            + v.select(
                "Kelengkapan arsip",
                "complete",
                [("true", "Lengkap dan seimbang"), ("false", "Parsial — kelengkapan belum terbukti")],
                str(values.get("complete", "true")),
            )
            + v.input_field(
                "Keterangan",
                "description",
                values.get("description", "Pembanding sintetis"),
                extra='maxlength="500"',
            )
            + '</div><div class="alert info">Tidak membuat jurnal dan tidak mengubah neraca operasional. Setiap perubahan menjadi snapshot baru; versi sebelumnya tetap ada. Periode dengan pembanding bertaut arsip sumber tidak dapat ditimpa melalui revisi manual.</div>'
        )
        result += _line_editor(conn, _lines(values), historical=True)
    elif path == "/periods/close":
        result += (
            v.input_field(
                "Akhir tahun (31 Desember)",
                "date",
                values.get("date", f"{date.today().year - 1}-12-31"),
                "date",
            )
            + v.select(
                "Akun ekuitas tujuan laba/rugi",
                "retained_account_id",
                v.account_options(conn, "equity"),
                values.get("retained_account_id", ""),
            )
            + v.input_field(
                "Keterangan",
                "description",
                values.get("description", "Tutup tahun sintetis"),
                extra='maxlength="500"',
            )
            + '</div><div class="alert info">Akun tujuan wajib dipilih eksplisit. Saldo pendapatan/beban yang belum ditutup sampai akhir tahun akan dipindahkan melalui jurnal penutup. Tanggal akhir harus masih terbuka, lalu dikunci otomatis setelah posting. Tahun masa depan ditolak.</div>'
        )
    else:
        options = [
            (x["id"], x["period_end"] + " · " + ac.amount_display(x["profit_minor"]))
            for x in periods.list_closings(conn)
            if x["status"] == "closed"
        ]
        result += (
            v.select(
                "Tahun yang ditutup",
                "closing_id",
                options,
                str(values.get("closing_id") or params.get("closing_id", "")),
            )
            + "</div>"
            + textarea("Alasan buka kembali", "reason", values.get("reason", ""), rows=4)
            + '<div class="alert info">Hanya tahun tertutup terakhir yang dapat dibuka. Jurnal penutup dibalik pada tanggal efektif yang sama, dan hanya kunci yang disimpan oleh penutupan tersebut dipulihkan. Bila kunci telah berubah sesudahnya, operasi ditolak. Jurnal asal tidak dihapus.</div>'
        )
    result += (
        '<div class="form-actions">'
        + v.link("/periods", "Batal", "button secondary")
        + '<button class="button danger" type="submit">'
        + {
            "/periods/opening": "Posting saldo pembukaan",
            "/periods/comparative": "Simpan pembanding",
            "/periods/close": "Tutup & kunci tahun",
            "/periods/reopen": "Buka kembali dengan pembalik",
        }[path]
        + "</button></div></form>"
    )
    return result


def _overview(conn: sqlite3.Connection, user: sqlite3.Row, params: dict[str, str]) -> str:
    actions = ""
    if user["role"] == "owner":
        actions = (
            v.link("/periods/opening", "Saldo pembukaan", "button secondary")
            + v.link("/periods/comparative", "+ Pembanding", "button secondary")
            + v.link("/periods/close", "Tutup tahun", "button primary")
        )
    company = conn.execute("SELECT * FROM company WHERE id=1").fetchone()
    result = v.page_heading(
        "AKUNTANSI / PERIODE",
        "Konversi, pembanding & tutup buku",
        "Saldo pembukaan, arsip pembanding, dan penutupan mempunyai otoritas berbeda; tidak diposting dua kali.",
        actions,
    )
    result += (
        '<section class="panel editor"><dl><dt>Tanggal konversi</dt><dd>'
        + v.h(company["conversion_date"] or "Belum ditetapkan")
        + "</dd><dt>Transaksi terkunci sampai</dt><dd>"
        + v.h(company["lock_date"] or "Belum dikunci")
        + "</dd></dl></section>"
    )
    closings = periods.list_closings(conn)
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Riwayat tutup tahun</h2></div>'
        + v.table(
            ["Akhir tahun", "Dipindahkan ke ekuitas", "Jurnal penutup", "Status", "Aksi"],
            [
                [
                    v.h(x["period_end"]),
                    ac.amount_display(x["profit_minor"]),
                    v.link("/documents/" + x["closing_document_id"], x["document_number"])
                    if x["closing_document_id"]
                    else "Tanpa mutasi pendapatan/beban",
                    v.badge(
                        "Tertutup" if x["status"] == "closed" else "Dibuka kembali",
                        "mint" if x["status"] == "closed" else "amber",
                    ),
                    v.link("/periods/reopen?" + urlencode({"closing_id": x["id"]}), "Buka kembali")
                    if x["status"] == "closed" and user["role"] == "owner"
                    else "—",
                ]
                for x in closings
            ],
        )
        + "</section>"
    )
    openings = conn.execute(
        "SELECT p.*,d.number FROM period_openings p JOIN documents d ON d.id=p.document_id ORDER BY p.created_at DESC"
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Saldo pembukaan resmi lokal</h2></div>'
        + v.table(
            ["Saldo per", "Konversi", "Jurnal", "Otoritas"],
            [
                [
                    v.h(x["balance_date"]),
                    v.h(x["conversion_date"]),
                    v.link("/documents/" + x["document_id"], x["number"]),
                    v.h(x["authority"]),
                ]
                for x in openings
            ],
        )
        + "</section>"
    )
    sets = conn.execute(
        "SELECT * FROM period_comparative_sets ORDER BY period_end DESC,revision DESC"
    ).fetchall()
    result += (
        '<section class="panel"><div class="panel-heading"><h2>Versi pembanding (non-posting)</h2></div>'
        + v.table(
            ["Akhir periode", "Versi", "Kelengkapan", "UTC", "Aksi"],
            [
                [
                    v.h(x["period_end"]),
                    v.h(x["revision"]),
                    v.badge(
                        "Lengkap seimbang" if x["complete"] else "Parsial",
                        "mint" if x["complete"] else "amber",
                    ),
                    v.h(x["created_at"]),
                    v.link("/periods?" + urlencode({"snapshot": x["id"]}), "Lihat snapshot"),
                ]
                for x in sets
            ],
        )
        + "</section>"
    )
    if params.get("snapshot"):
        snapshot = conn.execute(
            "SELECT * FROM period_comparative_sets WHERE id=?", (params["snapshot"],)
        ).fetchone()
        if not snapshot:
            raise ac.ValidationError("Snapshot tidak tersedia pada perusahaan ini.")
        lines = conn.execute(
            "SELECT l.*,a.code,a.name FROM period_comparative_lines l JOIN accounts a ON a.id=l.account_id WHERE snapshot_id=? ORDER BY a.code",
            (snapshot["id"],),
        ).fetchall()
        result += (
            '<section class="panel"><div class="panel-heading"><h2>'
            + v.h(snapshot["period_end"])
            + " · versi "
            + v.h(snapshot["revision"])
            + "</h2></div>"
            + '<div class="editor"><p>'
            + v.h("Lengkap dan seimbang" if snapshot["complete"] else "Parsial: kelengkapan belum terbukti")
            + " · Non-posting. Tidak mengubah ledger.</p><p>"
            + v.h(snapshot["description"])
            + "</p><p>Kode dan nama akun adalah metadata saat ini; ID akun dan saldo berasal dari revisi tersimpan.</p>"
            + v.link(
                "/periods?" + urlencode({"snapshot": snapshot["id"], "export": "csv"}),
                "Unduh CSV revisi ini",
                "button secondary",
            )
            + v.link(
                "/periods?" + urlencode({"snapshot": snapshot["id"], "compare": "previous"}),
                "Bandingkan dengan versi sebelumnya",
                "button secondary",
            )
            + "</div>"
            + v.table(
                ["Kode", "Akun", "Debit", "Kredit"],
                [
                    [
                        v.h(x["code"]),
                        v.h(x["name"]),
                        ac.amount_display(x["debit_minor"]),
                        ac.amount_display(x["credit_minor"]),
                    ]
                    for x in lines
                ],
            )
            + "</section>"
        )
    return result


def _comparative_csv(conn: sqlite3.Connection, snapshot_id: str) -> UIResult:
    snapshot = conn.execute("SELECT * FROM period_comparative_sets WHERE id=?", (snapshot_id,)).fetchone()
    if not snapshot:
        raise ac.ValidationError("Snapshot tidak tersedia pada perusahaan ini.")
    lines = conn.execute(
        "SELECT l.*,a.code,a.name FROM period_comparative_lines l "
        "JOIN accounts a ON a.id=l.account_id WHERE snapshot_id=? ORDER BY a.code,a.id",
        (snapshot_id,),
    ).fetchall()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "snapshot_id",
            "period_end",
            "revision",
            "completeness",
            "posting",
            "created_at_utc",
            "created_by_id",
            "description",
            "account_id",
            "current_account_code",
            "current_account_name",
            "debit_idr",
            "credit_idr",
        ]
    )

    def cell(value: Any) -> str:
        raw = str(value)
        return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw

    for line in lines:
        writer.writerow(
            [
                cell(value)
                for value in [
                    snapshot["id"],
                    snapshot["period_end"],
                    snapshot["revision"],
                    "complete_balanced" if snapshot["complete"] else "partial_unverified",
                    "false",
                    snapshot["created_at"],
                    snapshot["actor_id"],
                    snapshot["description"],
                    line["account_id"],
                    line["code"],
                    line["name"],
                    export_formats.exact_decimal(line["debit_minor"], 100),
                    export_formats.exact_decimal(line["credit_minor"], 100),
                ]
            ]
        )
    return UIResult(
        body=output.getvalue().encode("utf-8-sig"),
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", 'attachment; filename="lajur-comparative-snapshot.csv"')],
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> UIResult | None:
    if path != "/periods" and path not in {
        "/periods/opening",
        "/periods/comparative",
        "/periods/close",
        "/periods/reopen",
    }:
        return None
    result = UIResult(title="Periode akuntansi", current="Bagan akun")
    try:
        if path == "/periods" and method == "GET":
            if not v.can_read("/periods"):
                raise AccessDenied("Tidak memiliki izin membaca periode.")
            if params.get("compare") == "previous":
                result.content = comparative_comparison.render(conn, params.get("snapshot", ""))
                return result
            if params.get("export") == "csv":
                return _comparative_csv(conn, params.get("snapshot", ""))
            result.content = _overview(conn, user, params)
            return result
        require_role(user, "admin")
        if method == "GET":
            if not params.get("intent"):
                return UIResult(
                    redirect=path + "?" + urlencode({**params, "intent": secrets.token_urlsafe(24)})
                )
            if not re.fullmatch(r"[a-zA-Z0-9_-]{16,100}", params["intent"]):
                raise ac.ValidationError("Identitas form tidak valid.")
            previous = conn.execute(
                "SELECT 1 FROM idempotency_keys WHERE key=? AND actor_id=? AND action LIKE 'period.%'",
                (params["intent"], user["id"]),
            ).fetchone()
            if previous:
                return UIResult(redirect="/periods?saved=1")
            result.content = _form(conn, path, params, user, csrf, values)
            return result
        data = {
            k: value for k, value in values.items() if k not in {"csrf", "key", "_columns", "_files", "lines"}
        }
        if path in {"/periods/opening", "/periods/comparative"}:
            data["line_balances" if path == "/periods/opening" else "lines"] = _lines(values)
        handlers = {
            "/periods/opening": periods.opening_balances,
            "/periods/comparative": periods.save_comparatives,
            "/periods/close": periods.close_period,
            "/periods/reopen": periods.reopen_period,
        }
        handlers[path](conn, user, data, str(values.get("key", "")))
        return UIResult(redirect="/periods?saved=1")
    except AccessDenied:
        raise
    except (ac.ValidationError, sqlite3.IntegrityError) as error:
        result.status = "422 Unprocessable Content"
        message = (
            str(error)
            if isinstance(error, ac.ValidationError)
            else "Referensi tidak valid atau periode sudah diproses."
        )
        try:
            content = (
                _form(conn, path, params, user, csrf, values, form_error=True)
                if path != "/periods"
                else _overview(conn, user, {})
            )
        except (ac.ValidationError, KeyError, ValueError):
            content = v.page_heading("VALIDASI", "Periksa pilihan periode", message)
        result.content = (
            '<div class="alert error" role="alert" id="period-form-error" tabindex="-1" autofocus>'
            + v.h(message)
            + "</div>"
            + content
        )
        return result
