"""Prospective nonposting amendments; original contract/stage/journal stay immutable."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from typing import Any

from . import accounting as ac
from . import progress_lines
from .db import audit, now, transaction, uid
from .security import require_role


def history(conn: sqlite3.Connection, contract_id: str) -> list[dict[str, Any]]:
    result = []
    for raw in conn.execute(
        "SELECT * FROM contract_amendments WHERE contract_id=? ORDER BY revision", (contract_id,)
    ):
        item = dict(raw)
        item["lines"] = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM contract_amendment_lines WHERE amendment_id=? ORDER BY line_id", (item["id"],)
            )
        ]
        result.append(item)
    return result


def effective_limits(conn: sqlite3.Connection, contract_id: str) -> tuple[dict[str, int], dict[str, int]]:
    limits, added = {}, {}
    for event in history(conn, contract_id):
        for line in event["lines"]:
            limits[line["line_id"]] = line["new_net_minor"]
            if line["added"]:
                added[line["line_id"]] = event["revision"]
    return limits, added


def state_hash(contract: dict[str, Any]) -> str:
    value = {
        "id": contract["id"],
        "revision": contract["revision"],
        "lines": [
            (
                line["id"],
                line["net_minor"],
                line["planned_minor"],
                line["earned_minor"],
                line["earned_tax_minor"],
            )
            for line in contract["lines"]
        ],
        "stages": [
            (
                stage["id"],
                stage["status"],
                stage["received_minor"],
                stage["open_minor"],
                [
                    (a["id"], a["used_minor"], a["refunded_minor"], a["available_minor"])
                    for a in stage["advances"]
                ],
            )
            for stage in contract["stages"]
        ],
    }
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def latest_date(conn: sqlite3.Connection, contract: dict[str, Any]) -> str:
    dates = [contract["effective_date"], *[event["effective_date"] for event in contract["amendments"]]]
    ids = set()
    for stage in contract["stages"]:
        if stage["void_date"]:
            dates.append(stage["void_date"])
        if stage["invoice"]:
            ids.add(stage["invoice"]["id"])
        ids.update(a["id"] for a in stage["advances"])
    for identity in list(ids):
        for row in conn.execute(
            "SELECT id FROM trade_documents WHERE source_id=? AND kind IN ('return','memo')", (identity,)
        ):
            ids.add(row[0])
        for row in conn.execute("SELECT refund_id FROM trade_refunds WHERE invoice_id=?", (identity,)):
            ids.add(row[0])
        for row in conn.execute("SELECT payment_id FROM trade_allocations WHERE invoice_id=?", (identity,)):
            ids.add(row[0])
        for row in conn.execute(
            "SELECT document_id FROM trade_advance_applications WHERE advance_id=? OR invoice_id=?",
            (identity, identity),
        ):
            ids.add(row[0])
        for row in conn.execute(
            "SELECT refund_id FROM trade_advance_refunds WHERE advance_id=?", (identity,)
        ):
            ids.add(row[0])
    for identity in list(ids):
        row = conn.execute(
            "SELECT effective_date,reversed_by FROM trade_documents WHERE id=?", (identity,)
        ).fetchone()
        if row:
            dates.append(row["effective_date"])
            if row["reversed_by"]:
                reversed_date = conn.execute(
                    "SELECT effective_date FROM trade_documents WHERE id=?", (row["reversed_by"],)
                ).fetchone()
                if reversed_date:
                    dates.append(reversed_date[0])
    return max(dates)


def amend(
    conn: sqlite3.Connection, actor: sqlite3.Row, contract_id: str, data: dict[str, Any], key: str
) -> str:
    require_role(actor, "admin")
    if set(data) - {"revision", "state_hash", "date", "reason", "limits", "new_lines"}:
        raise ac.ValidationError("Field amendment tidak didukung; perusahaan mengikuti sesi aktif.")
    payload = {"contract_id": contract_id, **data}
    with transaction(conn):
        if prior := ac.replay(conn, actor, "contract.amend", key, payload):
            return prior
        from .progress_billing import get_contract

        contract = get_contract(conn, contract_id)
        revision = str(data.get("revision", ""))
        if (
            not re.fullmatch(r"0|[1-9][0-9]{0,8}", revision)
            or int(revision) != contract["revision"]
            or data.get("state_hash") != state_hash(contract)
        ):
            raise ac.ValidationError(
                "Kontrak/rencana/pembayaran berubah. Muat ulang sebelum merevisi plafon."
            )
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < latest_date(conn, contract):
            raise ac.ValidationError(
                "Tanggal amendment tidak boleh sebelum histori kontrak, posting, pembayaran atau pembaliknya."
            )
        reason = ac.text(data.get("reason"), "Alasan perubahan", 1000)
        raw = data.get("limits", [])
        if not isinstance(raw, list) or len(raw) > 50:
            raise ac.ValidationError("Plafon harus daftar maksimal50rincian.")
        current = {line["id"]: line for line in contract["lines"]}
        caps = {identity: line["net_minor"] for identity, line in current.items()}
        seen = set()
        for item in raw:
            if (
                not isinstance(item, dict)
                or set(item) != {"line_id", "amount"}
                or item["line_id"] not in current
                or item["line_id"] in seen
            ):
                raise ac.ValidationError("Rincian plafon harus unik dan berasal dari kontrak aktif.")
            identity = item["line_id"]
            seen.add(identity)
            cap = ac.money(item["amount"], positive=False)
            if cap < max(current[identity]["planned_minor"], current[identity]["earned_minor"]):
                raise ac.ValidationError(
                    "Plafon tidak boleh di bawah rencana aktif/earned. Balikkan invoice dan batalkan rencana terlebih dahulu."
                )
            caps[identity] = cap
        new_raw = data.get("new_lines", [])
        if not isinstance(new_raw, list):
            raise ac.ValidationError("Rincian tambahan harus berupa daftar.")
        new = progress_lines.parse(conn, {"lines": new_raw}) if new_raw else []
        if len(new) + len(current) > 50 or {line["product_id"] for line in new} & {
            line["product_id"] for line in current.values()
        }:
            raise ac.ValidationError(
                "Maksimal50rincian termasuk histori, dan produk jasa tidak boleh duplikat; revisi plafon rincian yang sudah ada."
            )
        changes = [
            (identity, current[identity]["net_minor"], cap, 0)
            for identity, cap in caps.items()
            if cap != current[identity]["net_minor"]
        ]
        changes += [(line["id"], 0, line["net_minor"], 1) for line in new]
        if not changes:
            raise ac.ValidationError("Tidak ada perubahan plafon atau rincian baru.")
        net = sum(caps.values()) + sum(line["net_minor"] for line in new)
        gross = sum(
            cap + progress_lines.tax_total(current[identity], cap) for identity, cap in caps.items()
        ) + sum(line["net_minor"] + progress_lines.tax_total(line, line["net_minor"]) for line in new)
        if not 0 < net <= ac.MAX_MINOR or not 0 < gross <= ac.MAX_MINOR:
            raise ac.ValidationError("Total revisi kontrak harus positif dan dalam batas nominal.")
        planned_dp = sum(
            stage["amount_minor"]
            for stage in contract["stages"]
            if stage["kind"] == "dp" and not stage["void_date"]
        )
        if planned_dp > gross:
            raise ac.ValidationError(
                "Plafon gross tidak boleh di bawah DP terencana aktif; refund/batalkan tahap sebelum mengurangi kewajiban."
            )
        progress_lines.materialize_legacy(conn, actor, contract)
        if new:
            progress_lines.insert(conn, contract_id, new, start_sequence=len(current))
        amendment = uid()
        conn.execute(
            "INSERT INTO contract_amendments VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                amendment,
                contract_id,
                contract["revision"] + 1,
                effective,
                reason,
                contract["net_minor"],
                net,
                contract["gross_minor"],
                gross,
                actor["id"],
                now(),
            ),
        )
        for identity, old, cap, added in changes:
            conn.execute(
                "INSERT INTO contract_amendment_lines VALUES(?,?,?,?,?)",
                (amendment, identity, old, cap, added),
            )
        audit(
            conn,
            actor["id"],
            "contract.amended",
            "progress_contract",
            contract_id,
            {
                "amendment_id": amendment,
                "revision": contract["revision"] + 1,
                "old_net_minor": contract["net_minor"],
                "new_net_minor": net,
                "posting": False,
                "reason": reason,
            },
        )
        ac.remember(conn, actor, "contract.amend", key, payload, amendment)
        return amendment
