"""Asset registration facts separated from current schedule state; read-only."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from . import views as v


def render(conn: sqlite3.Connection, item: dict[str, Any]) -> str:
    registration = conn.execute("SELECT useful_life_months FROM assets WHERE id=?", (item["id"],)).fetchone()
    original = [
        ("Biaya perolehan asli", ac.amount_display(item["original_cost_minor"])),
        ("Tanggal perolehan asli", item["acquisition_date"]),
        ("Metode pendaftaran", item["method_label"]),
        (
            "Masa manfaat pendaftaran (bulan)",
            str(registration["useful_life_months"]) if registration else "Tidak tersimpan",
        ),
        ("Mulai penyusutan pendaftaran", item["start_month"]),
        ("Akumulasi sebelum pendaftaran", ac.amount_display(item["prior_accumulated_minor"])),
        ("Akumulasi awal sampai bulan", item["prior_through_month"] or "Tidak tercatat"),
    ]
    body = _panel("Dasar pendaftaran yang tetap", original)
    body += '<p class="muted">Dasar pendaftaran tidak ditulis ulang oleh upgrade, koreksi atau pemulihan. Masa manfaat pendaftaran berasal dari registrasi asli; masa manfaat di bawah adalah konfigurasi saat ini.</p>'
    body += _panel(
        "Jadwal dan status saat ini",
        [
            ("Status", item["status"]),
            ("Masa manfaat kini (bulan)", str(item["life_months"])),
            ("Masa manfaat terpakai (bulan)", str(item["posted_months"])),
            ("Sisa masa manfaat (bulan)", str(item["remaining_months"])),
            ("Periode penyusutan berikutnya", item["next_month"] or "Selesai / tidak berlaku"),
            ("Tanggal peristiwa terakhir", item["last_event_date"]),
        ],
    )
    body += '<p class="muted">Masa manfaat terpakai dapat mencakup periode sebelum pendaftaran; bukan jumlah jurnal penyusutan. Jadwal ini bukan rekonstruksi keadaan pada tanggal historis.</p>'
    mapping = []
    names_allowed = v.can_read("/accounts")
    for key, label in (
        ("asset_account_id", "Akun aset"),
        ("accumulated_account_id", "Akun akumulasi penyusutan"),
        ("expense_account_id", "Akun beban penyusutan"),
    ):
        identity = item[key]
        display = str(identity)
        if names_allowed:
            account = conn.execute("SELECT code,name FROM accounts WHERE id=?", (identity,)).fetchone()
            if account:
                display = account["code"] + " · " + account["name"] + " · ID " + str(identity)
        mapping.append((label, display))
    body += _panel("Pemetaan akun pendaftaran", mapping)
    body += (
        '<p class="muted">ID pemetaan tetap. Kode dan nama akun yang ditampilkan adalah nilai saat ini, bukan snapshot nama historis. Saldo akun tidak ditampilkan.</p>'
        if names_allowed
        else '<p class="muted">ID pemetaan tetap. Kode dan nama akun memerlukan izin baca akun; saldo akun tidak ditampilkan.</p>'
    )
    return body


def _panel(title: str, values: list[tuple[str, str]]) -> str:
    return (
        '<section class="panel editor"><h2>'
        + v.h(title)
        + "</h2><dl>"
        + "".join("<dt>" + v.h(label) + "</dt><dd>" + v.h(value) + "</dd>" for label, value in values)
        + "</dl></section>"
    )
