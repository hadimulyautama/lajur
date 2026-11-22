"""Read-only comparison of immutable local comparative revisions."""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import views as v


def compare(conn: sqlite3.Connection, snapshot_id: str) -> dict[str, Any]:
    current = conn.execute("SELECT * FROM period_comparative_sets WHERE id=?", (snapshot_id,)).fetchone()
    if not current:
        raise ac.ValidationError("Snapshot tidak tersedia pada perusahaan ini.")
    previous = conn.execute(
        "SELECT * FROM period_comparative_sets WHERE period_end=? AND revision<? "
        "ORDER BY revision DESC LIMIT 1",
        (current["period_end"], current["revision"]),
    ).fetchone()
    result: dict[str, Any] = {
        "current": dict(current),
        "previous": dict(previous) if previous else None,
        "rows": [],
    }
    if previous is None:
        return result

    def lines(identity: str) -> dict[str, dict[str, Any]]:
        return {
            row["account_id"]: dict(row)
            for row in conn.execute(
                "SELECT l.*,a.code,a.name FROM period_comparative_lines l "
                "JOIN accounts a ON a.id=l.account_id WHERE snapshot_id=?",
                (identity,),
            )
        }

    old, new = lines(previous["id"]), lines(current["id"])
    for identity in sorted(
        old.keys() | new.keys(), key=lambda key: ((new.get(key) or old[key])["code"], key)
    ):
        left, right = old.get(identity), new.get(identity)
        metadata = right or left
        assert metadata is not None
        before = (left["debit_minor"], left["credit_minor"]) if left else None
        after = (right["debit_minor"], right["credit_minor"]) if right else None
        delta = (
            after[0] - after[1] - before[0] + before[1] if before is not None and after is not None else None
        )
        result["rows"].append(
            {
                "account_id": identity,
                "code": metadata["code"],
                "name": metadata["name"],
                "before": before,
                "after": after,
                "delta_minor": delta,
                "status": "Hanya versi baru"
                if before is None
                else "Hanya versi lama"
                if after is None
                else "Tetap"
                if before == after
                else "Berubah",
            }
        )
    return result


def render(conn: sqlite3.Connection, snapshot_id: str) -> str:
    comparison = compare(conn, snapshot_id)
    current, previous = comparison["current"], comparison["previous"]
    heading = v.page_heading(
        "AKUNTANSI / PEMBANDING",
        "Perbandingan revisi pembanding",
        "Non-posting. Membandingkan saldo tersimpan, bukan mutasi atau jurnal koreksi.",
        v.link(
            "/periods?" + urlencode({"snapshot": snapshot_id}),
            "Kembali ke revisi terpilih",
            "button secondary",
        ),
    )
    if previous is None:
        return (
            heading
            + '<div class="alert info">Revisi ini belum memiliki versi sebelumnya pada periode yang sama.</div>'
        )

    def label(snapshot: dict[str, Any]) -> str:
        return (
            "Versi "
            + str(snapshot["revision"])
            + " · "
            + ("Lengkap seimbang" if snapshot["complete"] else "Parsial: kelengkapan belum terbukti")
        )

    def amounts(value: tuple[int, int] | None) -> str:
        if value is None:
            return "Tidak tercatat"
        return "D " + ac.amount_display(value[0]) + " · K " + ac.amount_display(value[1])

    return (
        heading
        + '<section class="panel editor"><h2>'
        + v.h(current["period_end"])
        + "</h2><p>"
        + v.h(label(previous))
        + " → "
        + v.h(label(current))
        + "</p><p>"
        + "Tidak tercatat bukan saldo nol. Selisih hanya dihitung bila akun tercatat di kedua versi. "
        + "Selisih = saldo debit dikurangi kredit versi baru, dikurangi saldo versi lama. "
        + "Kode dan nama akun adalah metadata saat ini.</p>"
        + "<p>Pada layar kecil, geser tabel ke samping untuk melihat kedua versi dan selisih.</p></section>"
        + '<section class="panel">'
        + v.table(
            ["Akun", "Sebelum", "Sesudah", "Selisih saldo", "Status"],
            [
                [
                    v.h(row["code"] + " · " + row["name"])
                    + "<br><small>"
                    + v.h(row["account_id"])
                    + "</small>",
                    amounts(row["before"]),
                    amounts(row["after"]),
                    ac.amount_display(row["delta_minor"])
                    if row["delta_minor"] is not None
                    else "Tidak dihitung",
                    v.h(row["status"]),
                ]
                for row in comparison["rows"]
            ],
        )
        + "</section>"
    )
