"""Company-authorized offline synthetic expense staging, preview and commit."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from . import accounting as ac
from . import expense_imports as domain
from . import history, local_files
from . import operations_ui as ui
from . import views as v
from .db import transaction
from .security import AccessDenied

ROOT = "/expense-imports"
NOTICE = "Hanya CSV Lajur sintetis untuk transaksi BARU. Bukan template Kledo, bukan replay histori atau migrasi bisnis. Staging/preview tidak memposting. Commit satu batch atomik dan mengikuti approval, locks serta anggaran. Pertahankan namespace dan Source ID untuk mencegah duplikasi."


def _form(csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    fields = (
        "<p>"
        + v.h(NOTICE)
        + "</p><p>"
        + v.link(ROOT + "/template.csv", "Unduh template & contoh CSV sintetis")
        + '</p><div class="form-grid">'
    )
    fields += ui.entry(
        "Namespace sumber (tetap untuk sumber yang sama)", "source_namespace", data, "synthetic-demo"
    )
    fields += '<label>Berkas CSV UTF-8 (maksimal 1 MiB)<input type="file" name="import_file" accept=".csv,text/csv"></label></div>'
    fields += ui.area("Atau tempel CSV (pilih salah satu, bukan keduanya)", "content", data, required=False)
    fields += (
        '<label class="checkbox-row"><input type="checkbox" name="synthetic_only" value="1" required '
        + ("checked" if data.get("synthetic_only") in (True, "1", "true") else "")
        + '>File ini hanya data sintetis untuk transaksi baru, bukan histori Kledo.</label><p class="muted">Maksimal 100 dokumen, 500 baris, 50 baris per dokumen. Source ID baris wajib unik dalam dokumennya. Setiap kode harus tersedia di perusahaan aktif; importer tidak membuat master atau mengaktifkan provider.</p>'
    )
    return ui.form(
        "Impor Biaya sintetis",
        NOTICE,
        csrf,
        ROOT + "/new",
        fields,
        data,
        ROOT,
        "Simpan staging & lihat preview",
        error,
        multipart=True,
    )


def _list(conn: sqlite3.Connection, actor: sqlite3.Row, params: dict[str, str]) -> ui.UIResult:
    criteria, values = history._criteria(
        params, "b.source_namespace||' '||b.content_sha256", "SUBSTR(b.created_at,1,10)"
    )
    query = (
        "SELECT b.id,b.source_namespace,b.content_sha256,b.document_count,b.line_count,b.created_at,c.batch_id committed FROM expense_import_batches b LEFT JOIN expense_import_commits c ON c.batch_id=b.id WHERE "  # noqa: S608 — fixed predicate builder; bound filter values.
        + criteria
    )
    with transaction(conn):
        page = history.collect_page(
            history.iter_sql(conn, query, values, "b.created_at DESC,b.id DESC"), params
        )
    html = v.page_heading(
        "BIAYA / IMPOR SINTETIS",
        "Batch impor Biaya",
        NOTICE,
        ui.action_link(ROOT + "/new", "+ Staging baru", actor),
    )
    html += v.link("/documents?kind=expense", "← Daftar Biaya", "button secondary") + history.filters(
        ROOT, params
    )
    html += ui.panel(
        "Histori staging",
        ["Batch", "Namespace", "Dokumen / baris", "Status", "Dibuat UTC"],
        [
            [
                v.link(ROOT + "/" + row["id"], row["id"][:12]),
                v.h(row["source_namespace"]),
                str(row["document_count"]) + " / " + str(row["line_count"]),
                v.badge("Terposting" if row["committed"] else "Staging · belum memposting"),
                v.h(row["created_at"]),
            ]
            for row in page.items
        ],
    )
    return ui.UIResult("Impor Biaya", html + history.pager(ROOT, params, page), "Biaya")


def _detail(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, identity: str, error: str = ""
) -> ui.UIResult:
    item = domain.get(conn, identity)
    can_commit = actor["role"] != "viewer" and ui.can_write(ROOT + "/" + identity + "/commit")
    rows: list[dict[str, Any]] = []
    token = ""
    if item["commit"]:
        rows = domain.results(conn, identity)
    elif can_commit:
        try:
            preview = domain.preview(conn, actor, identity)
            rows, token = preview["rows"], preview["state_hash"]
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            error = error or (
                str(exc) if isinstance(exc, ac.ValidationError) else "Relasi staging tidak valid."
            )
    html = v.page_heading(
        "BIAYA / IMPOR SINTETIS",
        item["source_namespace"],
        NOTICE,
        v.link(ROOT, "← Histori staging", "button secondary"),
    ) + ui.notice(error)
    html += (
        '<section class="panel editor"><dl><dt>Batch</dt><dd>'
        + v.h(item["id"])
        + "</dd><dt>Format</dt><dd>"
        + v.h(item["format"])
        + '</dd><dt>SHA256 CSV asli UTF-8</dt><dd class="mono">'
        + v.h(item["content_sha256"])
        + "</dd><dt>Dokumen / baris</dt><dd>"
        + str(item["document_count"])
        + " / "
        + str(item["line_count"])
        + "</dd><dt>Status</dt><dd>"
        + (
            "Terposting · sumber/jurnal tidak diubah ulang"
            if item["commit"]
            else "Staging · belum memposting"
        )
        + "</dd></dl></section>"
    )
    if rows:
        html += ui.panel(
            "Hasil posting" if item["commit"] else "Preview · nomor rencana belum diposting",
            [
                "Source ID",
                "Dokumen",
                "Baris",
                "Dasar",
                "Pajak",
                "Pemotongan",
                "Kepada penerima",
                "Tanggal / jatuh tempo",
                "Status",
            ],
            [
                [
                    v.h(row["source_id"]),
                    v.link("/documents/" + row["document_id"], row["number"])
                    if row["document_id"]
                    else v.h(row["number"]),
                    str(row["line_count"]),
                    *[
                        ac.amount_display(row[key])
                        for key in ["net_minor", "tax_minor", "withholding_minor", "total_minor"]
                    ],
                    v.h(row["date"] + " / " + (row["due_date"] or "—")),
                    v.h(
                        ("Sumber batch lain · " if row["reused"] else "Dibuat pada batch ini · ")
                        + ("Dibatalkan" if row["status"] == "void" else "Terposting")
                    )
                    if row["document_id"]
                    else "Rencana · belum diposting",
                ]
                for row in rows
            ],
        )
    if can_commit and token and not item["commit"]:
        html += ui.form(
            "Konfirmasi posting batch",
            "Periksa seluruh preview. Source ID yang pernah diposting dengan isi sama akan digunakan kembali; isi berbeda ditolak. Source yang telah dibalik tidak dihidupkan ulang.",
            csrf,
            ROOT + "/" + identity + "/commit",
            '<input type="hidden" name="expected_state_hash" value="' + v.h(token) + '">',
            {},
            ROOT,
            "Posting seluruh batch atomik",
        ).content
    elif not item["commit"] and not can_commit:
        html += '<p class="alert info">Mode baca saja. Preview finansial/commit memerlukan izin menulis Biaya dan Staging.</p>'
    html += (
        '<details class="panel editor"><summary>CSV asli tersimpan (immutable)</summary><textarea rows="12" readonly aria-label="CSV asli tersimpan">'
        + v.h(item["raw_csv"])
        + "</textarea><p>Staging tidak diedit atau dihapus. Untuk koreksi unggah batch baru. Biaya terposting dikoreksi melalui pembalik dan Source ID pengganti, tanpa menimpa sejarah.</p></details>"
    )
    return ui.UIResult(
        "Batch impor Biaya", html, "Biaya", status="422 Unprocessable Content" if error else "200 OK"
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if not path.startswith(ROOT):
        return None
    if path == ROOT + "/template.csv" and method == "GET":
        return ui.UIResult(
            body=domain.template(conn).encode("utf-8-sig"),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-synthetic-expenses-v1.csv"')],
        )
    if path == ROOT and method == "GET":
        return _list(conn, actor, params)
    if path == ROOT + "/new":
        if not ui.can_write(path):
            raise AccessDenied("Izin menulis Biaya dan Staging diperlukan.")
        if method == "GET":
            data, previous = ui._intent(conn, path, params, actor, ROOT + "/{id}")
            return previous or _form(csrf, data)
        if method == "POST":
            data = ui._clean(values)
            try:
                uploaded = values.get("_files", [])
                if uploaded:
                    if len(uploaded) != 1 or uploaded[0]["name"] != "import_file" or data.get("content"):
                        raise ac.ValidationError("Pilih satu berkas CSV atau tempel teks, bukan keduanya.")
                    filename = local_files._filename(uploaded[0]["filename"])
                    if (
                        not filename.lower().endswith(".csv")
                        or len(uploaded[0]["content"]) > domain.MAX_BYTES
                    ):
                        raise ac.ValidationError("Berkas harus CSV UTF-8 maksimal 1 MiB.")
                    try:
                        data["content"] = uploaded[0]["content"].decode("utf-8")
                    except UnicodeError:
                        raise ac.ValidationError("Berkas harus UTF-8 valid.") from None
                identity = domain.stage(conn, actor, data, str(values.get("key") or ""))
                return ui.UIResult(redirect=ROOT + "/" + identity)
            except (ac.ValidationError, sqlite3.IntegrityError) as exc:
                return _form(
                    csrf,
                    {**data, "key": values.get("key")},
                    str(exc) if isinstance(exc, ac.ValidationError) else "Relasi staging tidak valid.",
                )
    match = re.fullmatch(ROOT + r"/([^/]+)(/commit)?", path)
    if match and method == "GET" and not match[2]:
        return _detail(conn, actor, csrf, match[1])
    if match and method == "POST" and match[2]:
        try:
            domain.commit(
                conn,
                actor,
                {"batch_id": match[1], "expected_state_hash": str(values.get("expected_state_hash") or "")},
                str(values.get("key") or ""),
            )
            return ui.UIResult(redirect=ROOT + "/" + match[1])
        except (ac.ValidationError, sqlite3.IntegrityError) as exc:
            return _detail(
                conn,
                actor,
                csrf,
                match[1],
                str(exc)
                if isinstance(exc, ac.ValidationError)
                else "Posting batch gagal; seluruh perubahan dirollback.",
            )
    return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
