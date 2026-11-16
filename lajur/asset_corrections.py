"""Audited local asset corrections; imported history is never recalculated.

Restoration reverses the exact disposal journal. Cost correction changes the
remaining depreciation basis prospectively. Historical depreciation, source
rounding and retrospective source recalculation are not claimed equivalent.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import fixed_assets as assets
from .db import audit, now, transaction, uid
from .security import require_role


def correct(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor)
    if set(data) - {
        "asset_id",
        "kind",
        "date",
        "reason",
        "expected_last_event_date",
        "expected_cost_minor",
        "expected_accumulated_minor",
        "cost",
        "counter_account_id",
    }:
        raise ac.ValidationError("Field koreksi tidak didukung; perusahaan berasal dari sesi aktif.")
    with transaction(conn):
        if previous := ac.replay(conn, actor, "asset.correction", key, data):
            return previous
        item = assets.asset_summary(conn, str(data.get("asset_id", "")))
        raw = conn.execute("SELECT source_record_id FROM assets WHERE id=?", (item["id"],)).fetchone()
        document = conn.execute(
            "SELECT * FROM documents WHERE id=?", (item["registration_document_id"],)
        ).fetchone()
        if (
            raw[0]
            or document["source_system"] != "synthetic"
            or conn.execute(
                "SELECT 1 FROM source_mappings WHERE target_id IN (?,?) AND posting_authority='historical_ledger' LIMIT 1",
                (item["id"], item["registration_document_id"]),
            ).fetchone()
        ):
            raise ac.ValidationError(
                "Aset historis impor tidak direplay. Pertahankan jurnal mentah dan lakukan rekonsiliasi terlebih dahulu."
            )
        if str(data.get("expected_last_event_date", "")) != item["last_event_date"]:
            raise ac.ValidationError("Histori aset berubah; muat ulang formulir koreksi.")
        for supplied, field in (
            ("expected_cost_minor", "cost_minor"),
            ("expected_accumulated_minor", "accumulated_minor"),
        ):
            if str(data.get(supplied, "")) != str(item[field]):
                raise ac.ValidationError("Saldo aset berubah; muat ulang formulir koreksi.")
        effective = ac.iso_date(data.get("date"))
        ac.assert_open(conn, effective)
        if effective < item["last_event_date"]:
            raise ac.ValidationError("Koreksi tidak boleh mendahului histori terakhir.")
        reason = ac.text(data.get("reason", ""), "Alasan koreksi", 500)
        kind = data.get("kind")
        original_event = None
        schedule = None
        if kind == "restore_disposal":
            if item["status"] != "disposed":
                raise ac.ValidationError("Hanya aset yang telah dilepas dapat dipulihkan.")
            event = conn.execute(
                "SELECT * FROM asset_events WHERE asset_id=? AND event_type='disposal' ORDER BY rowid DESC LIMIT 1",
                (item["id"],),
            ).fetchone()
            if (
                not event
                or conn.execute(
                    "SELECT 1 FROM asset_corrections WHERE original_event_id=?", (event["id"],)
                ).fetchone()
            ):
                raise ac.ValidationError("Pelepasan tidak ditemukan atau sudah dipulihkan.")
            original_event = event["id"]
            source = conn.execute("SELECT * FROM documents WHERE id=?", (event["document_id"],)).fetchone()
            if not source or source["status"] != "posted" or source["source_system"] != "synthetic":
                raise ac.ValidationError("Dokumen pelepasan tidak dapat dipulihkan otomatis.")
            if conn.execute(
                "SELECT 1 FROM bank_reconciliation_claims c JOIN journal_lines l ON l.id=c.target_id JOIN journal_entries e ON e.id=l.entry_id WHERE c.target_kind='journal' AND e.document_id=? LIMIT 1",
                (source["id"],),
            ).fetchone():
                raise ac.ValidationError(
                    "Lepaskan rekonsiliasi bank melalui modul bank sebelum memulihkan pelepasan."
                )
            journal = conn.execute(
                "SELECT * FROM journal_entries WHERE document_id=?", (source["id"],)
            ).fetchone()
            lines = conn.execute("SELECT * FROM journal_lines WHERE entry_id=?", (journal["id"],)).fetchall()
            doc = ac.create_document(
                conn, actor, "reversal", effective, "Pemulihan pelepasan: " + reason, source["total_minor"]
            )
            ac.post(
                conn,
                doc,
                [(line["account_id"], line["credit_minor"], line["debit_minor"], reason) for line in lines],
                journal["id"],
            )
            conn.execute("UPDATE documents SET status='void',reversed_by=? WHERE id=?", (doc, source["id"]))
            conn.execute(
                "INSERT INTO document_links VALUES(?,?,'reversal',?)",
                (doc, source["id"], source["total_minor"]),
            )
            amount = 0
            remaining = item["life_months"] - item["posted_months"]
            next_month = (
                max(effective[:7], assets._add_month(item["start_month"], item["posted_months"]))
                if remaining
                and item["method"] != "none"
                and item["cost_minor"] - item["accumulated_minor"] > item["residual_minor"]
                else None
            )
            if (
                next_month
                and conn.execute(
                    "SELECT 1 FROM asset_depreciation_periods WHERE asset_id=? AND period_month=?",
                    (item["id"], next_month),
                ).fetchone()
            ):
                next_month = assets._add_month(next_month, 1)
            conn.execute(
                "UPDATE asset_profiles SET status='active',next_month=?,last_event_date=? WHERE asset_id=?",
                (next_month, effective, item["id"]),
            )
        elif kind == "cost_correction":
            if item["status"] != "active":
                raise ac.ValidationError("Pulihkan pelepasan sebelum mengoreksi biaya aset.")
            assets._assert_chronology(item, effective)
            cost = ac.money(data.get("cost"))
            amount = cost - item["cost_minor"]
            if not amount or cost < item["accumulated_minor"] + item["residual_minor"]:
                raise ac.ValidationError("Biaya baru harus berbeda dan minimal akumulasi ditambah residu.")
            if item["method"] != "none" and item["remaining_months"] <= 0:
                raise ac.ValidationError(
                    "Masa manfaat telah selesai; koreksi memerlukan peninjauan masa manfaat tersendiri."
                )
            basis = cost - item["accumulated_minor"] - item["residual_minor"]
            posted = item["posted_months"]
            remaining = item["remaining_months"]
            next_month = item["next_month"]
            reopened = False
            if item["method"] != "none" and basis > 0 and not next_month:
                # An early residual cap stops scheduling, not calendar life.
                # Reopen only an unposted prospective month without extending
                # the original/explicitly-upgraded useful life.
                next_month = max(effective[:7], item["start_month"])
                while conn.execute(
                    "SELECT 1 FROM asset_depreciation_periods WHERE asset_id=? AND period_month=?",
                    (item["id"], next_month),
                ).fetchone():
                    next_month = assets._add_month(next_month, 1)
                posted = max(
                    posted, assets._month_index(next_month) - assets._month_index(item["start_month"])
                )
                remaining = item["life_months"] - posted
                if remaining <= 0:
                    raise ac.ValidationError(
                        "Masa manfaat kalender telah selesai; tinjau tambahan masa manfaat melalui upgrade sebelum koreksi biaya."
                    )
                reopened = True
            monthly = assets._rounded(basis, remaining) if remaining else 0
            counter = assets._counter_account(
                conn,
                data.get("counter_account_id"),
                {item["asset_account_id"], item["accumulated_account_id"], item["expense_account_id"]},
            )
            doc = ac.create_document(
                conn, actor, "manual", effective, "Koreksi biaya prospektif: " + reason, abs(amount)
            )
            lines = [
                (item["asset_account_id"], max(amount, 0), max(-amount, 0), reason),
                (counter, max(-amount, 0), max(amount, 0), reason),
            ]
            ac.post(conn, doc, lines)
            conn.execute(
                "UPDATE asset_profiles SET monthly_minor=?,posted_months=?,next_month=?,last_event_date=? WHERE asset_id=?",
                (monthly, posted, next_month, effective, item["id"]),
            )
            schedule = {
                "policy": "reopen_unposted_calendar_life" if reopened else "existing_schedule_retained",
                "next_month": next_month,
                "consumed_life_months": posted,
                "remaining_months": remaining,
                "monthly_minor": monthly,
                "depreciable_minor": basis,
            }
        else:
            raise ac.ValidationError("Jenis koreksi aset tidak didukung.")
        identity = uid()
        after = {
            "kind": kind,
            "amount_minor": amount,
            "policy": "exact_disposal_reversal_or_prospective_basis_no_history_replay",
            "effective_date": effective,
        }
        if schedule is not None:
            after["schedule"] = schedule
        conn.execute(
            "INSERT INTO asset_corrections VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                identity,
                item["id"],
                kind,
                effective,
                original_event,
                doc,
                amount,
                reason,
                json.dumps(item, sort_keys=True),
                json.dumps(after, sort_keys=True),
                actor["id"],
                now(),
            ),
        )
        audit(
            conn,
            actor["id"],
            "asset.correction",
            "asset",
            item["id"],
            {"correction_id": identity, "document_id": doc, **after},
        )
        ac.remember(conn, actor, "asset.correction", key, data, identity)
        return identity
