"""Prospective successor agreements and auditable close/cancel/reopen lifecycles."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import approvals, goods_units, inventory, trade
from . import goods_agreements as agreement
from . import goods_contracts as model
from . import goods_execution as execution
from .db import audit, now, transaction, uid
from .goods_allocation import _cumulative
from .security import require_role


def preview(conn: sqlite3.Connection, identity: str) -> dict[str, Any]:
    ids = agreement.nodes(conn, identity)
    current = {
        "root_id": ids[0],
        "contracts": [execution.state(conn, x) for x in ids],
        "advances": agreement.advances(conn, identity),
        "gross_minor": agreement.gross(conn, identity),
        "status": agreement.status(conn, identity),
        "latest_date": agreement.latest_date(conn, identity),
        "dependency_hash": approvals.dependencies(conn),
    }
    return {**current, "state_hash": ac.canonical(current)}


def _date(conn: sqlite3.Connection, identity: str, data: dict[str, Any]) -> tuple[str, str]:
    effective = ac.iso_date(data.get("date"))
    ac.assert_open(conn, effective)
    if effective < agreement.latest_date(conn, identity):
        raise ac.ValidationError("Tanggal perubahan sebelum histori terkait agreement.")
    return effective, ac.text(data.get("reason") or "", "Alasan perubahan", 500)


def _cancel_unused(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, effective: str, reason: str, key: str
) -> None:
    for stage in model.get(conn, identity)["stages"]:
        if stage["kind"] == "dp" or stage["cancelled_date"]:
            continue
        active = conn.execute(
            "SELECT 1 FROM goods_stage_executions e LEFT JOIN goods_execution_voids v ON v.execution_id=e.id WHERE e.stage_id=? AND v.execution_id IS NULL",
            (stage["id"],),
        ).fetchone()
        if not active:
            execution.cancel_stage(
                conn,
                actor,
                stage["id"],
                {"date": effective, "reason": reason},
                execution._key(identity, key, stage["id"]),
            )


def amend(conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    allowed = {
        "date",
        "reason",
        "expected_state_hash",
        "lines",
        "description",
        "reference",
        "sales_person",
        "tag_ids",
        "custom_fields",
    }
    if not isinstance(data, dict) or set(data) - allowed:
        raise ac.ValidationError("Field revisi kontrak tidak didukung; perusahaan mengikuti sesi.")
    payload = {"contract_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "goods.amend", key, payload):
            return previous
        agreement.assert_open(conn, identity)
        before = preview(conn, identity)
        if data.get("expected_state_hash") != before["state_hash"]:
            raise ac.ValidationError("Agreement/data berubah; pratinjau revisi ulang.")
        if (
            identity != agreement.nodes(conn, identity)[-1]
            or conn.execute(
                "SELECT 1 FROM goods_amendments WHERE parent_contract_id=?", (identity,)
            ).fetchone()
        ):
            raise ac.ValidationError(
                "Revisi sisa dilakukan pada kontrak penerus terbaru yang belum diserahkan."
            )
        effective, reason = _date(conn, identity, data)
        current = execution.state(conn, identity)
        contract = current["contract"]
        raw = data.get("lines")
        if (
            not isinstance(raw, list)
            or len(raw) != len(contract["lines"])
            or any(not isinstance(x, dict) for x in raw)
        ):
            raise ac.ValidationError("Revisi harus menyatakan sisa baru setiap rincian kontrak.")
        entered = {x.get("line_id"): x for x in raw if isinstance(x.get("line_id"), str)}
        if len(entered) != len(raw) or set(entered) != {x["id"] for x in contract["lines"]}:
            raise ac.ValidationError("Rincian revisi duplikat atau bukan milik versi perusahaan aktif.")
        new_lines, limits, rows = [], [], []
        for line in contract["lines"]:
            request = entered[line["id"]]
            if set(request) - {"line_id", "quantity", "unit", "price", "tax_rate", "tax_id", "warehouse_id"}:
                raise ac.ValidationError("Field rincian revisi tidak didukung.")
            supplied = inventory.parse_quantity(request.get("quantity"), allow_zero=True)
            if supplied:
                quantity, unit, _, _ = goods_units.resolve(
                    line["snapshot"], request["quantity"], request.get("unit")
                )
            else:
                _, unit, _, _ = goods_units.resolve(line["snapshot"], "1", request.get("unit"))
                quantity = 0
            fulfilled = sum(
                x["quantity_milli"]
                for x in current["deliveries"]
                if x["order_line_id"] == line["order_line_id"]
            )
            limits.append((line["id"], fulfilled))
            price = ac.money(request.get("price"), positive=False)
            old_net = _cumulative(line["net_minor"], fulfilled, line["quantity_milli"])
            old_tax = _cumulative(line["tax_minor"], fulfilled, line["quantity_milli"])
            rows.append(
                {
                    "line_id": line["id"],
                    "sku": line["snapshot"]["product"]["sku"],
                    "name": line["snapshot"]["product"]["name"],
                    "original_quantity_milli": line["quantity_milli"],
                    "locked_quantity_milli": fulfilled,
                    "retained_net_minor": old_net,
                    "retained_tax_minor": old_tax,
                    "new_quantity_milli": quantity,
                    "input_quantity": str(request["quantity"]),
                    "input_unit": unit,
                    "new_price_minor": price,
                }
            )
            if quantity:
                product = conn.execute(
                    "SELECT unit FROM products WHERE id=?", (line["product_id"],)
                ).fetchone()
                if not product or product[0] != line["snapshot"]["product"]["unit"]:
                    raise ac.ValidationError(
                        "Satuan dasar master berubah dari snapshot; basis revisi sisa tidak boleh ditebak."
                    )
                new_lines.append(
                    {
                        "product_id": line["product_id"],
                        "quantity": execution._decimal(quantity, 1000),
                        "price": execution._decimal(price),
                        "tax_rate": request.get(
                            "tax_rate", execution._decimal(line["snapshot"]["tax_basis_points"])
                        ),
                        "tax_id": request.get("tax_id") or None,
                        "warehouse_id": request.get("warehouse_id") or line["snapshot"].get("warehouse_id"),
                    }
                )
        successor, order = None, None
        if new_lines:
            name = ac.text(
                data.get("description") or contract["description"][:470] + " · revisi sisa",
                "Nama penerus",
                500,
            )
            source_metadata = contract["source"]["metadata"]
            order = trade.create_document(
                conn,
                actor,
                {
                    "side": "sale",
                    "kind": "order",
                    "date": effective,
                    "due_date": max(effective, contract["source"].get("due_date") or effective),
                    "contact_id": contract["source"]["contact_id"],
                    "description": name,
                    "reference": data.get("reference") or contract["number"] + " · revisi",
                    "sales_person": data.get("sales_person", source_metadata.get("sales_person", "")),
                    "tag_ids": data.get("tag_ids", source_metadata.get("tag_ids", [])),
                    "custom_fields": data.get("custom_fields", {}),
                    "tax_inclusive": False,
                    "lines": new_lines,
                },
                execution._key(identity, key, "new-order"),
            )
            successor = model.create(
                conn,
                actor,
                {"order_id": order, "date": effective, "description": name},
                execution._key(identity, key, "new-contract"),
            )
        if order:
            calculated = iter(trade.get_document(conn, order)["lines"])
            for row in rows:
                if row["new_quantity_milli"]:
                    source_line = next(calculated)
                    row.update(new_net_minor=source_line["net_minor"], new_tax_minor=source_line["tax_minor"])
                else:
                    row.update(new_net_minor=0, new_tax_minor=0)
        else:
            for row in rows:
                row.update(new_net_minor=0, new_tax_minor=0)
        amendment = uid()
        snapshot = {
            "root_id": before["root_id"],
            "old_gross_minor": before["gross_minor"],
            "new_gross_minor": before["gross_minor"]
            - contract["gross_minor"]
            + sum(x["retained_net_minor"] + x["retained_tax_minor"] for x in rows)
            + (model.get(conn, successor)["gross_minor"] if successor else 0),
            "rows": rows,
            "new_contract_number": model.get(conn, successor)["number"] if successor else None,
            "new_order_number": trade.get_document(conn, order)["number"] if order else None,
        }
        # Parent and child are persisted together before exposing a new root view.
        conn.execute(
            "INSERT INTO goods_amendments VALUES(?,?,?,?,?,?,?,?,?)",
            (
                amendment,
                identity,
                successor,
                effective,
                reason,
                before["state_hash"],
                json.dumps(snapshot, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for line_id, quantity in limits:
            conn.execute(
                "INSERT INTO goods_fulfillment_limits VALUES(?,?,?,?,?)",
                (uid(), line_id, amendment, None, quantity),
            )
        _cancel_unused(conn, actor, identity, effective, "Revisi sisa: " + reason[:450], key)
        total = agreement.gross(conn, identity)
        if total > ac.MAX_MINOR:
            raise ac.ValidationError("Plafon seluruh agreement melebihi batas nominal yang didukung.")
        if agreement.cash_exposure(conn, identity) > total:
            raise ac.ValidationError(
                "Plafon baru di bawah cash DP neto; refund/unapply yang diperlukan dahulu."
            )
        # Snapshot is immutable; insert complete before/after in one statement.
        # Gross after is derivable from retained prefixes and the successor source.
        audit(
            conn,
            actor["id"],
            "goods.agreement.amended",
            "goods_contract",
            identity,
            {
                "amendment_id": amendment,
                "successor_id": successor,
                "old_gross_minor": before["gross_minor"],
                "new_gross_minor": total,
                "posting": False,
            },
        )
        ac.remember(conn, actor, "goods.amend", key, payload, amendment)
        return amendment


def transition(
    conn: sqlite3.Connection, actor: sqlite3.Row, identity: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor, "admin")
    model._fields(data, {"kind", "date", "reason", "expected_state_hash"})
    payload = {"contract_id": identity, **data}
    with transaction(conn):
        if previous := ac.replay(conn, actor, "goods.agreement.transition", key, payload):
            return previous
        before = preview(conn, identity)
        if data.get("expected_state_hash") != before["state_hash"]:
            raise ac.ValidationError("Agreement berubah; pratinjau lifecycle ulang.")
        kind = data.get("kind")
        if kind not in {"close", "cancel", "reopen"}:
            raise ac.ValidationError("Pilih tutup, batalkan sisa, atau buka kembali.")
        effective, reason = _date(conn, identity, data)
        was_open = before["status"]["kind"] == "reopen"
        if (kind == "reopen") == was_open:
            raise ac.ValidationError("Transisi tidak sesuai status agreement kini.")
        ids = agreement.nodes(conn, identity)
        event = uid()
        limits = []
        if kind != "reopen":
            for contract in ids:
                current = execution.state(conn, contract)
                _cancel_unused(conn, actor, contract, effective, "Penutupan: " + reason[:450], key)
                if kind == "cancel":
                    for line in current["contract"]["lines"]:
                        fulfilled = sum(
                            x["quantity_milli"]
                            for x in current["deliveries"]
                            if x["order_line_id"] == line["order_line_id"]
                        )
                        limits.append(
                            {
                                "line_id": line["id"],
                                "contract_id": contract,
                                "sku": line["snapshot"]["product"]["sku"],
                                "old_cap_milli": line["fulfillment_cap_milli"],
                                "new_cap_milli": fulfilled,
                                "new_net_minor": _cumulative(
                                    line["net_minor"], fulfilled, line["quantity_milli"]
                                ),
                                "new_tax_minor": _cumulative(
                                    line["tax_minor"], fulfilled, line["quantity_milli"]
                                ),
                            }
                        )
        new_gross = (
            sum(x["new_net_minor"] + x["new_tax_minor"] for x in limits)
            if kind == "cancel"
            else agreement.gross(conn, identity)
        )
        root = before["root_id"]
        sequence = before["status"]["sequence"] + 1
        snapshot = {
            "root_id": root,
            "old_status": before["status"]["kind"],
            "old_gross_minor": before["gross_minor"],
            "new_gross_minor": new_gross,
            "contracts": ids,
            "dp_available_minor": sum(x["available_minor"] for x in agreement.advances(conn, identity)),
            "limit_changes": limits,
        }
        conn.execute(
            "INSERT INTO goods_agreement_events VALUES(?,?,?,?,?,?,?,?,?)",
            (
                event,
                root,
                sequence,
                kind,
                effective,
                reason,
                json.dumps(snapshot, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        for limit in limits:
            conn.execute(
                "INSERT INTO goods_fulfillment_limits VALUES(?,?,?,?,?)",
                (uid(), limit["line_id"], None, event, limit["new_cap_milli"]),
            )
        if kind != "reopen":
            for contract in ids:
                current = execution.state(conn, contract)
                for line in current["contract"]["lines"]:
                    billed = sum(
                        x["quantity_milli"]
                        for x in current["allocations"]
                        if x["contract_line_id"] == line["id"]
                    )
                    if billed != line["fulfillment_cap_milli"]:
                        raise ac.ValidationError(
                            "Sisa belum diselesaikan: tagih pengiriman terposting atau batalkan sisa belum dipenuhi dahulu."
                        )
                for invoice in conn.execute(
                    "SELECT d.id FROM goods_stage_invoices i JOIN goods_stage_executions e ON e.id=i.execution_id JOIN goods_stages s ON s.id=e.stage_id JOIN trade_documents d ON d.id=i.invoice_id WHERE s.contract_id=? AND d.status='posted'",
                    (contract,),
                ):
                    if trade.open_amount(conn, invoice[0]) != 0:
                        raise ac.ValidationError(
                            "Selesaikan piutang/kredit invoice sebelum penutupan agreement."
                        )
            if any(x["available_minor"] for x in agreement.advances(conn, identity)):
                raise ac.ValidationError("DP belum diterapkan/refund; penutupan tidak menghapus liabilitas.")
            if agreement.cash_exposure(conn, identity) > new_gross:
                raise ac.ValidationError(
                    "Cash agreement melebihi plafon sesudah pembatalan; selesaikan refund dahulu."
                )
        audit(
            conn,
            actor["id"],
            "goods.agreement." + kind,
            "goods_contract",
            root,
            {"event_id": event, "reason": reason, "posting": False},
        )
        ac.remember(conn, actor, "goods.agreement.transition", key, payload, event)
        return event


def quote(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    identity: str,
    data: dict[str, Any],
    key: str,
    *,
    amendment: bool,
) -> dict[str, Any]:
    """Trusted full validation preview; all prospective rows and counters roll back."""
    require_role(actor, "admin")

    def simulate() -> dict[str, Any]:
        result = (
            amend(conn, actor, identity, data, key)
            if amendment
            else transition(conn, actor, identity, data, key)
        )
        table = "goods_amendments" if amendment else "goods_agreement_events"
        record = conn.execute("SELECT snapshot_json FROM " + table + " WHERE id=?", (result,)).fetchone()  # noqa: S608 — fixed allowlist
        return json.loads(record[0])

    result, _, _ = approvals._probe(conn, {"transport": "goods_lifecycle_preview"}, simulate)
    return result
