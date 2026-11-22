"""Explicit immutable stock correction forms; wrapper supplies company auth/CSRF."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import inventory_corrections as domain
from . import inventory_metadata, inventory_metadata_ui
from . import operations_ui as ui
from . import views as v
from .security import AccessDenied, require_role


def _form(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    csrf: str,
    operation_id: str,
    values: dict[str, Any],
    error: str = "",
) -> ui.UIResult:
    require_role(actor)
    options = domain.correction_options(conn, operation_id)
    if options["existing_id"]:
        return ui.UIResult(redirect="/inventory/corrections/" + options["existing_id"])
    if not options["can_compensate"]:
        raise ac.ValidationError("Operasi sudah dibalik; koreksi hanya melalui operasi pengganti yang aktif.")
    movement, current, original = options["movement"], options["current"], options["original"]
    choices = [("compensate", "Koreksi baru pada periode terbuka — sejarah tidak dihitung ulang")]
    if options["can_replace_or_void"]:
        choices = [
            ("replace", "Ganti operasi terakhir — pembalik persis + penyesuaian pengganti"),
            ("void", "Batalkan operasi terakhir — pembalik persis, tanpa hapus histori"),
            *choices,
        ]
    data = {
        "mode": choices[0][0],
        "date": max(date.today().isoformat(), current["last_effective_date"] or original["effective_date"]),
        "direction": movement["direction"],
        "quantity": ui.dec(movement["quantity_milli"], 1000),
        "value": ui.dec(movement["value_minor"]),
        "offset_account_id": options["offset_account_id"] or "",
        **inventory_metadata.correction_values(conn, operation_id, values),
        **values,
    }
    fields = '<section class="alert info" role="note"><strong>Riwayat asli tetap tersimpan.</strong><p>Penggantian/pembatalan hanya untuk operasi terakhir pada periode sumber terbuka. Koreksi baru adalah mutasi tambahan dengan tanggal terbuka, bukan perubahan saldo akhir atau perhitungan ulang Averaging/HPP lama. Nilai keluar mengikuti rata-rata saldo kini; nilai masuk wajib diisi sebagai nilai mutasi baru.</p></section>'
    if options["reasons"]:
        fields += '<p class="alert" role="note">' + v.h(" ".join(options["reasons"])) + "</p>"
    fields += ui.panel(
        "Sumber dan saldo kini",
        ["Produk / gudang", "Sumber", "Saldo qty kini", "Saldo nilai kini"],
        [
            [
                v.h(movement["name"] + " / " + movement["warehouse"]),
                v.h(original["effective_date"] + " · " + original["description"]),
                ui.quantity(current["quantity_milli"]),
                ac.amount_display(current["value_minor"]),
            ]
        ],
    )
    protected = ac.subledger_control_accounts(conn)
    fields += '<div class="form-grid">' + ui.choose("Cara koreksi", "mode", choices, data)
    fields += ui.entry("Tanggal efektif koreksi", "date", data, type_="date")
    fields += ui.entry("Alasan koreksi (wajib)", "reason", data)
    fields += ui.choose(
        "Arah mutasi baru (pengganti harus sama arah sumber)",
        "direction",
        [("in", "Masuk"), ("out", "Keluar")],
        data,
    )
    fields += ui.entry(
        "Kuantitas mutasi pengganti / koreksi baru (bukan saldo akhir)",
        "quantity",
        data,
        type_="number",
        extra='min="0.001" step="0.001"',
    )
    fields += ui.entry(
        "Nilai total mutasi masuk IDR (keluar dihitung server)",
        "value",
        data,
        type_="number",
        required=False,
        extra='min="0.01" step="0.01"',
    )
    fields += ui.choose(
        "Akun lawan penyesuaian",
        "offset_account_id",
        [(identity, label) for identity, label in v.account_options(conn) if identity not in protected],
        data,
        required=False,
    )
    fields += ui.entry("Keterangan baru (opsional)", "description", data, required=False) + "</div>"
    fields += inventory_metadata_ui.fields(conn, data)
    fields += f'<input type="hidden" name="expected_quantity_milli" value="{v.h(values.get("expected_quantity_milli", current["quantity_milli"]))}"><input type="hidden" name="expected_value_minor" value="{v.h(values.get("expected_value_minor", current["value_minor"]))}">'
    fields += "<p>Pembatalan mengabaikan isian mutasi baru. Saldo berubah sejak form dibuka akan ditolak; muat ulang form agar tidak menimpa peristiwa pengguna lain.</p>"
    return ui.form(
        "Koreksi penyesuaian stok",
        "Jurnal asli, snapshot sumber, waktu efektif dan waktu pencatatan tetap dapat ditelusuri.",
        csrf,
        "/inventory/corrections/" + operation_id + "/new",
        fields,
        data,
        "/inventory/operations/" + operation_id,
        "Simpan koreksi dengan histori",
        error,
    )


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path != "/inventory/corrections" and not path.startswith("/inventory/corrections/"):
        return None
    if not user or not user["active"] or user["role"] not in {"owner", "accountant", "viewer"}:
        raise AccessDenied("Keanggotaan perusahaan aktif diperlukan.")
    if path == "/inventory/corrections" and method == "GET":
        rows = []
        for source in conn.execute(
            "SELECT id FROM inventory_operations WHERE kind='adjustment' AND state='posted' AND NOT EXISTS(SELECT 1 FROM inventory_adjustment_batch_lines bl WHERE bl.operation_id=inventory_operations.id) ORDER BY effective_date DESC,created_at DESC,id"
        ):
            options = domain.correction_options(conn, source[0])
            original, movement = options["original"], options["movement"]
            action = (
                v.link("/inventory/corrections/" + options["existing_id"], "Lihat koreksi")
                if options["existing_id"]
                else (
                    v.link("/inventory/corrections/" + original["id"] + "/new", "Koreksi dengan histori")
                    if user["role"] != "viewer" and options["can_compensate"]
                    else "Baca saja / telah dibalik"
                )
            )
            rows.append(
                [
                    v.link("/inventory/operations/" + original["id"], original["effective_date"]),
                    v.h(movement["name"] + " / " + movement["warehouse"]),
                    v.h(original["description"]),
                    action,
                ]
            )
        return ui.UIResult(
            "Koreksi stok",
            v.page_heading(
                "INVENTORI / HISTORI",
                "Koreksi stok",
                "Ubah/Hapus diwujudkan sebagai peristiwa koreksi; tidak ada penghapusan jurnal/mutasi asli.",
            )
            + ui.panel(
                "Penyesuaian stok sumber", ["Tanggal", "Produk / gudang", "Keterangan", "Tindakan"], rows
            ),
            "Inventori",
        )
    form = re.fullmatch(r"/inventory/corrections/([^/]+)/new", path)
    if form:
        if method == "GET":
            data, replay = ui._intent(conn, path, params, user, "/inventory/corrections/{id}")
            return replay or _form(conn, user, csrf, form[1], data)
        if method != "POST":
            return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
        data = inventory_metadata_ui.from_form(ui._clean(values)) | {"operation_id": form[1]}
        try:
            result = domain.correct_adjustment(conn, user, data, str(values.get("key", "")))
        except ac.ValidationError as error:
            page = _form(conn, user, csrf, form[1], values, str(error))
            page.status = "422 Unprocessable Entity"
            return page
        return ui.UIResult(redirect="/inventory/corrections/" + result)
    detail = re.fullmatch(r"/inventory/corrections/([^/]+)", path)
    if detail and method == "GET":
        record = domain.get_correction(conn, detail[1])
        links = [v.link("/inventory/operations/" + record["original_operation_id"], "Operasi asli")]
        for field, label in [
            ("reversal_operation_id", "Pembalik persis"),
            ("replacement_operation_id", "Operasi pengganti / koreksi baru"),
        ]:
            if record[field]:
                links.append(v.link("/inventory/operations/" + record[field], label))
        html = v.page_heading(
            "INVENTORI / JEJAK KOREKSI",
            "Koreksi tercatat",
            record["reason"],
            v.link("/inventory/corrections", "← Daftar koreksi", "button secondary"),
        )
        html += ui.panel(
            "Kebijakan dan waktu",
            ["Mode", "Kebijakan lokal", "Tanggal efektif", "Dicatat UTC"],
            [
                [
                    v.h(record["mode"]),
                    v.h(record["policy"]),
                    v.h(record["effective_date"]),
                    v.h(record["created_at"]),
                ]
            ],
        )
        html += (
            '<section class="panel editor"><h2>Dokumen terhubung</h2><p>'
            + " · ".join(links)
            + "</p><p>Biaya historis dan periode lama tidak dihitung ulang.</p></section>"
        )
        for field, title in [
            ("before_snapshot", "Saldo sebelum"),
            ("after_snapshot", "Saldo setelah"),
            ("original_snapshot", "Snapshot asli immutable"),
        ]:
            html += (
                '<section class="panel editor"><h2>'
                + title
                + "</h2><pre>"
                + v.h(json.dumps(record[field], ensure_ascii=False, indent=2, sort_keys=True))
                + "</pre></section>"
            )
        return ui.UIResult("Detail koreksi stok", html, "Inventori")
    raise LookupError()
