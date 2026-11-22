"""Owner-configured advisory priority, optimistic revisions and explicit defaults."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from . import business_policy
from . import operations_ui as ui
from . import production_priority as priority
from . import views as v
from .security import require_role

PATH = "/inventory/plans/priority"


def dispatch(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    path: str,
    params: dict[str, str],
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult:
    if path != PATH:
        raise LookupError()
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    require_role(actor, "admin")
    current = priority.policy(conn)
    rows = priority.active_plans(conn)
    error = ""
    if method == "GET":
        data, prior = ui._intent(conn, path, params, actor, "/inventory/plans")
        if prior:
            return prior
    else:
        data = values
        try:
            priority.save(
                conn,
                actor,
                {
                    name: str(values.get(name, ""))
                    for name in [
                        "mode",
                        "plan_id",
                        "position",
                        "reason",
                        "expected_revision",
                        "expected_active_hash",
                    ]
                },
                str(values.get("key", "")),
            )
            return ui.UIResult(redirect="/inventory/plans")
        except ac.ValidationError as exc:
            error = str(exc)
    fields = "<p>Pengaturan Lajur: default dibuat lebih dulu, bukan inferensi posisi switch perusahaan sumber. Saat mode manual, rencana baru ditambahkan di akhir; rencana selesai keluar dari antrean. Perpindahan hanya mengatur kebutuhan bahan informasional, bukan hard reservation. Realisasi lama mempertahankan snapshot kebijakannya.</p>"
    fields += (
        '<input type="hidden" name="expected_revision" value="'
        + v.h(data.get("expected_revision", current["revision"]))
        + '">'
    )
    fields += (
        '<input type="hidden" name="expected_active_hash" value="'
        + v.h(data.get("expected_active_hash", priority.active_hash(conn)))
        + '">'
    )
    fields += ui.choose(
        "Prioritas kebutuhan bahan", "mode", list(priority.MODES.items()), data, current["mode"]
    )
    fields += ui.choose(
        "Pindahkan rencana (opsional, mode manual)",
        "plan_id",
        [(row["id"], row["name"] + " · " + row["warehouse"]) for row in rows],
        data,
        required=False,
    )
    fields += ui.entry(
        "Ke posisi (isi bersama rencana)",
        "position",
        data,
        type_="number",
        required=False,
        extra='min="1" max="' + str(max(1, len(rows))) + '" step="1"',
    )
    fields += "<p>Posisi1 paling awal. Urutan global dipakai hanya antar rencana di gudang yang sama. Jika waktu dibuat sama, urutan pembuatan lokal lalu ID menjadi tie-break deterministik; tie-break sumber belum terbukti.</p>"
    fields += ui.entry("Alasan revisi", "reason", data)
    fields += ui.panel(
        "Urutan aktif saat ini",
        ["Posisi", "Rencana", "Gudang", "Dibuat UTC"],
        [
            [str(i + 1), v.h(row["name"]), v.h(row["warehouse"]), v.h(row["created_at"])]
            for i, row in enumerate(rows)
        ],
    )
    return ui.form(
        "Prioritas rencana produksi",
        "Owner perusahaan aktif · revisi ber-audit",
        csrf,
        path,
        fields,
        data,
        "/inventory/plans",
        "Simpan revisi prioritas",
        error,
    )
