"""Immutable service contract detail and bounded per-line earned/tax allocation.

Old single-line contracts are read from their original frozen snapshots. Metadata
can be materialized on a new authorized write; no financial replay/recalculation.
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from typing import Any

from . import accounting as ac
from . import commerce_policy, configuration, inventory, trade
from .db import audit, uid


def parse(conn: sqlite3.Connection, data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = data.get("lines")
    if raw is None:
        raw = [{k: data.get(k) for k in ["product_id", "amount", "tax_rate", "tax_id"]}]
    elif any(data.get(k) not in (None, "") for k in ["product_id", "amount", "tax_rate", "tax_id"]):
        raise ac.ValidationError("Pilih input satu jasa atau multirincian, bukan keduanya.")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 50:
        raise ac.ValidationError("Kontrak memerlukan1–50 rincian jasa.")
    result = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict) or set(item) - {"product_id", "amount", "tax_rate", "tax_id"}:
            raise ac.ValidationError("Field rincian kontrak tidak didukung.")
        product = conn.execute("SELECT * FROM products WHERE id=?", (item.get("product_id"),)).fetchone()
        if not product or inventory.is_stock(conn, product["id"]) or inventory.is_bundle(conn, product["id"]):
            raise ac.ValidationError(
                "Rincian kontrak fixed-fee memakai jasa, bukan stok/paket. Barang memakai alur pengiriman terpisah."
            )
        if product["id"] in seen:
            raise ac.ValidationError("Gabungkan nilai produk jasa yang sama dalam satu rincian kontrak.")
        seen.add(product["id"])
        configuration.assert_master_active(conn, "products", product["id"])
        ac.account(conn, product["revenue_account_id"], "revenue")
        net = ac.money(item.get("amount"))
        selected = (
            commerce_policy.resolve_line_tax(conn, "sale", item, {}, net) if item.get("tax_id") else None
        )
        snapshot = dict(product)
        if selected:
            snapshot["_contract_tax"] = selected
        result.append(
            {
                "id": uid(),
                "product_id": product["id"],
                "net_minor": net,
                "tax_basis_points": selected["basis_points_display"]
                if selected
                else trade._rate(item.get("tax_rate", "0")),
                "revenue_account_id": product["revenue_account_id"],
                "tax_account_id": selected["account_id"] if selected else trade._special(conn, "tax_output"),
                "snapshot": snapshot,
            }
        )
    if sum(line["net_minor"] + tax_total(line, line["net_minor"]) for line in result) > ac.MAX_MINOR:
        raise ac.ValidationError("Total kontrak melewati batas nominal.")
    return result


def tax_total(line: dict[str, Any], net: int) -> int:
    frozen = line["snapshot"].get("_contract_tax")
    if frozen:
        rate_scaled = int(Decimal(frozen["rate"]) * 10000)
        return trade._round(net * rate_scaled, 1000000)
    return trade._round(net * line["tax_basis_points"], 10000)


def tax_label(line: dict[str, Any]) -> str:
    frozen = line["snapshot"].get("_contract_tax")
    if frozen:
        return (
            frozen["configuration"]["name"]
            + " · v"
            + str(frozen["configuration"]["revision"])
            + " · "
            + frozen["rate"]
            + "%"
        )
    return _decimal(line["tax_basis_points"]) + "% manual"


def insert(
    conn: sqlite3.Connection, contract_id: str, lines: list[dict[str, Any]], start_sequence: int = 0
) -> None:
    for index, line in enumerate(lines):
        conn.execute(
            "INSERT INTO progress_contract_lines VALUES(?,?,?,?,?,?,?,?,?)",
            (
                line["id"],
                contract_id,
                index + 1 + start_sequence,
                line["product_id"],
                line["net_minor"],
                line["tax_basis_points"],
                line["revenue_account_id"],
                line["tax_account_id"],
                json.dumps(line["snapshot"], sort_keys=True),
            ),
        )


def read(conn: sqlite3.Connection, contract: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM progress_contract_lines WHERE contract_id=? ORDER BY sequence", (contract["id"],)
        )
    ]
    if rows:
        from .contract_amendments import effective_limits

        limits, introduced = effective_limits(conn, contract["id"])
        return [
            {
                **row,
                "original_net_minor": row["net_minor"],
                "net_minor": limits.get(row["id"], row["net_minor"]),
                "introduced_revision": introduced.get(row["id"], 0),
                "snapshot": json.loads(row["snapshot_json"]),
                "legacy": False,
            }
            for row in rows
        ]
    snapshot = contract["snapshot"]
    return [
        {
            "id": contract["id"] + ":line1",
            "contract_id": contract["id"],
            "sequence": 1,
            "product_id": contract["product_id"],
            "net_minor": contract["net_minor"],
            "original_net_minor": contract["net_minor"],
            "introduced_revision": 0,
            "tax_basis_points": contract["tax_basis_points"],
            "revenue_account_id": snapshot["revenue_account_id"],
            "tax_account_id": snapshot["tax_account_id"],
            "snapshot": snapshot["product"],
            "legacy": True,
        }
    ]


def enrich(conn: sqlite3.Connection, contract: dict[str, Any]) -> None:
    lines = read(conn, contract)
    by_id = {line["id"]: line for line in lines}
    for line in lines:
        line.update(planned_minor=0, earned_minor=0, earned_tax_minor=0)
    for stage in contract["stages"]:
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM progress_stage_lines WHERE stage_id=? ORDER BY line_id", (stage["id"],)
            )
        ]
        if not rows and stage["kind"] != "dp" and lines[0]["legacy"]:
            rows = [
                {"stage_id": stage["id"], "line_id": lines[0]["id"], "amount_minor": stage["amount_minor"]}
            ]
        rows.sort(key=lambda allocation: by_id[allocation["line_id"]]["sequence"])
        stage["allocations"] = rows
        for allocation in rows:
            line = by_id[allocation["line_id"]]
            if not stage["void_date"]:
                line["planned_minor"] += allocation["amount_minor"]
            if stage["invoice"] and stage["invoice"]["status"] == "posted":
                line["earned_minor"] += allocation["amount_minor"]
                saved = conn.execute(
                    "SELECT l.tax_minor FROM progress_issue_lines i JOIN trade_lines l ON l.id=i.invoice_line_id WHERE i.stage_id=? AND i.line_id=?",
                    (stage["id"], line["id"]),
                ).fetchone()
                if saved:
                    line["earned_tax_minor"] += saved[0]
                elif line["legacy"]:
                    line["earned_tax_minor"] += stage["invoice"]["tax_minor"]
                else:
                    raise ac.ValidationError(
                        "Relasi pajak rincian tahap hilang; posting ditutup untuk pemeriksaan."
                    )
    for line in lines:
        line["remaining_plan_minor"] = line["net_minor"] - line["planned_minor"]
    contract["lines"] = lines
    contract["gross_minor"] = sum(line["net_minor"] + tax_total(line, line["net_minor"]) for line in lines)


def materialize_legacy(conn: sqlite3.Connection, actor: sqlite3.Row, contract: dict[str, Any]) -> None:
    if not contract["lines"][0]["legacy"]:
        return
    insert(conn, contract["id"], contract["lines"])
    for stage in contract["stages"]:
        for allocation in stage["allocations"]:
            conn.execute(
                "INSERT INTO progress_stage_lines VALUES(?,?,?)",
                (stage["id"], allocation["line_id"], allocation["amount_minor"]),
            )
            if stage["invoice"]:
                old = conn.execute(
                    "SELECT * FROM trade_lines WHERE trade_document_id=? ORDER BY rowid",
                    (stage["invoice"]["id"],),
                ).fetchall()
                if (
                    len(old) != 1
                    or old[0]["product_id"] != contract["product_id"]
                    or old[0]["net_minor"] != stage["amount_minor"]
                ):
                    raise ac.ValidationError(
                        "Histori kontrak lama tidak sesuai kontrak satu jasa; tidak merekonstruksi otomatis."
                    )
                conn.execute(
                    "INSERT INTO progress_issue_lines VALUES(?,?,?)",
                    (stage["id"], allocation["line_id"], old[0]["id"]),
                )
    audit(
        conn,
        actor["id"],
        "progress.legacy_metadata",
        "progress_contract",
        contract["id"],
        {"source": "existing frozen contract and invoice lines", "financial_replay": False},
    )


def allocate(contract: dict[str, Any], kind: str, amount: int, data: dict[str, Any]) -> list[dict[str, Any]]:
    if kind == "dp":
        if data.get("lines"):
            raise ac.ValidationError("DP tidak mengakui rincian pendapatan.")
        return []
    raw = data.get("lines")
    if kind == "final" and raw:
        raise ac.ValidationError("Final otomatis memakai seluruh sisa rincian.")
    lines = {line["id"]: line for line in contract["lines"]}
    allocations = []
    if raw is not None:
        if not isinstance(raw, list) or not raw or len(raw) > 50:
            raise ac.ValidationError("Alokasi tahap memerlukan1–50 rincian.")
        seen = set()
        for item in raw:
            if (
                not isinstance(item, dict)
                or set(item) != {"line_id", "amount"}
                or item["line_id"] not in lines
                or item["line_id"] in seen
            ):
                raise ac.ValidationError("Alokasi rincian harus unik dan berasal dari kontrak ini.")
            seen.add(item["line_id"])
            allocations.append({"line_id": item["line_id"], "amount_minor": ac.money(item["amount"])})
    else:
        remaining = amount
        for line in contract["lines"]:
            take = min(remaining, line["remaining_plan_minor"])
            if take > 0:
                allocations.append({"line_id": line["id"], "amount_minor": take})
                remaining -= take
    if sum(a["amount_minor"] for a in allocations) != amount or any(
        a["amount_minor"] > lines[a["line_id"]]["remaining_plan_minor"] for a in allocations
    ):
        raise ac.ValidationError(
            "Alokasi tahap harus sama dengan nilai tahap dan tidak melebihi plafon setiap rincian."
        )
    return allocations


def invoice_lines(
    conn: sqlite3.Connection, contract: dict[str, Any], stage: dict[str, Any]
) -> tuple[list[dict[str, Any]], tuple[trade.ContractTaxOverride, ...]]:
    by_id = {line["id"]: line for line in contract["lines"]}
    request = []
    taxes = []
    for allocation in stage["allocations"]:
        line = by_id[allocation["line_id"]]
        product = conn.execute("SELECT * FROM products WHERE id=?", (line["product_id"],)).fetchone()
        if (
            not product
            or inventory.is_stock(conn, product["id"])
            or inventory.is_bundle(conn, product["id"])
            or product["revenue_account_id"] != line["revenue_account_id"]
            or (
                not line["snapshot"].get("_contract_tax")
                and trade._special(conn, "tax_output") != line["tax_account_id"]
            )
        ):
            raise ac.ValidationError(
                "Produk atau pemetaan rincian kontrak berubah; tidak mengubah histori diam-diam."
            )
        frozen_tax = line["snapshot"].get("_contract_tax")
        if frozen_tax:
            configuration.tax_account(conn, line["tax_account_id"], "liability")
        net = allocation["amount_minor"]
        rate = line["tax_basis_points"]
        if line["earned_minor"] + net > line["net_minor"]:
            raise ac.ValidationError("Earned melebihi plafon rincian kontrak.")
        tax = tax_total(line, line["earned_minor"] + net) - line["earned_tax_minor"]
        if tax < 0:
            raise ac.ValidationError("Pajak earned negatif; periksa histori kontrak.")
        request.append(
            {
                "product_id": line["product_id"],
                "quantity": "1",
                "price": _decimal(net),
                "tax_rate": _decimal(rate),
            }
        )
        taxes.append((line["product_id"], net, rate, tax, frozen_tax))
    return request, tuple(taxes)


def _decimal(value: int) -> str:
    return f"{value // 100}.{value % 100:02d}"


def link_invoice(conn: sqlite3.Connection, stage: dict[str, Any], invoice_id: str) -> None:
    rows = conn.execute(
        "SELECT * FROM trade_lines WHERE trade_document_id=? ORDER BY rowid", (invoice_id,)
    ).fetchall()
    if len(rows) != len(stage["allocations"]):
        raise ac.ValidationError("Jumlah rincian invoice berbeda dari rencana tahap.")
    for allocation, row in zip(stage["allocations"], rows, strict=True):
        if row["net_minor"] != allocation["amount_minor"]:
            raise ac.ValidationError("Nilai rincian invoice berbeda dari alokasi tahap.")
        conn.execute(
            "INSERT INTO progress_issue_lines VALUES(?,?,?)", (stage["id"], allocation["line_id"], row["id"])
        )
