from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import asset_corrections, fixed_assets
from . import operations_ui as ui
from . import views as v
from .security import require_role


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    user: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    match = re.fullmatch(r"/assets/([^/]+)/(restore|correct-cost)", path)
    if not match:
        return None
    require_role(user)
    item = fixed_assets.asset_summary(conn, match[1])
    data = dict(values)
    error = ""
    if method == "GET":
        data, previous = ui._intent(conn, path, params, user, "/assets/" + match[1])
        if previous:
            return previous
    elif method == "POST":
        try:
            asset_corrections.correct(
                conn,
                user,
                ui._clean(data)
                | {
                    "asset_id": match[1],
                    "kind": "restore_disposal" if match[2] == "restore" else "cost_correction",
                },
                str(data.get("key", "")),
            )
            return ui.UIResult(redirect="/assets/" + match[1])
        except ac.ValidationError as exc:
            error = str(exc)
    else:
        return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
    fields = '<p class="alert info" role="note">Koreksi menambah jurnal dan audit pada tanggal terbuka. Jurnal historis tidak ditulis ulang. Koreksi biaya menghitung ulang dasar penyusutan tersisa secara prospektif; algoritme recalculation sumber belum terbukti. Pemulihan melanjutkan penyusutan mulai bulan pemulihan tanpa mengisi ulang bulan masa pelepasan.</p>'
    if match[2] == "correct-cost":
        fields += '<p class="muted">Jika residu tercapai lebih awal, dasar penyusutan baru dijadwalkan mulai bulan yang belum diposting selama umur kalender masih tersisa. Koreksi tidak memperpanjang umur aset. Jadwal yang masih aktif, termasuk hasil pemulihan, dipertahankan.</p>'
    fields += '<div class="form-grid">'
    fields += ui.entry(
        "Tanggal efektif koreksi",
        "date",
        data,
        max(date.today().isoformat(), item["last_event_date"]),
        "date",
    )
    fields += ui.entry("Alasan koreksi", "reason", data)
    fields += (
        '<input type="hidden" name="expected_last_event_date" value="'
        + v.h(data.get("expected_last_event_date", item["last_event_date"]))
        + '">'
    )
    if match[2] == "correct-cost":
        fields += ui.entry(
            "Biaya perolehan baru termasuk upgrade (IDR)", "cost", data, ui.dec(item["cost_minor"]), "number"
        )
        protected = ac.subledger_control_accounts(conn)
        fields += ui.choose(
            "Akun lawan koreksi",
            "counter_account_id",
            [(identity, label) for identity, label in v.account_options(conn) if identity not in protected],
            data,
            required=False,
        )
    for supplied, field in (
        ("expected_cost_minor", "cost_minor"),
        ("expected_accumulated_minor", "accumulated_minor"),
    ):
        fields += (
            '<input type="hidden" name="'
            + supplied
            + '" value="'
            + v.h(data.get(supplied, str(item[field])))
            + '">'
        )
    result = ui.form(
        "Pulihkan pelepasan" if match[2] == "restore" else "Koreksi biaya prospektif",
        item["name"],
        csrf,
        path,
        fields + "</div>",
        data,
        "/assets/" + match[1],
        "Catat koreksi & posting",
        error,
    )
    if error:
        result.status = "422 Unprocessable Entity"
    return result
