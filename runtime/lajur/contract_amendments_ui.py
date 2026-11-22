"""Owner amendment editor; failed/stale drafts keep their original guard values."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, timedelta
from typing import Any

from . import accounting as ac
from . import business_policy, configuration, progress_billing
from . import contract_amendments as amendments
from . import operations_ui as ui
from . import views as v
from .security import require_role


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    match = re.fullmatch(r"/contracts/([^/]+)/amend", path)
    if not match:
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    require_role(actor, "admin")
    contract = progress_billing.get_contract(conn, match[1])
    target = "/contracts/" + contract["id"]
    error = ""
    if method == "GET":
        data, prior = ui._intent(conn, path, params, actor, target)
        if prior:
            return prior
    else:
        data = dict(values)
        payload = {key: values.get(key) for key in ["revision", "state_hash", "date", "reason"]}
        payload["limits"] = [
            {"line_id": line["id"], "amount": values["limit_" + line["id"]]}
            for line in contract["lines"]
            if values.get("limit_" + line["id"], "") != ""
        ]
        if values.get("new_product_id") or values.get("new_amount") or values.get("new_tax_id"):
            payload["new_lines"] = [
                {
                    "product_id": values.get("new_product_id"),
                    "amount": values.get("new_amount"),
                    "tax_rate": values.get("new_tax_rate", "0"),
                    "tax_id": values.get("new_tax_id", ""),
                }
            ]
        try:
            amendments.amend(conn, actor, contract["id"], payload, str(values.get("key", "")))
            return ui.UIResult(redirect=target)
        except ac.ValidationError as exc:
            error = str(exc)
    defaults = [date.today().isoformat(), amendments.latest_date(conn, contract)]
    lock = conn.execute("SELECT lock_date FROM company WHERE id=1").fetchone()[0]
    if lock:
        try:
            defaults.append((date.fromisoformat(lock) + timedelta(days=1)).isoformat())
        except OverflowError:
            raise ac.ValidationError("Tidak ada tanggal terbuka; periksa lock perusahaan.") from None
    fields = "<p>Revisi nonposting, tanpa mengubah invoice/jurnal lama. Plafon tidak boleh di bawah rencana aktif/earned atau kewajiban DP.0 hanya untuk rincian tanpa kewajiban. Produk, akun, tarif dan pihak existing tetap snapshot. Final lama tetap milik versi lama; final baru memakai sisa versi baru.</p>"
    fields += (
        '<input type="hidden" name="revision" value="'
        + v.h(data.get("revision", contract["revision"]))
        + '"><input type="hidden" name="state_hash" value="'
        + v.h(data.get("state_hash", amendments.state_hash(contract)))
        + '">'
    )
    fields += ui.entry("Tanggal revisi", "date", data, max(defaults), "date") + ui.entry(
        "Alasan perubahan", "reason", data
    )
    fields += '<fieldset class="panel editor"><legend>Plafon bersih rincian existing</legend>'
    for line in contract["lines"]:
        fields += ui.entry(
            line["snapshot"]["name"]
            + " · rencana "
            + ac.amount_display(line["planned_minor"])
            + " · earned "
            + ac.amount_display(line["earned_minor"]),
            "limit_" + line["id"],
            data,
            ui.dec(line["net_minor"]),
            "number",
            extra='min="0" step="0.01"',
        )
    fields += '</fieldset><fieldset class="panel editor"><legend>Tambah satu jasa pada revisi ini (opsional)</legend><p>Tambah lagi melalui revisi berikutnya; total maksimal50rincian termasuk histori. Tarif manual isi0 jika memilih pajak konfigurasi.</p>'
    products = [
        (row["id"], row["sku"] + " · " + row["name"])
        for row in conn.execute(
            "SELECT p.id,p.sku,p.name FROM products p WHERE NOT EXISTS(SELECT 1 FROM inventory_items i WHERE i.product_id=p.id) AND NOT EXISTS(SELECT 1 FROM inventory_bundle_versions b WHERE b.product_id=p.id) ORDER BY p.name,p.id"
        )
        if configuration.master_is_active(conn, "products", row["id"])
    ]
    fields += ui.choose("Jasa tambahan", "new_product_id", products, data, required=False)
    fields += ui.entry(
        "Nilai bersih jasa tambahan",
        "new_amount",
        data,
        type_="number",
        required=False,
        extra='min="0.01" step="0.01"',
    )
    fields += ui.entry(
        "Tarif manual jasa tambahan (%)",
        "new_tax_rate",
        data,
        "0",
        "number",
        required=False,
        extra='min="0" max="100" step="0.01"',
    )
    fields += ui.choose(
        "Pajak konfigurasi jasa tambahan",
        "new_tax_id",
        [
            (r["id"], r["name"])
            for r in configuration.list_records(conn, "tax")
            if r["attributes"]["scope"] in {"sale", "both"}
        ],
        data,
        required=False,
    )
    fields += (
        "</fieldset><p>Jika versi/rencana/pembayaran berubah, server menolak revisi. "
        + v.link(path, "Mulai ulang draf dengan data terbaru")
        + ".</p>"
    )
    return ui.form(
        "Revisi plafon kontrak",
        contract["number"] + " · versi " + str(contract["revision"]),
        csrf,
        path,
        fields,
        data,
        target,
        "Simpan revisi tanpa jurnal",
        error,
    )
