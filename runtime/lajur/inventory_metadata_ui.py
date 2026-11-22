"""Adjustment metadata forms and immutable detail summaries."""

from __future__ import annotations

import sqlite3
from typing import Any

from . import accounting as ac
from . import business_policy, configuration, inventory_metadata
from . import operations_ui as ui
from . import views as v


def fields(conn: sqlite3.Connection, data: dict[str, Any], *, show_file_hint: bool = True) -> str:
    required = business_policy.settings(conn, "inventory")["values"]["require_adjustment_tag"]
    people = inventory_metadata.people_options(conn)
    html = '<input type="hidden" name="adjustment_metadata" value="1"><fieldset><legend>Metadata penyesuaian</legend>'
    html += (
        '<label>Referensi (opsional)<textarea name="reference" maxlength="500">'
        + v.h(data.get("reference") or "")
        + "</textarea></label>"
    )
    html += ui.choose("Penanggung jawab (opsional)", "responsible_user_id", people, data, required=False)
    html += ui.choose("Dikerjakan oleh (opsional)", "performed_by_user_id", people, data, required=False)
    html += "<p>Penugasan adalah catatan anggota aktif perusahaan, bukan pemberian hak. Nama/ID disimpan saat posting. Anggota/tag nonaktif perlu dipilih ulang pada koreksi baru; catatan asal tetap utuh.</p>"
    html += "<fieldset><legend>Tag " + ("(wajib)" if required else "(opsional)") + "</legend>"
    tags = configuration.list_records(conn, "tag")
    for tag in tags:
        checked = tag["id"] in (data.get("tag_ids") or []) or data.get("tag_" + tag["id"])
        html += (
            '<label><input type="checkbox" name="tag_'
            + v.h(tag["id"])
            + '" value="1"'
            + (" checked" if checked else "")
            + ">"
            + v.h(tag["name"])
            + "</label>"
        )
    if not tags:
        html += "<p>Belum ada tag aktif. Jika tag wajib, owner perlu menyiapkan tag pada Pengaturan sebelum posting.</p>"
    html += "</fieldset>"
    if show_file_hint:
        html += "<p>Lampiran ditambahkan dari detail mutasi setelah posting; tidak ada upload otomatis pada form ini.</p>"
    return html + "</fieldset>"


def from_form(data: dict[str, Any]) -> dict[str, Any]:
    clean = {k: value for k, value in data.items() if k == "tag_ids" or not k.startswith("tag_")}
    if data.get("adjustment_metadata") == "1":
        clean["tag_ids"] = [
            k.removeprefix("tag_")
            for k, value in data.items()
            if k.startswith("tag_") and k != "tag_ids" and value
        ]
    clean.pop("adjustment_metadata", None)
    return clean


def detail(metadata: dict[str, Any] | None) -> str:
    if not metadata:
        return '<p class="alert info">Operasi lama ini belum mempunyai snapshot metadata penyesuaian. Nama historis tidak direkonstruksi dari master kini.</p>'
    return ui.panel(
        "Snapshot metadata saat posting",
        ["Referensi", "Tag", "Penanggung jawab", "Dikerjakan oleh", "Revisi kebijakan"],
        [
            [
                v.h(metadata["reference"] or "—"),
                v.h(", ".join(x["name_snapshot"] for x in metadata["tags"]) or "—"),
                v.h(metadata["responsible_name"] or "—"),
                v.h(metadata["performed_by_name"] or "—"),
                str(metadata["policy_revision"]),
            ]
        ],
    )


def dispatch(
    conn: sqlite3.Connection, path: str, params: dict[str, str], actor: sqlite3.Row, method: str
) -> ui.UIResult | None:
    from . import history
    from .db import transaction

    if path not in {"/inventory/adjustments", "/inventory/adjustments/export.csv"}:
        return None
    if method != "GET":
        return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET")])
    business_policy._no_tenant(params)
    if path.endswith(".csv"):
        return ui.UIResult(
            stream=history.csv_stream(
                conn,
                actor,
                "inventory_adjustment_metadata",
                params,
                inventory_metadata.records(conn, params),
                [
                    ("id", "ID operasi"),
                    ("effective_date", "Tanggal"),
                    ("sku", "SKU saat posting atau legacy"),
                    ("product_name", "Produk"),
                    ("warehouse", "Gudang"),
                    ("direction", "Arah"),
                    ("quantity_milli", "Kuantitas milli"),
                    ("value_minor", "Nilai minor IDR"),
                    ("description", "Keterangan"),
                    ("reference", "Referensi snapshot"),
                    ("tag_ids", "ID tag"),
                    ("tags", "Tag snapshot"),
                    ("responsible_name", "Penanggung jawab snapshot"),
                    ("performed_by_name", "Dikerjakan oleh snapshot"),
                    ("status", "Status sampai tanggal akhir"),
                    ("metadata_state", "Ketersediaan snapshot"),
                ],
            ),
            content_type="text/csv; charset=utf-8",
            headers=[("Content-Disposition", 'attachment; filename="penyesuaian-stok.csv"')],
        )
    with transaction(conn):
        page = history.collect_page(inventory_metadata.records(conn, params), params)
    html = v.page_heading(
        "INVENTORI / HISTORI",
        "Penyesuaian stok",
        "Seluruh histori perusahaan; status pembalik sampai tanggal akhir filter. Metadata baru immutable; legacy tanpa snapshot diberi label dan nama master kini tidak diklaim historis.",
        ui.action_link("/inventory/adjust", "+ Penyesuaian stok", actor),
    )
    html += history.filters(
        path,
        params,
        ui.choose(
            "Status",
            "status",
            [("", "Semua"), ("active", "Belum dibalik"), ("reversed", "Dibalik")],
            params,
            required=False,
        )
        + ui.choose("Gudang", "warehouse_id", ui.options(conn, "warehouses"), params, required=False)
        + ui.choose(
            "Tag historis",
            "tag_id",
            [
                (x["id"], x["name"] + ("" if x["active"] else " · arsip"))
                for x in conn.execute(
                    "SELECT id,name,active FROM configuration_records WHERE kind='tag' ORDER BY name,id"
                )
            ],
            params,
            required=False,
        ),
    )
    html += v.link(
        ui.url("/inventory/adjustments/export.csv", **params), "Ekspor seluruh hasil CSV", "button secondary"
    )
    html += ui.panel(
        "Riwayat penyesuaian",
        [
            "Tanggal / operasi",
            "Produk / gudang",
            "Kuantitas / nilai",
            "Referensi / tag",
            "Penugasan saat posting",
            "Status / snapshot",
        ],
        [
            [
                v.link("/inventory/operations/" + x["id"], x["effective_date"]),
                v.h(x["sku"] + " · " + x["product_name"] + " / " + x["warehouse"]),
                v.h(x["direction"])
                + " "
                + ui.quantity(x["quantity_milli"])
                + " / "
                + ac.amount_display(x["value_minor"]),
                v.h(x["reference"] + " / " + x["tags"]),
                v.h(x["responsible_name"] + " / " + x["performed_by_name"]),
                v.h(x["status"] + " / " + x["metadata_state"]),
            ]
            for x in page.items
        ],
    )
    return ui.UIResult("Penyesuaian stok", html + history.pager(path, params, page), "Inventori")
