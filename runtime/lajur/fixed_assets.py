"""Fixed-asset lifecycle with exact local depreciation and immutable posting history.

This implements a documented local accounting policy, not a claim that Kledo's
unverified rounding, proration or declining-balance algorithm is identical.
"""

from __future__ import annotations

import calendar
import json
import re
import sqlite3
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from . import accounting as ac
from . import contact_controls
from .db import audit, now, transaction, uid
from .security import require_role

METHODS = {
    "straight_line": "Garis lurus",
    "declining_100": "Saldo menurun 100%",
    "declining_150": "Saldo menurun 150%",
    "declining_200": "Saldo menurun 200%",
    "none": "Tanpa penyusutan",
}


def _month(value: Any) -> str:
    raw = str(value)
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", raw):
        raise ac.ValidationError("Periode harus berformat YYYY-MM.")
    ac.iso_date(raw + "-01")
    return raw


def _month_index(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:]) - 1


def _add_month(month: str, count: int) -> str:
    index = _month_index(month) + count
    year, zero_month = divmod(index, 12)
    if not 1 <= year <= 9999:
        raise ac.ValidationError("Jadwal penyusutan melewati rentang tanggal yang didukung.")
    return f"{year:04}-{zero_month + 1:02}"


def _month_end(month: str) -> str:
    year, number = int(month[:4]), int(month[5:])
    return date(year, number, calendar.monthrange(year, number)[1]).isoformat()


def _integer(value: Any, label: str, minimum: int, maximum: int) -> int:
    raw = str(value)
    if not re.fullmatch(r"[0-9]{1,4}", raw):
        raise ac.ValidationError(f"{label} harus bilangan bulat {minimum}–{maximum}.")
    result = int(raw)
    if not minimum <= result <= maximum:
        raise ac.ValidationError(f"{label} harus bilangan bulat {minimum}–{maximum}.")
    return result


def _rounded(numerator: int, denominator: int) -> int:
    return int((Decimal(numerator) / denominator).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _foreign_control(conn: sqlite3.Connection, account_id: str) -> bool:
    """Controls with another subsidiary ledger cannot fund an asset directly."""
    row = ac.account(conn, account_id)
    return bool(
        account_id in contact_controls.control_ids(conn)
        or (row["system_role"] and row["system_role"] not in {"bank", "capital"})
        or conn.execute(
            """SELECT 1 FROM inventory_items WHERE inventory_account_id=?
            UNION ALL SELECT 1 FROM asset_profiles WHERE asset_account_id=? OR accumulated_account_id=? LIMIT 1""",
            (account_id,) * 3,
        ).fetchone()
    )


def _asset_mapping(conn: sqlite3.Connection, value: Any, *, accumulated: bool) -> str:
    row = ac.account(conn, str(value or ""), "asset")
    account_id = str(row["id"])
    opposite = "asset_account_id" if accumulated else "accumulated_account_id"
    if (
        row["system_role"]
        or account_id in contact_controls.control_ids(conn)
        or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (account_id,)).fetchone()
        or conn.execute(
            "SELECT 1 FROM inventory_items WHERE inventory_account_id=?", (account_id,)
        ).fetchone()
        or conn.execute(f"SELECT 1 FROM asset_profiles WHERE {opposite}=?", (account_id,)).fetchone()  # noqa: S608 — fixed internal column choice.
    ):
        raise ac.ValidationError(
            "Gunakan akun aset tetap/akumulasi khusus, terpisah dari akun kontrol modul lain."
        )
    return account_id


def _counter_account(conn: sqlite3.Connection, value: Any, excluded: set[str]) -> str:
    account_id = str(value or ac.system_account(conn, "bank"))
    row = ac.account(conn, account_id)
    if (
        row["kind"] not in {"asset", "liability", "equity"}
        or account_id in excluded
        or _foreign_control(conn, account_id)
    ):
        raise ac.ValidationError(
            "Akun lawan harus aset, liabilitas atau ekuitas dan berbeda dari mapping aset."
        )
    return account_id


def _event(
    conn: sqlite3.Connection,
    actor: sqlite3.Row,
    asset_id: str,
    effective: str,
    event_type: str,
    amount: int,
    document_id: str | None,
    description: str,
    metadata: dict[str, Any],
    period: str | None = None,
) -> str:
    event_id = uid()
    conn.execute(
        "INSERT INTO asset_events VALUES(?,?,?,?,?,?,NULL)",
        (event_id, asset_id, effective, event_type, amount, document_id),
    )
    conn.execute(
        "INSERT INTO asset_lifecycle_details VALUES(?,?,?,?,?)",
        (event_id, period, description, json.dumps(metadata, ensure_ascii=False, sort_keys=True), now()),
    )
    audit(
        conn,
        actor["id"],
        f"asset.{event_type}",
        "asset",
        asset_id,
        {"event_id": event_id, "document_id": document_id, "amount_minor": amount, "period": period},
    )
    return event_id


def asset_summary(conn: sqlite3.Connection, asset_id: str) -> dict[str, Any]:
    row = conn.execute(
        """SELECT a.id,a.name,a.acquisition_date,a.cost_minor original_cost_minor,
        a.residual_minor,a.method,p.* FROM assets a JOIN asset_profiles p ON p.asset_id=a.id
        WHERE a.id=?""",
        (asset_id,),
    ).fetchone()
    if not row:
        raise ac.ValidationError("Aset tidak ditemukan.")
    result = dict(row)
    sums = conn.execute(
        """SELECT
       COALESCE(SUM(CASE WHEN event_type='upgrade' THEN amount_minor ELSE 0 END),0) upgrades,
       COALESCE(SUM(CASE WHEN event_type='depreciation' THEN amount_minor ELSE 0 END),0) depreciation
       FROM asset_events WHERE asset_id=?""",
        (asset_id,),
    ).fetchone()
    corrections = conn.execute(
        "SELECT COALESCE(SUM(amount_minor),0) FROM asset_corrections WHERE asset_id=? AND kind='cost_correction'",
        (asset_id,),
    ).fetchone()[0]
    result["cost_minor"] = result["original_cost_minor"] + sums["upgrades"] + corrections
    result["accumulated_minor"] = result["prior_accumulated_minor"] + sums["depreciation"]
    result["book_value_minor"] = (
        result["cost_minor"] - result["accumulated_minor"] if result["status"] == "active" else 0
    )
    result["remaining_months"] = result["life_months"] - result["posted_months"]
    result["method_label"] = METHODS[result["method"]]
    return result


def list_assets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        asset_summary(conn, row[0])
        for row in conn.execute(
            "SELECT a.id FROM assets a JOIN asset_profiles p ON p.asset_id=a.id ORDER BY a.name,a.id"
        )
    ]


def asset_history(conn: sqlite3.Connection, asset_id: str) -> list[dict[str, Any]]:
    asset_summary(conn, asset_id)
    result = [
        dict(row)
        for row in conn.execute(
            """SELECT e.*,d.period_month,d.description,d.metadata_json,d.created_at,
       doc.number document_number FROM asset_events e JOIN asset_lifecycle_details d ON d.event_id=e.id
       LEFT JOIN documents doc ON doc.id=e.document_id WHERE e.asset_id=?
       ORDER BY e.effective_date,d.created_at,e.rowid""",
            (asset_id,),
        )
    ]
    for row in conn.execute(
        "SELECT c.*,d.number document_number FROM asset_corrections c LEFT JOIN documents d ON d.id=c.document_id WHERE c.asset_id=? ORDER BY c.effective_date,c.rowid",
        (asset_id,),
    ):
        result.append(
            {
                **dict(row),
                "event_type": row["kind"],
                "period_month": None,
                "description": row["reason"],
                "metadata_json": row["after_json"],
            }
        )
    return sorted(result, key=lambda row: (row["effective_date"], row["created_at"]))


def register_asset(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "asset.register", key, data):
            return result
        effective = ac.iso_date(data.get("date"))
        acquired = ac.iso_date(data.get("acquisition_date") or effective)
        if acquired > effective:
            raise ac.ValidationError("Tanggal perolehan tidak boleh setelah tanggal registrasi.")
        name = ac.text(data.get("name", ""), "Nama aset")
        cost = ac.money(data.get("cost"))
        residual = ac.money(data.get("residual", "0"), positive=False)
        prior = ac.money(data.get("prior_accumulated", "0"), positive=False)
        if residual > cost or prior > cost - residual:
            raise ac.ValidationError("Residu dan akumulasi sebelumnya tidak boleh melebihi biaya perolehan.")
        method = str(data.get("method", "straight_line"))
        if method not in METHODS:
            raise ac.ValidationError("Metode penyusutan tidak tersedia.")
        life = _integer(
            data.get("useful_life_months", "0"), "Masa manfaat (bulan)", 0 if method == "none" else 1, 1200
        )
        start = _month(data.get("start_month") or effective[:7])
        if method != "none":
            _add_month(start, life - 1)
        if start < acquired[:7]:
            raise ac.ValidationError("Mulai penyusutan tidak boleh sebelum bulan perolehan.")
        prior_through = _month(data["prior_through_month"]) if data.get("prior_through_month") else None
        elapsed = 0
        if prior_through:
            if prior_through < start or prior_through >= effective[:7]:
                raise ac.ValidationError(
                    "Akumulasi sebelumnya harus berakhir sebelum bulan registrasi dan tidak sebelum jadwal mulai."
                )
            elapsed = _month_index(prior_through) - _month_index(start) + 1
        if prior and not prior_through:
            raise ac.ValidationError("Isi periode terakhir akumulasi sebelumnya.")
        if method == "none" and (prior or prior_through):
            raise ac.ValidationError("Aset tanpa penyusutan tidak menerima saldo akumulasi sebelumnya.")
        if method != "none" and (elapsed > life or (elapsed == life and cost - residual - prior > 0)):
            raise ac.ValidationError("Sisa masa manfaat tidak cukup untuk nilai yang belum disusutkan.")
        next_month = _add_month(prior_through, 1) if prior_through else start
        if method != "none" and next_month < effective[:7]:
            raise ac.ValidationError(
                "Jadwal sebelum registrasi memerlukan saldo/periode akumulasi sebelumnya yang eksplisit."
            )
        asset_account = _asset_mapping(conn, data.get("asset_account_id"), accumulated=False)
        accumulated = _asset_mapping(conn, data.get("accumulated_account_id"), accumulated=True)
        expense = ac.account(conn, str(data.get("expense_account_id", "")), "expense")["id"]
        if asset_account == accumulated:
            raise ac.ValidationError("Akun aset dan akumulasi harus berbeda.")
        counter = _counter_account(
            conn, data.get("counter_account_id"), {asset_account, accumulated, expense}
        )
        description = f"Registrasi aset: {name}"
        doc_id = ac.create_document(conn, actor, "manual", effective, description, cost)
        lines = [(asset_account, cost, 0, description)]
        if cost > prior:
            lines.append((counter, 0, cost - prior, description))
        if prior:
            lines.append((accumulated, 0, prior, "Akumulasi sebelum registrasi; bukan beban periode ini"))
        ac.post(conn, doc_id, lines)
        asset_id = uid()
        conn.execute(
            "INSERT INTO assets VALUES(?,?,?,?,?,?,?,NULL)",
            (asset_id, name, acquired, cost, residual, life, method),
        )
        remaining = life - elapsed
        monthly = _rounded(cost - residual - prior, remaining) if method != "none" and remaining else 0
        next_value = next_month if method != "none" and remaining and cost - residual - prior > 0 else None
        conn.execute(
            "INSERT INTO asset_profiles VALUES(?,'active',?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                asset_id,
                asset_account,
                accumulated,
                expense,
                doc_id,
                start,
                prior_through,
                prior,
                life,
                elapsed,
                monthly,
                next_value,
                effective,
                now(),
            ),
        )
        _event(
            conn,
            actor,
            asset_id,
            effective,
            "acquisition",
            cost,
            doc_id,
            description,
            {
                "prior_accumulated_minor": prior,
                "prior_through_month": prior_through,
                "policy": "local_month_end_no_proration",
            },
        )
        ac.remember(conn, actor, "asset.register", key, data, asset_id)
        return asset_id


def depreciate_asset(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "asset.depreciate", key, data):
            return result
        asset_id = ac.text(data.get("asset_id", ""), "Aset", 100)
        period = _month(data.get("month"))
        existing = conn.execute(
            "SELECT event_id FROM asset_depreciation_periods WHERE asset_id=? AND period_month=?",
            (asset_id, period),
        ).fetchone()
        if existing:
            ac.remember(conn, actor, "asset.depreciate", key, data, existing[0])
            return str(existing[0])
        asset = asset_summary(conn, asset_id)
        if asset["status"] != "active" or asset["method"] == "none" or not asset["next_month"]:
            raise ac.ValidationError("Aset ini tidak memiliki penyusutan yang dapat diposting.")
        if period != asset["next_month"]:
            raise ac.ValidationError(f"Posting penyusutan berurutan mulai {asset['next_month']}.")
        effective = _month_end(period)
        if effective < asset["last_event_date"]:
            raise ac.ValidationError("Penyusutan tidak boleh mendahului peristiwa aset terakhir.")
        ac.assert_open(conn, effective)
        depreciable = asset["cost_minor"] - asset["accumulated_minor"] - asset["residual_minor"]
        if asset["remaining_months"] == 1:
            amount = depreciable
        elif asset["method"] == "straight_line":
            amount = min(asset["monthly_minor"], depreciable)
        else:
            factor = {"declining_100": 100, "declining_150": 150, "declining_200": 200}[asset["method"]]
            book = asset["cost_minor"] - asset["accumulated_minor"]
            amount = min(_rounded(book * factor, asset["life_months"] * 100), depreciable)
        description = f"Penyusutan {period}: {asset['name']}"
        doc_id = None
        if amount:
            doc_id = ac.create_document(conn, actor, "manual", effective, description, amount)
            ac.post(
                conn,
                doc_id,
                [
                    (asset["expense_account_id"], amount, 0, description),
                    (asset["accumulated_account_id"], 0, amount, description),
                ],
            )
        new_posted = asset["posted_months"] + 1
        next_value = (
            _add_month(period, 1) if new_posted < asset["life_months"] and amount < depreciable else None
        )
        event_id = _event(
            conn,
            actor,
            asset_id,
            effective,
            "depreciation",
            amount,
            doc_id,
            description,
            {
                "method": asset["method"],
                "book_before_minor": asset["book_value_minor"],
                "residual_minor": asset["residual_minor"],
                "zero_amount_no_journal": amount == 0,
            },
            period,
        )
        conn.execute("INSERT INTO asset_depreciation_periods VALUES(?,?,?)", (asset_id, period, event_id))
        conn.execute(
            "UPDATE asset_profiles SET posted_months=?,next_month=?,last_event_date=? WHERE asset_id=?",
            (new_posted, next_value, effective, asset_id),
        )
        ac.remember(conn, actor, "asset.depreciate", key, data, event_id)
        return event_id


def _assert_chronology(asset: dict[str, Any], effective: str) -> None:
    if asset["status"] != "active":
        raise ac.ValidationError("Aset sudah dilepas.")
    if effective < asset["last_event_date"]:
        raise ac.ValidationError("Peristiwa aset tidak boleh mendahului histori terakhir.")
    if asset["next_month"] and asset["next_month"] < effective[:7]:
        raise ac.ValidationError(
            f"Lengkapi penyusutan sampai bulan sebelum transaksi; periode berikut {asset['next_month']}."
        )


def upgrade_asset(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "asset.upgrade", key, data):
            return result
        asset = asset_summary(conn, str(data.get("asset_id", "")))
        effective = ac.iso_date(data.get("date"))
        _assert_chronology(asset, effective)
        amount = ac.money(data.get("amount"))
        if asset["cost_minor"] + amount > ac.MAX_MINOR:
            raise ac.ValidationError("Total perolehan aset melewati batas nominal.")
        extra = _integer(data.get("additional_life_months", "0"), "Tambahan masa manfaat", 0, 1200)
        life = asset["life_months"] + extra
        if life > 2400:
            raise ac.ValidationError("Total masa manfaat maksimal 2400 bulan.")
        if asset["method"] != "none":
            _add_month(asset["start_month"], life - 1)
        # Calendar life must continue to elapse after an early residual cap. An
        # upgrade years later must not silently resurrect old unused months.
        elapsed = (
            max(asset["posted_months"], _month_index(effective[:7]) - _month_index(asset["start_month"]))
            if asset["method"] != "none"
            else asset["posted_months"]
        )
        remaining = life - elapsed
        if asset["method"] != "none" and remaining <= 0:
            raise ac.ValidationError("Upgrade aset yang selesai disusutkan memerlukan tambahan masa manfaat.")
        counter = _counter_account(
            conn,
            data.get("counter_account_id"),
            {asset["asset_account_id"], asset["accumulated_account_id"], asset["expense_account_id"]},
        )
        description = ac.text(data.get("description") or f"Upgrade {asset['name']}", "Deskripsi", 500)
        doc_id = ac.create_document(conn, actor, "manual", effective, description, amount)
        ac.post(
            conn,
            doc_id,
            [(asset["asset_account_id"], amount, 0, description), (counter, 0, amount, description)],
        )
        monthly = (
            _rounded(
                asset["cost_minor"] + amount - asset["accumulated_minor"] - asset["residual_minor"], remaining
            )
            if remaining
            else 0
        )
        next_value = asset["next_month"]
        if asset["method"] != "none" and not next_value:
            next_value = effective[:7]
            # If that month already has depreciation, resume in the next month.
            if conn.execute(
                "SELECT 1 FROM asset_depreciation_periods WHERE asset_id=? AND period_month=?",
                (asset["id"], next_value),
            ).fetchone():
                next_value = _add_month(next_value, 1)
        event_id = _event(
            conn,
            actor,
            asset["id"],
            effective,
            "upgrade",
            amount,
            doc_id,
            description,
            {
                "additional_life_months": extra,
                "old_life_months": asset["life_months"],
                "old_cost_minor": asset["cost_minor"],
            },
        )
        conn.execute(
            "UPDATE asset_profiles SET life_months=?,posted_months=?,monthly_minor=?,next_month=?,last_event_date=? WHERE asset_id=?",
            (
                life,
                elapsed if asset["method"] != "none" else asset["posted_months"],
                monthly,
                next_value,
                effective,
                asset["id"],
            ),
        )
        ac.remember(conn, actor, "asset.upgrade", key, data, event_id)
        return event_id


def dispose_asset(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    with transaction(conn):
        if result := ac.replay(conn, actor, "asset.dispose", key, data):
            return result
        asset = asset_summary(conn, str(data.get("asset_id", "")))
        effective = ac.iso_date(data.get("date"))
        _assert_chronology(asset, effective)
        proceeds = ac.money(data.get("proceeds", "0"), positive=False)
        bank = _counter_account(
            conn,
            data.get("bank_account_id"),
            {asset["asset_account_id"], asset["accumulated_account_id"], asset["expense_account_id"]},
        )
        ac.account(conn, bank, "asset")
        if not (
            ac.account(conn, bank)["system_role"] == "bank"
            or conn.execute("SELECT 1 FROM bank_accounts WHERE account_id=?", (bank,)).fetchone()
        ):
            raise ac.ValidationError("Hasil pelepasan harus menggunakan akun kas/bank terdaftar.")
        gain = ac.account(
            conn, str(data.get("gain_account_id") or ac.system_account(conn, "revenue")), "revenue"
        )["id"]
        loss = ac.account(
            conn, str(data.get("loss_account_id") or ac.system_account(conn, "expense")), "expense"
        )["id"]
        description = ac.text(data.get("description") or f"Pelepasan {asset['name']}", "Deskripsi", 500)
        difference = proceeds - asset["book_value_minor"]
        lines = [(asset["asset_account_id"], 0, asset["cost_minor"], description)]
        if asset["accumulated_minor"]:
            lines.append((asset["accumulated_account_id"], asset["accumulated_minor"], 0, description))
        if proceeds:
            lines.append((bank, proceeds, 0, description))
        if difference > 0:
            lines.append((gain, 0, difference, description))
        elif difference < 0:
            lines.append((loss, -difference, 0, description))
        total = sum(line[1] for line in lines)
        if total > ac.MAX_MINOR:
            raise ac.ValidationError("Total jurnal pelepasan melewati batas nominal.")
        doc_id = ac.create_document(conn, actor, "manual", effective, description, total)
        ac.post(conn, doc_id, lines)
        event_id = _event(
            conn,
            actor,
            asset["id"],
            effective,
            "disposal",
            proceeds,
            doc_id,
            description,
            {
                "cost_minor": asset["cost_minor"],
                "accumulated_minor": asset["accumulated_minor"],
                "book_value_minor": asset["book_value_minor"],
                "gain_loss_minor": difference,
            },
        )
        conn.execute(
            "UPDATE asset_profiles SET status='disposed',next_month=NULL,last_event_date=? WHERE asset_id=?",
            (effective, asset["id"]),
        )
        ac.remember(conn, actor, "asset.dispose", key, data, event_id)
        return event_id
