"""Preview/confirm prospective amendment and auditable agreement lifecycle."""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from . import accounting as ac
from . import business_policy, configuration
from . import goods_agreements as agreement
from . import goods_contracts as model
from . import goods_lifecycle as lifecycle
from . import operations_ui as ui
from . import views as v
from .security import require_role

WARNING = "Revisi berlaku pada sisa belum dikirim. Pengiriman/invoice lama tetap memakai basis aslinya. Order penerus dan batas versi lama dicatat bersama tanpa jurnal baru. Tutup/batalkan tidak menghapus piutang atau DP; buka kembali sebelum koreksi keuangan setelah penutupan."


def review(snapshot: dict[str, Any]) -> str:
    html = ui.panel(
        "Perubahan agreement — nonposting",
        [
            "Plafon bruto sebelum",
            "Plafon bruto sesudah",
            "Kontrak penerus (nomor pratinjau)",
            "Order penerus (nomor pratinjau)",
        ],
        [
            [
                ac.amount_display(snapshot["old_gross_minor"]),
                ac.amount_display(snapshot["new_gross_minor"]),
                v.h(snapshot.get("new_contract_number") or "Tidak ada"),
                v.h(snapshot.get("new_order_number") or "Tidak ada"),
            ]
        ],
    )
    if snapshot.get("rows"):
        html += ui.panel(
            "Bagian lama terkunci dan sisa baru",
            [
                "Produk snapshot",
                "Qty lama",
                "Qty terkunci",
                "Bersih lama dipertahankan",
                "Pajak lama",
                "Qty sisa baru dasar",
                "Harga baru dasar",
                "Bersih sisa baru",
                "Pajak sisa baru",
            ],
            [
                [
                    v.h(x["sku"] + " · " + x["name"]),
                    ui.quantity(x["original_quantity_milli"]),
                    ui.quantity(x["locked_quantity_milli"]),
                    ac.amount_display(x["retained_net_minor"]),
                    ac.amount_display(x["retained_tax_minor"]),
                    ui.quantity(x["new_quantity_milli"]),
                    ac.amount_display(x["new_price_minor"]),
                    ac.amount_display(x["new_net_minor"]),
                    ac.amount_display(x["new_tax_minor"]),
                ]
                for x in snapshot["rows"]
            ],
        )
    if snapshot.get("limit_changes"):
        html += ui.panel(
            "Batas setelah pembatalan sisa — seluruh versi",
            ["Produk", "Batas sebelum", "Batas sesudah", "Bersih dipertahankan", "Pajak dipertahankan"],
            [
                [
                    v.h(x["sku"]),
                    ui.quantity(x["old_cap_milli"]),
                    ui.quantity(x["new_cap_milli"]),
                    ac.amount_display(x["new_net_minor"]),
                    ac.amount_display(x["new_tax_minor"]),
                ]
                for x in snapshot["limit_changes"]
            ],
        )
    return (
        html
        + "<p>Nomor penerus pada pratinjau belum disimpan. Konfirmasi mengulang validasi sumber, hak, tanggal dan cash. Tidak ada jurnal/counter yang ditinggalkan oleh pratinjau.</p>"
    )


def _payload(values: dict[str, Any], item: dict[str, Any], amendment: bool) -> dict[str, Any]:
    data = {name: values.get(name) for name in ("date", "reason", "expected_state_hash")}
    if amendment:
        metadata = ui._editor_metadata(values)
        data.update(
            {
                name: metadata.get(name)
                for name in ("description", "reference", "sales_person", "tag_ids", "custom_fields")
            }
        )
        data["lines"] = [
            {
                "line_id": line["id"],
                "quantity": values.get("quantity_" + line["id"]),
                "unit": values.get("unit_" + line["id"]),
                "price": values.get("price_" + line["id"]),
                "tax_rate": values.get("tax_" + line["id"], "0"),
                "tax_id": values.get("taxid_" + line["id"], ""),
                "warehouse_id": values.get("warehouse_" + line["id"], ""),
            }
            for line in item["lines"]
        ]
    else:
        data["kind"] = values.get("kind")
    return data


def dispatch(
    conn: sqlite3.Connection,
    path: str,
    params: dict[str, str],
    actor: sqlite3.Row,
    csrf: str,
    method: str,
    values: dict[str, Any],
) -> ui.UIResult | None:
    match = re.fullmatch(r"/goods-contracts/([^/]+)/(amend|lifecycle)", path)
    if not match:
        return None
    business_policy._no_tenant(params)
    business_policy._no_tenant(values)
    require_role(actor, "admin")
    identity, action = match.groups()
    item = model.get(conn, identity)
    amendment = action == "amend"
    target = "/goods-contracts/" + identity
    current = lifecycle.preview(conn, identity)
    data, error, quoted = dict(values), "", None
    if method == "GET":
        data, replay = ui._intent(conn, path, params, actor, target)
        if replay:
            return replay
        queued = conn.execute(
            "SELECT request_id FROM approval_request_keys WHERE actor_id=? AND key=?",
            (actor["id"], data["key"]),
        ).fetchone()
        if queued:
            return ui.UIResult(redirect="/approvals/" + queued[0])
        data["expected_state_hash"] = current["state_hash"]
    elif method == "POST":
        try:
            payload = _payload(values, item, amendment)
            if values.get("operation") == "preview":
                payload["expected_state_hash"] = data["expected_state_hash"] = current["state_hash"]
                quoted = lifecycle.quote(
                    conn, actor, identity, payload, str(values.get("key", "")), amendment=amendment
                )
                data["preview_payload_hash"] = ac.canonical(payload)
            elif values.get("operation") == "commit":
                if values.get("preview_payload_hash") and values["preview_payload_hash"] != ac.canonical(
                    payload
                ):
                    raise ac.ValidationError(
                        "Isi form berubah setelah pratinjau; pratinjau ulang sebelum konfirmasi."
                    )
                operation = lifecycle.amend if amendment else lifecycle.transition
                operation(conn, actor, identity, payload, str(values.get("key", "")))
                return ui.UIResult(redirect=target)
            else:
                raise ac.ValidationError("Pratinjau perubahan dahulu.")
        except ac.ValidationError as exc:
            error = str(exc)
    else:
        return ui.UIResult(status="405 Method Not Allowed", headers=[("Allow", "GET, POST")])
    fields = (
        '<div class="form-grid">'
        + ui.entry(
            "Tanggal perubahan", "date", data, max(date.today().isoformat(), current["latest_date"]), "date"
        )
        + ui.entry("Alasan perubahan", "reason", data)
    )
    if amendment:
        fields += ui.entry(
            "Nama kontrak penerus",
            "description",
            data,
            item["description"][:470] + " · revisi sisa",
            required=False,
        )
        fields += "</div>"
        deliveries = (
            current["contracts"][-1]["deliveries"] if agreement.nodes(conn, identity)[-1] == identity else []
        )
        taxes = [
            (x["id"], x["name"])
            for x in configuration.list_records(conn, "tax")
            if x["attributes"]["scope"] in {"sale", "both"}
        ]
        for line in item["lines"]:
            snapshot = line["snapshot"]
            fulfilled = sum(
                x["quantity_milli"] for x in deliveries if x["order_line_id"] == line["order_line_id"]
            )
            fields += (
                '<fieldset class="panel editor"><legend>'
                + v.h(snapshot["product"]["sku"] + " · " + snapshot["product"]["name"])
                + "</legend><p>Sudah dikirim dan terkunci: "
                + ui.quantity(fulfilled)
                + " "
                + v.h(snapshot["product"]["unit"])
                + ". Basis original: "
                + ui.quantity(line["quantity_milli"])
                + '.</p><div class="form-grid">'
            )
            suffix = line["id"]
            fields += ui.entry(
                "Qty sisa baru (0 membatalkan sisa)",
                "quantity_" + suffix,
                data,
                ui.quantity(max(0, line["fulfillment_cap_milli"] - fulfilled)),
                "number",
                extra='min="0" step="0.001"',
            )
            fields += ui.choose(
                "Satuan input sisa",
                "unit_" + suffix,
                [
                    (snapshot["product"]["unit"], snapshot["product"]["unit"]),
                    *[(x["unit_name"], x["unit_name"]) for x in snapshot["unit_conversions"]],
                ],
                data,
                default=snapshot["product"]["unit"],
            )
            fields += ui.entry(
                "Harga baru per unit dasar",
                "price_" + suffix,
                data,
                ui.dec(snapshot["unit_price_minor"]),
                "number",
                extra='min="0" step="0.01"',
            )
            fields += ui.entry(
                "Pajak manual sisa (%) / 0 bila pilih konfigurasi",
                "tax_" + suffix,
                data,
                ui.dec(snapshot["tax_basis_points"]),
                "number",
                extra='min="0" max="100" step="0.01"',
            )
            fields += ui.choose(
                "Pajak konfigurasi sisa (opsional)", "taxid_" + suffix, taxes, data, required=False
            )
            fields += ui.choose(
                "Gudang sisa (opsional, mengikuti sumber)",
                "warehouse_" + suffix,
                ui.options(conn, "warehouses"),
                data,
                default=snapshot.get("warehouse_id") or "",
                required=False,
            )
            fields += "</div></fieldset>"
        fields += ui.entry(
            "Referensi penerus", "reference", data, item["number"] + " · revisi", required=False
        ) + ui.entry(
            "Sales penerus",
            "sales_person",
            data,
            item["source"]["metadata"].get("sales_person", ""),
            required=False,
        )
        fields += ui._tag_fields(
            conn, data, item["source"]["metadata"].get("tag_ids", [])
        ) + ui._configuration_inputs(conn, "order", data, common=False)
    else:
        choices = (
            [
                ("close", "Tutup — seluruh pemenuhan dan saldo selesai"),
                ("cancel", "Batalkan sisa belum dipenuhi & tutup"),
            ]
            if current["status"]["kind"] == "reopen"
            else [("reopen", "Buka kembali untuk koreksi audit")]
        )
        fields += ui.choose("Tindakan agreement", "kind", choices, data, default=choices[0][0]) + "</div>"
    fields += (
        '<input type="hidden" name="expected_state_hash" value="'
        + v.h(data.get("expected_state_hash", ""))
        + '"><button class="button secondary" type="submit" name="operation" value="preview">Pratinjau perubahan</button>'
    )
    if quoted:
        fields += (
            '<input type="hidden" name="preview_payload_hash" value="'
            + v.h(data["preview_payload_hash"])
            + '">'
        )
        fields += review(quoted)
    result = ui.form(
        "Revisi sisa kontrak barang" if amendment else "Lifecycle agreement barang",
        WARNING,
        csrf,
        path,
        fields,
        data,
        target,
        "Konfirmasi perubahan",
        error,
    )
    result.content = result.content.replace(
        'type="submit">Konfirmasi perubahan',
        'name="operation" value="commit" type="submit"'
        + ("" if quoted else " disabled")
        + ">Konfirmasi perubahan",
    )
    result.current = "Penagihan bertahap"
    return result
