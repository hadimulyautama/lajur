"""Persistent cross-page choices, with the existing reconciliation finalizer."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from . import accounting as ac
from . import banking, history
from . import operations_ui as ui
from . import reconciliation_selection as selections
from . import views as v
from .db import transaction
from .ui_permissions import can_write

SIDES = {"statement": "Statement bank", "journal": "Transaksi buku", "history": "Histori draft"}
STATES = {"open": "Draft aktif", "cancelled": "Dibatalkan", "finalized": "Pencocokan tersimpan"}


def _root(account_id: str) -> str:
    return "/bank/" + account_id + "/selections"


def _hidden(name: str, value: Any) -> str:
    return '<input type="hidden" name="' + v.h(name) + '" value="' + v.h(str(value)) + '">'


def _editable(actor: sqlite3.Row, path: str, item: dict[str, Any] | None = None) -> bool:
    return (
        actor["role"] != "viewer"
        and can_write(path)
        and (
            item is None
            or item["state"] == "open"
            and item.get("account_active", True)
            and not item.get("historical")
        )
    )


def _mini(csrf: str, path: str, revision: int, fields: str, label: str) -> str:
    return (
        '<form method="post" action="'
        + v.h(path)
        + '">'
        + v.hidden(csrf)
        + _hidden("expected_revision", revision)
        + fields
        + '<button class="button secondary" type="submit">'
        + v.h(label)
        + "</button></form>"
    )


def _list(
    conn: sqlite3.Connection, account_id: str, actor: sqlite3.Row, params: dict[str, str]
) -> ui.UIResult:
    path = _root(account_id)
    with transaction(conn):
        page = history.collect_page(selections.draft_records(conn, actor, account_id), params)
    account = selections.read_account(conn, account_id)
    action = ui.action_link(path + "/new", "Mulai pilihan lintas halaman", actor) if account["active"] else ""
    html = v.page_heading(
        "KAS & BANK / PILIHAN REKONSILIASI",
        "Draft rekonsiliasi saya",
        "Pilihan tersimpan per perusahaan, pengguna dan rekening. Draft tidak mengunci atau mencocokkan baris.",
        action,
    )
    html += v.link("/bank/" + account_id, "Kembali ke rekening", "button secondary")
    html += v.table(
        ["Dibuat", "Draft", "Revisi", "Status"],
        [
            [
                v.h(x["created_at"]),
                v.link(path + "/" + x["id"], x["id"][:12]),
                str(x["revision"]),
                v.h(STATES[x["state"]]),
            ]
            for x in page.items
        ],
    )
    if not page.items:
        html += '<p role="status">Belum ada draft milik Anda pada rekening ini.</p>'
    return ui.UIResult("Draft rekonsiliasi saya", html + history.pager(path, params, page), current="bank")


def _selected(
    conn: sqlite3.Connection, actor: sqlite3.Row, csrf: str, path: str, item: dict[str, Any]
) -> tuple[str, dict[str, int]]:
    html = '<section class="panel editor"><h2>Pilihan tersimpan lintas halaman</h2>'
    totals = {}
    for side, label in [("statement", "Statement terpilih"), ("journal", "Buku terpilih")]:
        chosen = item["selections"][side]
        found = {row["id"]: row for row in selections.rows(conn, side, chosen)}
        totals[side] = sum(x["amount_minor"] for x in found.values())
        html += "<h3>" + label + " (" + str(len(chosen)) + "/200)</h3>"
        cells = []
        for identity in chosen:
            row = found.get(identity)
            available = bool(row and not row["matched"] and row["status"] == "posted")
            remove = (
                _mini(
                    csrf,
                    path + "/removed",
                    item["revision"],
                    _hidden("side", side) + _hidden("target_id", identity),
                    "Lepas " + (row["label"] if row else identity[:12]),
                )
                if _editable(actor, path, item)
                else ""
            )
            cells.append(
                [
                    v.h(row["effective_date"] if row else "—"),
                    v.h(row["label"] if row else identity),
                    ac.amount_display(row["amount_minor"]) if row else "—",
                    v.h("Tersedia saat ini" if available else "Tidak tersedia / sudah digunakan"),
                    remove,
                ]
            )
        html += v.table(["Tanggal", "Sumber", "Nominal (+/−)", "Kondisi sekarang", "Tindakan"], cells)
    html += (
        '<p role="status">Statement '
        + ac.amount_display(totals["statement"])
        + " · buku "
        + ac.amount_display(totals["journal"])
        + " · selisih "
        + ac.amount_display(totals["statement"] - totals["journal"])
        + '.</p><p class="muted">Seluruh pilihan tersimpan ditampilkan (maksimum200 per sisi). Kondisi pencocokan adalah kondisi sekarang, bukan rekonstruksi historis as-of. Finalisasi memeriksa ulang seluruh baris, jumlah, arah, toleransi dan periode terkunci.</p></section>'
    )
    return html, totals


def _detail(
    conn: sqlite3.Connection,
    account_id: str,
    identity: str,
    actor: sqlite3.Row,
    csrf: str,
    params: dict[str, str],
    error: str = "",
) -> ui.UIResult:
    root = _root(account_id)
    path = root + "/" + identity
    side = params.get("side", "statement")
    if side not in SIDES:
        raise ac.ValidationError("Tab pilihan tidak valid.")
    with transaction(conn):
        item = selections.get(conn, actor, identity, account_id, revision=params.get("version"))
        item["historical"] = "version" in params
        item["account_active"] = bool(selections.read_account(conn, account_id)["active"])
        html = v.page_heading(
            "KAS & BANK / PILIHAN REKONSILIASI",
            "Draft " + identity[:12],
            "Revisi "
            + str(item["revision"])
            + " · "
            + STATES[item["state"]]
            + " · simpan pilihan halaman sebelum berpindah.",
        ) + ui.notice(error)
        html += "<p>Toleransi tanggal tersimpan: " + str(item["date_tolerance_days"]) + " hari.</p>"
        if item["historical"]:
            html += (
                '<p class="alert" role="status">Ini snapshot pilihan revisi tersimpan, hanya baca. Kondisi baris adalah kondisi sekarang.</p>'
                + v.link(path, "Kembali ke revisi terbaru", "button secondary")
            )
        elif item["state"] == "open" and not _editable(actor, path, item) and item["account_active"]:
            html += '<p class="alert" role="status">Peran saat ini hanya dapat membaca pilihan; penyimpanan dan finalisasi tidak diizinkan.</p>'
        html += (
            v.link(root, "Semua draft saya", "button secondary")
            + " "
            + v.link("/bank/" + account_id, "Histori rekening", "button secondary")
        )
        html += (
            '<nav aria-label="Sisi rekonsiliasi">'
            + " ".join(
                v.link(
                    ui.url(
                        path, side=key, per_page=params.get("per_page", "50"), version=params.get("version")
                    ),
                    label,
                    "button secondary",
                )
                for key, label in SIDES.items()
            )
            + "</nav>"
        )
        selected, _ = _selected(conn, actor, csrf, path, item)
        html += selected
        if side == "history":
            page = history.collect_page(selections.version_records(conn, actor, identity), params)
            html += v.link(path + "/history.csv", "Ekspor seluruh histori draft", "button secondary")
            html += v.table(
                ["Revisi", "Waktu", "Tindakan", "Status", "Statement", "Buku", "Pelaku", "Alasan"],
                [
                    [
                        v.link(ui.url(path, version=x["revision"]), str(x["revision"])),
                        v.h(x["created_at"]),
                        v.h(x["action"]),
                        v.h(STATES[x["state"]]),
                        str(x["statement_count"]),
                        str(x["journal_count"]),
                        v.h(x["actor_name"]),
                        v.h(x["reason"]),
                    ]
                    for x in page.items
                ],
            )
            html += history.pager(path, params, page)
        elif item["state"] == "open" and item["account_active"] and not item["historical"]:
            filters = {
                k: value for k, value in params.items() if k in {"q", "start", "end", "page", "per_page"}
            }
            filters["match_state"] = "unmatched"
            candidates = banking.history_records(conn, account_id, side, filters)
            page = history.collect_page(
                (x for x in candidates if side == "statement" or x["status"] == "posted"), params
            )
            html += (
                "<h2>Kandidat · "
                + SIDES[side]
                + "</h2>"
                + history.filters(path, params, _hidden("side", side))
            )
            writable = _editable(actor, path, item)
            fields = _hidden("expected_revision", item["revision"]) + _hidden("side", side)
            cells = []
            for row in page.items:
                label = str(row.get("reference") if side == "statement" else row["number"])
                checked = " checked" if row["id"] in item["selections"][side] else ""
                choice = (
                    (
                        '<label><input type="checkbox" name="pick_'
                        + v.h(row["id"])
                        + '" value="1"'
                        + checked
                        + ">Pilih "
                        + v.h(label)
                        + "</label>"
                        + _hidden("visible_" + row["id"], "1")
                    )
                    if writable
                    else v.h("Terpilih" if checked else "—")
                )
                cells.append(
                    [choice, v.h(row["effective_date"]), v.h(label), ac.amount_display(row["amount_minor"])]
                )
            table = v.table(["Pilihan", "Tanggal", "Sumber", "Nominal (+/−)"], cells)
            if writable and page.items:
                html += (
                    '<form class="panel editor" method="post" action="'
                    + v.h(ui.url(path + "/selection", **params))
                    + '">'
                    + v.hidden(csrf)
                    + fields
                    + table
                    + '<p class="muted">Simpan halaman ini sebelum berpindah halaman. Pilihan dari halaman lain dipertahankan. Batas200 per sisi ditolak secara eksplisit bila terlampaui.</p><button class="button primary" type="submit">Simpan pilihan halaman</button></form>'
                )
            else:
                html += table
            if not page.items:
                html += '<p role="status">Tidak ada kandidat yang cocok dengan filter ini.</p>'
            html += history.pager(path, {**params, "side": side}, page)
        if not item["account_active"]:
            html += '<p class="alert" role="status">Rekening diarsipkan. Histori draft tetap dapat dibaca dan diekspor; perubahan dan finalisasi tidak tersedia.</p>'
        if item["state"] == "open" and _editable(actor, path, item):
            html += '<section class="panel editor"><h2>Periksa dan selesaikan</h2>'
            html += _mini(
                csrf,
                path + "/settings",
                item["revision"],
                ui.entry(
                    "Toleransi tanggal (0–31 hari)",
                    "date_tolerance_days",
                    {},
                    str(item["date_tolerance_days"]),
                    "number",
                    extra='min="0" max="31" step="1"',
                ),
                "Simpan toleransi",
            )
            if any(item["selections"].values()):
                html += _mini(csrf, path + "/cleared", item["revision"], "", "Kosongkan semua pilihan")
            if all(item["selections"].values()):
                html += _mini(
                    csrf, path + "/finalize", item["revision"], "", "Finalisasi pencocokan tersimpan"
                )
            else:
                html += '<p role="status">Pilih dan simpan setidaknya satu statement serta satu transaksi buku sebelum finalisasi.</p>'
            html += (
                _mini(
                    csrf,
                    path + "/cancelled",
                    item["revision"],
                    ui.entry("Alasan pembatalan draft", "reason", {}),
                    "Batalkan draft",
                )
                + "</section>"
            )
        elif item["state"] == "finalized":
            html += (
                '<p class="alert" role="status">Pencocokan tersimpan sebagai '
                + v.h(item["match_id"])
                + ". Draft ditutup. Pembatalan pencocokan menggunakan histori rekening dan tidak mengubah draft ini.</p>"
            )
    return ui.UIResult(
        "Pilihan rekonsiliasi",
        html,
        current="bank",
        status="422 Unprocessable Content" if error else "200 OK",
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
    match = re.fullmatch(
        r"/bank/([^/]+)/selections(?:/([^/]+))?(?:/(selection|removed|cleared|settings|cancelled|finalize|history\.csv))?",
        path,
    )
    if not match:
        return None
    account_id, identity, action = match.groups()
    root = _root(account_id)
    selections.read_account(conn, account_id)
    if identity is None and method == "GET":
        return _list(conn, account_id, actor, params)
    if identity == "new":
        if action is not None:
            return None
        banking._bank(conn, account_id)
        if method == "GET":
            entered, result = ui._intent(conn, path, params, actor, root + "/{id}")
            return result or ui.form(
                "Mulai pilihan lintas halaman",
                "Draft milik Anda pada rekening ini; belum mencocokkan atau memposting jurnal.",
                csrf,
                path,
                ui.entry(
                    "Toleransi tanggal (0–31 hari)",
                    "date_tolerance_days",
                    entered,
                    "3",
                    "number",
                    extra='min="0" max="31" step="1"',
                ),
                entered,
                root,
                "Buat draft",
            )
        try:
            created = selections.create(
                conn,
                actor,
                {"account_id": account_id, "date_tolerance_days": values.get("date_tolerance_days", "3")},
                str(values.get("key", "")),
            )
        except ac.ValidationError as error:
            return ui.form(
                "Mulai pilihan lintas halaman",
                "Belum ada perubahan pilihan atau pencocokan.",
                csrf,
                path,
                ui.entry(
                    "Toleransi tanggal (0–31 hari)",
                    "date_tolerance_days",
                    values,
                    "3",
                    "number",
                    extra='min="0" max="31" step="1"',
                ),
                values,
                root,
                "Buat draft",
                str(error),
            )
        return ui.UIResult(redirect=root + "/" + created)
    if not identity:
        return None
    selections.get(conn, actor, identity, account_id)
    if action == "history.csv" and method == "GET":
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "bank_selection_versions",
                {},
                selections.version_records(conn, actor, identity),
                [
                    ("revision", "Revisi"),
                    ("created_at", "Waktu"),
                    ("action", "Tindakan"),
                    ("state", "Status"),
                    ("statement_count", "Statement"),
                    ("journal_count", "Buku"),
                    ("actor_name", "Pelaku"),
                    ("reason", "Alasan"),
                    ("match_id", "Pencocokan"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="lajur-pilihan-rekonsiliasi.csv"')],
        )
    if method == "GET" and action is None:
        return _detail(conn, account_id, identity, actor, csrf, params)
    if method != "POST" or action in {None, "history.csv"}:
        return None
    data = {"draft_id": identity, "expected_revision": values.get("expected_revision", "")}
    try:
        if action == "finalize":
            selections.finalize(conn, actor, data, str(values.get("key", "")))
        else:
            data["action"] = action
            if action == "selection":
                data.update(
                    side=values.get("side"),
                    visible_ids=sorted(
                        name[8:] for name, value in values.items() if name.startswith("visible_") and value
                    ),
                    selected_ids=sorted(
                        name[5:] for name, value in values.items() if name.startswith("pick_") and value
                    ),
                )
            elif action == "removed":
                data.update(side=values.get("side"), target_id=values.get("target_id"))
            elif action == "settings":
                data["date_tolerance_days"] = values.get("date_tolerance_days")
            elif action == "cancelled":
                data["reason"] = values.get("reason")
            selections.update(conn, actor, data, str(values.get("key", "")))
    except (ac.ValidationError, sqlite3.IntegrityError) as error:
        message = (
            str(error)
            if isinstance(error, ac.ValidationError)
            else "Pilihan tidak valid atau telah digunakan. Muat ulang."
        )
        return _detail(
            conn, account_id, identity, actor, csrf, {"side": str(params.get("side", "statement"))}, message
        )
    return ui.UIResult(redirect=ui.url(root + "/" + identity, **params))
