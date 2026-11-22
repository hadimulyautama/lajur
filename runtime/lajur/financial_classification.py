"""Explicit local interest/tax/D&A classifications consumed by profit reports."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import accounting as ac
from . import business_policy
from .db import transaction
from .security import require_role

CATEGORIES = {
    "interest_expense_ids": ("Beban bunga", "expense"),
    "interest_income_ids": ("Pendapatan bunga", "revenue"),
    "income_tax_ids": ("Beban pajak penghasilan", "expense"),
    "depreciation_amortization_ids": ("Beban penyusutan / amortisasi", "expense"),
}


def settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM company_policy_settings WHERE section='financial_classification'"
    ).fetchone()
    return {
        "section": "financial_classification",
        "revision": row["revision"] if row else 0,
        "values": json.loads(row["values_json"]) if row else {key: [] for key in CATEGORIES},
        "status": "configured_local_policy" if row else "not_configured",
    }


def save(conn: sqlite3.Connection, actor: sqlite3.Row, data: dict[str, Any], key: str) -> str:
    require_role(actor, "admin")
    business_policy._no_tenant(data)
    with transaction(conn):
        if previous := ac.replay(conn, actor, "policy.financial_classification", key, data):
            return previous
        old = settings(conn)
        business_policy._revision(data, old["revision"])
        raw = data.get("values")
        if not isinstance(raw, dict) or set(raw) != set(CATEGORIES):
            raise ac.ValidationError(
                "Isi empat kategori EBITDA secara eksplisit; daftar kosong berarti tidak ada akun yang dipilih."
            )
        values = {}
        used: set[str] = set()
        for name, (_, kind) in CATEGORIES.items():
            identities = raw[name]
            if (
                not isinstance(identities, list)
                or len(identities) > 100
                or any(not isinstance(identity, str) for identity in identities)
                or len(set(identities)) != len(identities)
            ):
                raise ac.ValidationError(
                    "Setiap kategori memakai maksimal 100 ID akun unik perusahaan aktif."
                )
            if used.intersection(identities):
                raise ac.ValidationError(
                    "Akun tidak boleh masuk dua kategori agar EBITDA tidak dihitung ganda."
                )
            for identity in identities:
                ac.account(conn, identity, kind)
            values[name] = sorted(identities)
            used.update(identities)
        version = business_policy._save(conn, actor, "financial_classification", values, old["revision"])
        ac.remember(conn, actor, "policy.financial_classification", key, data, version)
        return version


def metrics(conn: sqlite3.Connection, performance: list[dict[str, Any]], profit_minor: int) -> dict[str, Any]:
    selection = settings(conn)
    if not selection["revision"]:
        return {
            "snapshot": selection,
            "totals": {},
            "note": "Klasifikasi bunga/pajak/penyusutan-amortisasi belum dikonfigurasi; EBIT/EBITDA tidak diasumsikan sama dengan laba bersih.",
        }
    invalid = any(
        not conn.execute("SELECT 1 FROM accounts WHERE id=? AND kind=?", (identity, kind)).fetchone()
        for category, (_, kind) in CATEGORIES.items()
        for identity in selection["values"][category]
    )
    if invalid:
        return {
            "snapshot": {**selection, "status": "invalid_mapping"},
            "totals": {},
            "note": "Klasifikasi EBITDA tidak lagi cocok dengan jenis akun. Tinjau konfigurasi; EBIT/EBITDA tidak dihitung dari mapping yang tidak valid.",
        }
    movements = {row["id"]: row["debit"] - row["credit"] for row in performance}
    amounts = {
        category: sum(movements.get(identity, 0) for identity in identities)
        for category, identities in selection["values"].items()
    }
    interest_expense = amounts["interest_expense_ids"]
    interest_income = -amounts["interest_income_ids"]
    tax, depreciation = amounts["income_tax_ids"], amounts["depreciation_amortization_ids"]
    ebit = profit_minor + interest_expense - interest_income + tax
    return {
        "snapshot": selection,
        "totals": {
            "interest_expense_minor": interest_expense,
            "interest_income_minor": interest_income,
            "income_tax_expense_minor": tax,
            "depreciation_amortization_minor": depreciation,
            "ebit_minor": ebit,
            "ebitda_minor": ebit + depreciation,
        },
        "note": "EBITDA kebijakan lokal = laba bersih + beban bunga − pendapatan bunga + beban pajak penghasilan + beban penyusutan/amortisasi. Klasifikasi akun revisi "
        + str(selection["revision"])
        + "; daftar akun "
        + json.dumps(selection["values"], sort_keys=True)
        + ". Tidak mengubah jurnal atau saldo; perubahan mapping mereklasifikasi penyajian laporan berikutnya.",
    }
