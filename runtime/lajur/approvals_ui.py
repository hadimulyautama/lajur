"""Review immutable financial commands, with company-role-specific visibility."""

from __future__ import annotations

import logging
import re
import sqlite3
import psycopg
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlencode

from . import accounting as ac
from . import adjustment_uploads, approvals, business_policy, history
from . import operations_ui as ui
from . import views as v
from .db import now, transaction
from .security import AccessDenied, require_role
from .approval_inventory import InventoryHeld
from .shared_ledger_scoped import SharedLedgerDenied

_DEPENDENCY_ERRORS = (InventoryHeld, SharedLedgerDenied, sqlite3.Error, psycopg.Error)

def _display_dependencies(conn):
    """An unavailable inventory never authorizes decision controls."""
    try:
        read_snapshot = getattr(conn, 'approval_dependency_snapshot', None)
        return True, read_snapshot() if callable(read_snapshot) else approvals.dependencies(conn)
    except _DEPENDENCY_ERRORS:
        logging.getLogger('lajur').warning('approval_dependency_display_unavailable')
        return False, None


KINDS = {
    "expense": "Biaya langsung",
    "invoice": "Tagihan (Dokumen)",
    "manual": "Jurnal dan posting modul",
    "payment": "Penerimaan lama",
    "reversal": "Pembalik",
    "opening": "Saldo awal",
}
STATUS = {
    "pending": "Menunggu persetujuan",
    "approved": "Disetujui — belum diposting",
    "executed": "Sudah diposting",
    "rejected": "Ditolak",
    "cancelled": "Dibatalkan",
    "stale_policy": "Kebijakan berubah — ajukan ulang",
}
WARNING = "Tambahan Lajur · pengajuan tidak memposting jurnal. Setiap level memerlukan orang berbeda dengan peran perusahaan yang sesuai; pemohon tidak dapat menyetujui sendiri. Payload dan keputusan disimpan utuh. Data/role/kebijakan yang berubah memerlukan pemeriksaan ulang."


def _stocktake_review(review: dict[str, Any]) -> str:
    count = review.get("stocktake")
    if not count:
        return ""
    html = (
        "<p>Perhitungan "
        + v.h(count["number"] + " · " + count["date"] + " · " + count["warehouse"])
        + ". Jumlah berikut adalah snapshot saat pengajuan; bukan saldo saat review.</p>"
    )
    return html + ui.panel(
        "Perhitungan stok yang akan dicatat",
        [
            "Produk snapshot",
            "Tercatat dasar",
            "Aktual input",
            "Aktual dasar",
            "Selisih dasar",
            "Perubahan nilai IDR",
        ],
        [
            [
                v.h(x["sku"] + " · " + x["name"]),
                v.h(ui.quantity(x["recorded_quantity_milli"]) + " " + x["unit"]),
                v.h(x["input_quantity"] + " " + x["input_unit"]),
                ui.quantity(x["actual_quantity_milli"]),
                ui.quantity(x["delta_milli"]),
                ac.amount_display(x["value_delta_minor"]),
            ]
            for x in count["lines"]
        ],
    )


def _goods_review(review: dict[str, Any]) -> str:
    item = review.get("goods")
    if not item:
        return ""
    html = (
        "<p>Kontrak barang "
        + v.h(item["number"] + " · order " + item["order_number"] + " · " + item["contact_name"])
        + ". Tahap "
        + v.h(item["kind"] + " · " + item["description"])
        + "; rencana "
        + ac.amount_display(item["planned_minor"])
        + " · jatuh tempo "
        + v.h(item["due_date"])
        + ". Snapshot saat pengajuan. Pengiriman telah mencatat HPP; invoice ini tidak mengeluarkan stok lagi.</p>"
    )
    return html + ui.panel(
        "Alokasi pengiriman untuk termin",
        ["Pengiriman", "Produk saat kontrak", "Input", "Qty dasar", "Bersih", "Pajak"],
        [
            [
                v.h(x["delivery_number"]),
                v.h(x["sku"] + " · " + x["name"]),
                v.h(str(x.get("input_quantity", "")) + " " + str(x.get("input_unit", ""))),
                v.h(ui.quantity(x["quantity_milli"]) + " " + x["unit"]),
                ac.amount_display(x["net_minor"]),
                ac.amount_display(x["tax_minor"]),
            ]
            for x in item["allocations"]
        ],
    )


def _goods_lifecycle_review(review: dict[str, Any]) -> str:
    snapshot = review.get("goods_lifecycle")
    if not snapshot:
        return ""
    from .goods_lifecycle_ui import review as render_review

    return (
        "<h2>Revisi/lifecycle agreement — bukan jurnal</h2><p>"
        + v.h(snapshot["date"] + " · " + snapshot["reason"])
        + "</p>"
        + render_review(snapshot)
    )


def _description(item: dict[str, Any]) -> str:
    return next(
        (
            ", ".join(field["values"])
            for field in (item["review"] or {}).get("fields", [])
            if field["label"] == "Keterangan"
        ),
        "Pengajuan " + item["id"][:8],
    )


def _records(conn: sqlite3.Connection, query: dict[str, Any], status: str) -> Iterator[dict[str, Any]]:
    for raw in history.iter_records(conn, "approval_requests", query):
        item = approvals.get_request(conn, raw["id"])
        if status and status != item["status"]:
            continue
        yield {
            **dict(raw),
            **item,
            "description": _description(item),
            "status_label": STATUS[item["status"]],
            "nominal": ui.dec(item["amount_minor"]),
            "company_name": (item["review"] or {}).get("company_name", "Snapshot lama belum tersedia"),
            "level": str(item["next_step"]) + "/" + str(len(item["rule"]["steps"])),
        }


def _policy_form(conn: sqlite3.Connection, csrf: str, data: dict[str, Any], error: str = "") -> ui.UIResult:
    current = approvals.policy(conn)
    authority = approvals._authority.get()
    if not authority:
        raise AccessDenied("Konteks peran perusahaan tidak tersedia.")
    roles = list(authority.roles().items())
    rules = current["rules"] if current else []
    try:
        count = int(data.get("rows", max(2, len(rules))))
        if not 1 <= count <= 20:
            raise ValueError()
    except (TypeError, ValueError):
        raise ac.ValidationError("Jumlah aturan harus1–20.") from None
    fields = (
        "<p>"
        + v.h(WARNING)
        + '</p><input type="hidden" name="expected_revision" value="'
        + v.h(data.get("expected_revision", current["revision"] if current else 0))
        + '"><input type="hidden" name="rows" value="'
        + str(count)
        + '">'
    )
    fields += ui.choose(
        "Status kebijakan",
        "enabled",
        [("0", "Nonaktif — tidak ada gate approval"), ("1", "Aktif — posting yang cocok wajib approval")],
        data,
        "1" if current and current["enabled"] else "0",
    )
    fields += ui.choose(
        "Dasar nominal keputusan",
        "amount_basis",
        [
            ("document_total", "Nilai dokumen — HPP tidak dihitung lagi"),
            ("debit_volume", "Total debit jurnal — pengaturan lanjutan"),
        ],
        data,
        rules[0].get("amount_basis", "debit_volume") if rules else "document_total",
    )
    fields += ui.entry("Alasan konfigurasi / revisi", "reason", data)
    fields += "<p>Default ambang memakai total nilai dokumen baru dalam satu perintah; HPP pada jurnal yang sama tidak dihitung lagi. Pilihan lanjutan memakai volume debit jurnal. Keduanya bukan saldo akun. Jika beberapa aturan cocok, ambang tertinggi berlaku; pada ambang sama dipakai jumlah level terbanyak. Revisi membatalkan kelayakan pengajuan lama. Pastikan tersedia orang independen pada tiap level.</p>"
    for index in range(count):
        original = rules[index] if index < len(rules) else None
        prefix = "r" + str(index) + "_"
        fields += (
            '<fieldset class="panel editor"><legend>Aturan '
            + str(index + 1)
            + '</legend><div class="form-grid">'
        )
        fields += ui.entry(
            "Minimal nominal aturan " + str(index + 1),
            prefix + "minimum",
            data,
            ui.dec(original["minimum_minor"]) if original else "",
            "number",
            required=False,
            extra='min="0" step="0.01"',
        )
        fields += '</div><p>Kosongkan nominal untuk menghapus aturan pada revisi baru. Pilih jenis posting yang dicakup:</p><div class="form-grid">'
        for kind, label in KINDS.items():
            name = prefix + "kind_" + kind
            checked = (
                bool(data.get(name)) if "enabled" in data else bool(original and kind in original["kinds"])
            )
            fields += (
                '<label><input type="checkbox" name="'
                + name
                + '" value="1"'
                + (" checked" if checked else "")
                + "> "
                + v.h(label)
                + "</label>"
            )
        fields += '</div><div class="form-grid">'
        for level in range(5):
            default = original["steps"][level] if original and len(original["steps"]) > level else ""
            fields += ui.choose(
                "Aturan " + str(index + 1) + " · peran level " + str(level + 1),
                prefix + "role" + str(level),
                roles,
                data,
                default,
                required=False,
            )
        fields += "</div><p>Isi level berurutan tanpa celah. Pengguna yang sama tidak dapat mengisi dua level, walaupun kedua level memakai peran yang sama.</p></fieldset>"
    content = ui.form(
        "Kebijakan approval bertingkat",
        "Owner perusahaan aktif · kebijakan berversi",
        csrf,
        "/approvals/policy",
        fields,
        data,
        "/approvals",
        "Simpan revisi kebijakan",
        error,
        focus_error=True,
        form_class="panel editor approval-editor",
    )
    content.content = (
        '<form method="get" class="report-filters">'
        + ui.entry("Jumlah kartu aturan", "rows", {"rows": count}, type_="number", extra='min="1" max="20"')
        + '<button class="button secondary">Mulai form dengan jumlah aturan ini</button><p>Perubahan jumlah kartu memulai form baru; simpan atau batalkan draf terlebih dahulu.</p></form>'
        + content.content
    )
    return content


def _print_request(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str) -> ui.UIResult:
    """Render an authorized read snapshot; never rebuild historical master names."""
    with transaction(conn):
        item = approvals.get_request(conn, identity)
        if not approvals.may_view(conn, actor, item):
            raise AccessDenied("Pengajuan tidak ditugaskan kepada peran Anda pada perusahaan ini.")
        review = item["review"]
        root = "/approvals/" + identity
        html = (
            '<!doctype html><html lang="id"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>Approval " + v.h(identity[:8]) + "</title>"
            '<link rel="stylesheet" href="/static/billing-print.css"></head>'
            '<body class="billing-print"><p class="eyebrow">LAJUR · RINGKASAN APPROVAL / NONPOSTING</p>'
            "<h1>Approval "
            + v.h(identity[:8])
            + "</h1><p>Waktu ringkasan: "
            + v.h(now())
            + " UTC. Status dan keabsahan level berikut diperiksa saat halaman ini dibuka; "
            "bukan snapshot status historis. Isi pengajuan, peran awal dan keputusan tetap memakai catatan asal.</p>"
            '<p class="screen-only">'
            + v.link(root, "Kembali ke detail approval")
            + " · Gunakan menu cetak browser untuk mencetak/menyimpan PDF.</p>"
        )
        html += ui.panel(
            "Status saat ringkasan dibuat",
            [
                "ID pengajuan",
                "Diajukan",
                "Status kini",
                "Nominal keputusan",
                "Level sah kini",
                "Pemohon tercatat",
            ],
            [
                [
                    v.h(identity),
                    v.h(item["created_at"]),
                    v.h(STATUS[item["status"]]),
                    ac.amount_display(item["amount_minor"]),
                    str(item["next_step"]) + "/" + str(len(item["rule"]["steps"])),
                    v.h(item["requester_id"]),
                ]
            ],
        )
        html += "<p>" + v.h(WARNING) + "</p>"
        if review:
            html += "<h2>Perusahaan saat pengajuan</h2><p>" + v.h(review["company_name"]) + "</p>"
            html += ui.panel(
                "Isian saat diajukan",
                ["Isian", "Snapshot"],
                [[v.h(f["label"]), v.h(", ".join(f["values"]))] for f in review["fields"]],
            )
            html += _stocktake_review(review) + _goods_review(review) + _goods_lifecycle_review(review)
            for journal in review["journals"]:
                html += ui.panel(
                    "Rencana jurnal · " + journal["description"],
                    ["Akun saat pengajuan", "Debit", "Kredit"],
                    [
                        [
                            v.h(line["code"] + " · " + line["name"]),
                            ac.amount_display(line["debit_minor"]),
                            ac.amount_display(line["credit_minor"]),
                        ]
                        for line in journal["lines"]
                    ],
                )
        else:
            html += "<p>Snapshot review nama belum tersedia pada pengajuan lama ini. Nama master kini tidak dipakai untuk mengarang identitas historis.</p>"
        html += ui.panel(
            "Urutan peran saat kebijakan",
            ["Level", "Peran awal", "Sah kini"],
            [
                [str(i + 1), v.h(name), "Ya" if i < item["next_step"] else "Belum / perlu pemeriksaan ulang"]
                for i, name in enumerate(item["rule"]["role_names"])
            ],
        )
        html += ui.panel(
            "Histori keputusan utuh",
            ["Waktu", "Level", "Keputusan", "ID pelaku tercatat", "Catatan"],
            [
                [
                    v.h(d["created_at"]),
                    str(d["step"] + 1),
                    v.h({"approve": "Disetujui", "reject": "Ditolak", "cancel": "Dibatalkan"}[d["decision"]]),
                    v.h(d["actor_id"]),
                    v.h(d["reason"]),
                ]
                for d in item["decisions"]
            ],
        )
        html += "<p>Nama pelaku historis belum tersedia sebagai snapshot; ID tercatat ditampilkan tanpa memakai nama master kini. Dokumen ini tidak memberikan hak persetujuan dan tidak menerbitkan jurnal.</p>"
        if (
            item["status"] in {"pending", "approved"}
            and approvals.dependencies(conn) != item["dependency_hash"]
        ):
            html += "<p>Data perusahaan berubah sejak pengajuan. Keputusan baru dan posting memerlukan pemeriksaan ulang dari form sumber.</p>"
        basis = (
            "Nilai dokumen baru, HPP tidak dihitung ulang"
            if item["rule"].get("amount_basis", "debit_volume") == "document_total"
            else "Total debit jurnal baru"
        )
        html += "<p>Dasar nominal keputusan: " + v.h(basis) + ".</p></body></html>"
    return ui.UIResult(body=html.encode(), content_type="text/html; charset=utf-8")


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    if path != "/approvals" and not path.startswith("/approvals/"):
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    who = approvals.identity(conn, actor["id"])
    if path == "/approvals/policy":
        require_role(actor, "admin")
        if method == "GET":
            data, previous = ui._intent(conn, path, params, actor, "/approvals")
            return previous or _policy_form(conn, csrf, data)
        try:
            count = int(values.get("rows", 2))
            if not 1 <= count <= 20:
                raise ac.ValidationError("Jumlah aturan tidak valid.")
            rules = []
            for index in range(count):
                prefix = "r" + str(index) + "_"
                minimum = str(values.get(prefix + "minimum", "")).strip()
                if not minimum:
                    continue
                raw_steps = [str(values.get(prefix + "role" + str(level), "")) for level in range(5)]
                steps = [role for role in raw_steps if role]
                if raw_steps[: len(steps)] != steps:
                    raise ac.ValidationError("Urutan level tidak boleh mempunyai celah.")
                rules.append(
                    {
                        "minimum": minimum,
                        "kinds": [kind for kind in KINDS if values.get(prefix + "kind_" + kind) == "1"],
                        "steps": steps,
                    }
                )
            if values.get("enabled") not in {"0", "1"}:
                raise ac.ValidationError("Status kebijakan tidak valid.")
            approvals.save_policy(
                conn,
                actor,
                {
                    "expected_revision": values.get("expected_revision"),
                    "enabled": values.get("enabled") == "1",
                    "amount_basis": values.get("amount_basis", "document_total"),
                    "rules": rules,
                    "reason": values.get("reason"),
                },
                str(values.get("key", "")),
            )
            return ui.UIResult(redirect="/approvals")
        except (ac.ValidationError, ValueError) as exc:
            return _policy_form(conn, csrf, values, str(exc))
    if path in {"/approvals", "/approvals/export.csv"} and method == "GET":
        query = {
            **params,
            "_actor": who.user_id,
            "_role": who.role_id if who.can_approve else "",
            "_owner": who.base_role == "owner",
        }
        status = params.get("status", "")
        if status and status not in STATUS:
            raise ac.ValidationError("Pilih status approval yang valid.")
        if path.endswith(".csv"):
            return ui.UIResult(
                stream=history.csv_stream(
                    conn,
                    actor,
                    "approval_requests",
                    params,
                    _records(conn, query, status),
                    [
                        ("id", "ID pengajuan"),
                        ("description", "Keterangan snapshot"),
                        ("company_name", "Perusahaan snapshot"),
                        ("created_at", "Dibuat UTC"),
                        ("requester", "Pemohon (nama kini)"),
                        ("nominal", "Nominal keputusan IDR"),
                        ("status_label", "Status saat ekspor"),
                        ("level", "Level sah saat ekspor"),
                        ("policy_revision", "Revisi kebijakan"),
                    ],
                ),
                content_type="text/csv; charset=utf-8",
                headers=[("Content-Disposition", 'attachment; filename="lajur-approvals.csv"')],
            )
        with transaction(conn):
            if status:
                page = history.collect_page(_records(conn, query, status), query)
            else:
                page = history.page_records(conn, "approval_requests", query)
        current = approvals.policy(conn)
        action = (
            v.link("/approvals/policy", "Kebijakan approval", "button secondary")
            if who.base_role == "owner"
            else ""
        )
        html = v.page_heading("TAMBAHAN LAJUR", "Approval bertingkat", WARNING, action)
        html += (
            '<p class="alert info" role="note">Kebijakan '
            + ("aktif" if current and current["enabled"] else "nonaktif")
            + ". Daftar hanya pengajuan Anda, peran yang ditugaskan kepada Anda, atau cakupan owner perusahaan. Aktivasi kebijakan tidak otomatis menambah hak anggota.</p>"
        )
        html += history.filters(
            path,
            params,
            ui.choose(
                "Status pengajuan", "status", [("", "Semua status"), *STATUS.items()], params, required=False
            ),
        )
        html += v.link(
            "/approvals/export.csv?"
            + urlencode({key: value for key, value in params.items() if key not in {"page", "per_page"}}),
            "Ekspor seluruh hasil CSV",
            "button secondary",
        )
        rows = []
        for raw in page.items:
            item = approvals.get_request(conn, raw["id"])
            rows.append(
                [
                    v.link(
                        path + "/" + item["id"],
                        next(
                            (
                                ", ".join(field["values"])
                                for field in (item["review"] or {}).get("fields", [])
                                if field["label"] == "Keterangan"
                            ),
                            "Pengajuan " + item["id"][:8],
                        ),
                    ),
                    v.h(item["created_at"]),
                    ac.amount_display(item["amount_minor"]),
                    v.h(STATUS[item["status"]]),
                    str(item["next_step"]) + "/" + str(len(item["rule"]["steps"])),
                ]
            )
        html += ui.panel(
            "Pengajuan yang dapat Anda tinjau",
            ["Pengajuan", "Dibuat", "Nominal keputusan", "Status", "Level sah"],
            rows,
        )
        return ui.UIResult("Approval", html + history.pager(path, params, page), "Approval")
    proof_route = re.fullmatch(r"/approvals/([^/]+)/proof/([^/]+)", path)
    if proof_route and method == "GET":
        item = approvals.get_request(conn, proof_route[1])
        if (
            not approvals.may_view(conn, actor, item)
            or adjustment_uploads.approval_proof(conn, item) != proof_route[2]
        ):
            raise AccessDenied("Bukti tidak termasuk pengajuan yang boleh Anda tinjau.")
        meta, content = adjustment_uploads.read(conn, proof_route[2])
        return ui.UIResult(
            body=content,
            content_type=meta["content_type"],
            headers=[
                ("Content-Disposition", meta["content_disposition"]),
                ("Cache-Control", "private, no-store"),
            ],
        )
    match = re.fullmatch(r"/approvals/([^/]+)(?:/(decide|execute|print))?", path)
    if not match:
        raise LookupError()
    identity, action = match.groups()
    if action == "print":
        if method != "GET":
            raise LookupError()
        return _print_request(conn, actor, identity)
    item = approvals.get_request(conn, identity)
    if not approvals.may_view(conn, actor, item):
        raise AccessDenied("Pengajuan tidak ditugaskan kepada peran Anda pada perusahaan ini.")
    root = "/approvals/" + identity
    error = ""
    if method == "POST":
        dependency_available, _ = _display_dependencies(conn)
        if not dependency_available:
            return ui.UIResult(status="503 Service Unavailable", body=b"Pemeriksaan data belum tersedia. Keputusan dan posting ditahan.", content_type="text/plain; charset=utf-8", headers=[("Cache-Control", "no-store")])
        try:
            if action == "decide":
                approvals.decide(
                    conn,
                    actor,
                    identity,
                    {field: values.get(field) for field in ("decision", "reason", "expected_step")},
                    str(values.get("key", "")),
                )
            elif action == "execute":
                approvals.execute(
                    conn, actor, identity, approvals.gateway_runner(conn), str(values.get("key", ""))
                )
            else:
                raise LookupError()
            return ui.UIResult(redirect=root)
        except ac.ValidationError as exc:
            error = str(exc)
            item = approvals.get_request(conn, identity)
        except _DEPENDENCY_ERRORS:
            logging.getLogger('lajur').warning('approval_dependency_action_unavailable')
            return ui.UIResult(status="503 Service Unavailable", body=b"Pemeriksaan data belum tersedia. Keputusan dan posting ditahan.", content_type="text/plain; charset=utf-8", headers=[("Cache-Control", "no-store")])
    elif action:
        raise LookupError()
    html = v.page_heading(
        "PERMINTAAN IMMUTABLE",
        "Approval " + identity[:8],
        WARNING,
        v.link(root + "/print", "Cetak ringkasan approval", "button secondary"),
    ) + ui.notice(error, focus_error=True)
    html += (
        '<section class="panel editor"><dl><dt>Status</dt><dd data-approval-status="'
        + item["status"]
        + '">'
        + v.h(STATUS[item["status"]])
        + "</dd><dt>Nominal keputusan</dt><dd>"
        + ac.amount_display(item["amount_minor"])
        + "</dd><dt>Level sah</dt><dd>"
        + str(item["next_step"])
        + "/"
        + str(len(item["rule"]["steps"]))
        + "</dd></dl><p>Payload tidak dapat diedit. Batalkan dan ajukan dari form sumber baru bila isi atau dependency berubah. Versi awal memeriksa dependency seluruh ledger perusahaan; perubahan transaksi lain juga dapat memerlukan pengajuan ulang.</p></section>"
    )
    if item["execution"]:
        html += v.link(
            item["execution"].get("location", "/approvals"), "Buka hasil posting", "button primary"
        )
    proof_id = adjustment_uploads.approval_proof(conn, item)
    if proof_id:
        html += v.link(root + "/proof/" + proof_id, "Unduh bukti persis pada pengajuan", "button secondary")
    review = item["review"]
    if review:
        html += (
            '<p class="alert info" role="note">Perusahaan saat pengajuan: '
            + v.h(review["company_name"])
            + ". Nama dan akun berikut adalah snapshot saat pengajuan.</p>"
        )
        html += ui.panel(
            "Isi form sumber saat diajukan",
            ["Isian", "Nilai snapshot"],
            [[v.h(field["label"]), v.h(", ".join(field["values"]))] for field in review["fields"]],
        )
        html += _stocktake_review(review) + _goods_review(review) + _goods_lifecycle_review(review)
        for journal in review["journals"]:
            html += ui.panel(
                "Rencana jurnal · " + journal["description"],
                ["Akun saat pengajuan", "Debit", "Kredit"],
                [
                    [
                        v.h(line["code"] + " · " + line["name"]),
                        ac.amount_display(line["debit_minor"]),
                        ac.amount_display(line["credit_minor"]),
                    ]
                    for line in journal["lines"]
                ],
            )
    else:
        html += '<p class="alert info" role="note">Snapshot review nama belum tersedia pada pengajuan lama ini. Nama master saat ini tidak dipakai untuk mengarang identitas historis. Ajukan ulang untuk review lengkap.</p>'
    basis = (
        "Nilai dokumen baru, HPP tidak dihitung ulang"
        if item["rule"].get("amount_basis", "debit_volume") == "document_total"
        else "Total debit jurnal baru"
    )
    html += '<p class="alert info" role="note">Dasar nominal keputusan: ' + v.h(basis) + ".</p>"
    dependency_available = True
    if item["status"] in {"pending", "approved"}:
        dependency_available, current_dependency = _display_dependencies(conn)
        if not dependency_available:
            html += '<p class="alert info" role="note">Pemeriksaan data belum tersedia. Keputusan dan posting ditahan sampai dapat diperiksa.</p>'
        elif current_dependency != item["dependency_hash"]:
            html += '<p class="alert info" role="note">Data perusahaan berubah sejak pengajuan. Persetujuan baru dan posting akan ditolak; gunakan form sumber untuk mengajukan ulang.</p>'
    html += ui.panel(
        "Urutan peran",
        ["Level", "Peran saat kebijakan", "Disetujui"],
        [
            [
                str(index + 1),
                v.h(name),
                "Ya" if index < item["next_step"] else "Belum / perlu pemeriksaan ulang",
            ]
            for index, name in enumerate(item["rule"]["role_names"])
        ],
    )
    html += ui.panel(
        "Histori keputusan utuh",
        ["Tanggal", "Level", "Keputusan", "Catatan"],
        [
            [
                v.h(d["created_at"]),
                str(d["step"] + 1),
                v.h({"approve": "Disetujui", "reject": "Ditolak", "cancel": "Dibatalkan"}[d["decision"]]),
                v.h(d["reason"]),
            ]
            for d in item["decisions"]
        ],
    )
    if item["status"] in {"pending", "approved"} and dependency_available:
        next_step = item["next_step"]
        decisions = []
        if who.user_id == item["requester_id"]:
            decisions.append(("cancel", "Batalkan pengajuan saya"))
        elif (
            who.can_approve
            and next_step < len(item["rule"]["steps"])
            and who.role_id == item["rule"]["steps"][next_step]
            and who.user_id not in {d["actor_id"] for d in item["approved_steps"]}
        ):
            decisions = [("approve", "Setujui level ini"), ("reject", "Tolak pengajuan")]
        if decisions:
            html += (
                '<form class="panel editor approval-editor" method="post" action="'
                + root
                + '/decide">'
                + v.hidden(csrf, ui.secrets.token_urlsafe(24))
                + '<input type="hidden" name="expected_step" value="'
                + str(next_step)
                + '">'
                + ui.choose("Keputusan", "decision", decisions, values)
                + ui.entry("Catatan keputusan", "reason", values)
                + '<button type="submit" class="button primary">Simpan keputusan</button></form>'
            )
        if item["status"] == "approved" and (who.user_id == item["requester_id"] or who.can_approve):
            html += (
                '<form class="panel editor" method="post" action="'
                + root
                + '/execute">'
                + v.hidden(csrf, ui.secrets.token_urlsafe(24))
                + '<p>Posting memakai payload yang telah disetujui dan hak pemohon yang diperiksa ulang; jurnal dibuat satu kali.</p><button type="submit" class="button primary">Posting yang telah disetujui</button></form>'
            )
    return ui.UIResult(
        "Approval " + identity[:8], html, "Approval", status="422 Unprocessable Entity" if error else "200 OK"
    )
