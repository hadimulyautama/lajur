"""Read-only correction evidence; never reconstruct missing historical balances."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import operations_ui as ui
from . import views as v


def detail(conn: sqlite3.Connection, asset_id: str, correction_id: str) -> ui.UIResult:
    row = conn.execute(
        """SELECT c.*,u.name author_name,d.number document_number
        FROM asset_corrections c
        LEFT JOIN users u ON u.id=c.created_by
        LEFT JOIN documents d ON d.id=c.document_id
        WHERE c.id=? AND c.asset_id=?""",
        (correction_id, asset_id),
    ).fetchone()
    if row is None:
        raise ac.ValidationError("Koreksi aset tidak ditemukan.")
    try:
        before = json.loads(row["before_json"])
        change = json.loads(row["after_json"])
    except (json.JSONDecodeError, TypeError) as exc:
        raise ac.ValidationError("Format bukti koreksi tidak tersedia untuk ditampilkan.") from exc
    if not isinstance(before, dict) or not isinstance(change, dict):
        raise ac.ValidationError("Format bukti koreksi tidak tersedia untuk ditampilkan.")
    body = v.page_heading(
        "ASET / BUKTI KOREKSI",
        "Koreksi biaya" if row["kind"] == "cost_correction" else "Pemulihan pelepasan",
        "ID koreksi " + row["id"],
        v.link("/assets/" + asset_id, "Kembali ke riwayat aset", "button secondary"),
    )
    body += '<p class="alert" role="note">Snapshot sebelum dan perubahan di bawah berasal dari catatan koreksi tersimpan. Snapshot saldo sesudah tidak disimpan lengkap; halaman ini tidak menghitung ulang histori atau menggantinya dengan saldo saat ini.</p>'
    fields = [
        ("Tanggal efektif", row["effective_date"]),
        ("Dicatat pada (UTC)", row["created_at"]),
        ("Pelaksana (nama pengguna saat ini)", row["author_name"] or "Nama tidak tersedia"),
        ("ID pelaksana tersimpan", row["created_by"]),
        ("Alasan tersimpan", row["reason"]),
        ("Perubahan nominal tercatat", ac.amount_display(row["amount_minor"])),
    ]
    body += _fields("Fakta koreksi", fields)
    before_fields = []
    for key, label in (
        ("name", "Nama aset saat koreksi"),
        ("status", "Status sebelum"),
        ("cost_minor", "Biaya sebelum"),
        ("accumulated_minor", "Akumulasi sebelum"),
        ("book_value_minor", "Nilai buku sebelum"),
        ("residual_minor", "Nilai residu sebelum"),
        ("life_months", "Masa manfaat (bulan) sebelum"),
        ("posted_months", "Periode terpakai sebelum"),
        ("next_month", "Periode berikutnya sebelum"),
    ):
        value = before.get(key)
        if key.endswith("_minor"):
            display = ac.amount_display(value) if type(value) is int else "Tidak tersimpan"
        elif key == "next_month" and key in before and value is None:
            display = "Tidak ada periode berikutnya"
        else:
            display = (
                str(value)
                if isinstance(value, (str, int)) and not isinstance(value, bool)
                else "Tidak tersimpan"
            )
        before_fields.append((label, display))
    body += _fields("Snapshot sebelum koreksi", before_fields)
    schedule = change.get("schedule")
    if isinstance(schedule, dict):
        fields = []
        for key, label in (
            ("policy", "Kebijakan jadwal tercatat"),
            ("next_month", "Periode berikutnya tercatat"),
            ("consumed_life_months", "Masa manfaat terpakai tercatat"),
            ("remaining_months", "Sisa masa manfaat tercatat"),
            ("monthly_minor", "Nominal bulanan tercatat"),
            ("depreciable_minor", "Dasar penyusutan tercatat"),
        ):
            value = schedule.get(key)
            if key.endswith("_minor"):
                display = ac.amount_display(value) if type(value) is int else "Tidak tersimpan"
            elif key == "next_month" and key in schedule and value is None:
                display = "Tidak ada periode berikutnya"
            else:
                display = (
                    str(value)
                    if isinstance(value, (str, int)) and not isinstance(value, bool)
                    else "Tidak tersimpan"
                )
            fields.append((label, display))
        body += _fields("Perubahan jadwal yang disimpan", fields)
    else:
        body += "<p>Rincian perubahan jadwal tidak tersimpan pada koreksi ini.</p>"
    document_id = row["document_id"]
    if document_id and v.can_read("/documents/" + document_id):
        body += v.link(
            "/documents/" + document_id,
            "Jurnal koreksi " + (row["document_number"] or document_id),
            "button secondary",
        )
    elif document_id:
        body += "<p>Jurnal koreksi tercatat. Izin baca jurnal diperlukan untuk membukanya.</p>"
    return ui.UIResult("Bukti koreksi aset", body, "Aset tetap")


def _fields(title: str, values: list[tuple[str, Any]]) -> str:
    return (
        '<section class="panel editor"><h2>'
        + v.h(title)
        + "</h2><dl>"
        + "".join("<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>" for label, value in values)
        + "</dl></section>"
    )
