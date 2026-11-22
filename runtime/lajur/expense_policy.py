"""Immutable expense input policies; no provider or historical recalculation."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from . import accounting as ac
from . import commerce_policy as policy

STANDARD_TERMS = {
    "standard-cod": ("Cash on Delivery · standar", 0),
    "standard-net15": ("Net15 · standar", 15),
    "standard-net30": ("Net30 · standar", 30),
    "standard-net60": ("Net60 · standar", 60),
}
STANDARD_METHODS = {
    "standard-cash": ("Tunai · standar", "cash"),
    "standard-transfer": ("Transfer bank · standar", "transfer"),
    "standard-card": ("Kartu · catatan saja", "card"),
    "standard-giro": ("Giro · catatan saja", "giro"),
}


def tax_line(conn: sqlite3.Connection, raw: dict[str, Any], mode: str) -> dict[str, Any]:
    if mode not in {"exclusive", "inclusive"}:
        raise ac.ValidationError("Pilih nominal sebelum pajak atau harga termasuk pajak.")
    original = ac.money(raw.get("amount"))
    tax = policy.resolve_line_tax(conn, "purchase", {"tax_id": raw.get("tax_id")}, {}, original)
    net = original
    if tax and mode == "inclusive":
        with localcontext() as context:
            context.prec = 40
            net = int(
                (Decimal(original) * 100 / (100 + Decimal(tax["rate"]))).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
            )
        # One residual, not two independent roundings: net+tax equals input.
        tax.update(tax_minor=original - net, basis_minor=net)
    return {"input_minor": original, "tax_mode": mode, "net_minor": net, "tax": tax}


def due_policy(
    conn: sqlite3.Connection, data: dict[str, Any], effective: str, mode: str
) -> tuple[str | None, dict[str, Any] | None]:
    identity = str(data.get("term_id") or "")
    if mode == "direct":
        if identity:
            raise ac.ValidationError("Termin hanya digunakan untuk Bayar nanti.")
        return None, None
    selected: dict[str, Any]
    if not identity:
        selected = {"id": "custom", "name": "Custom · tanggal manual", "days": None, "origin": "custom"}
        due = ac.iso_date(data.get("due_date") or effective)
    else:
        if identity in STANDARD_TERMS:
            name, days = STANDARD_TERMS[identity]
            selected = {"id": identity, "name": name, "days": days, "origin": "standard"}
        else:
            record = policy._selected(conn, identity, "term")
            days = record["attributes"]["days"]
            selected = {
                "id": identity,
                "name": record["name"],
                "days": days,
                "origin": "company",
                "configuration": record,
            }
        try:
            due = (date.fromisoformat(effective) + timedelta(days=days)).isoformat()
        except (OverflowError, ValueError):
            raise ac.ValidationError("Jatuh tempo hasil termin berada di luar rentang tanggal.") from None
        if data.get("due_date") and ac.iso_date(data["due_date"]) != due:
            raise ac.ValidationError("Jatuh tempo harus mengikuti termin; pilih Custom untuk tanggal manual.")
    if due < effective:
        raise ac.ValidationError("Jatuh tempo tidak boleh sebelum tanggal biaya.")
    return due, selected


def payment_method(conn: sqlite3.Connection, identity: str) -> dict[str, Any] | None:
    if not identity:
        return None
    if identity in STANDARD_METHODS:
        name, category = STANDARD_METHODS[identity]
        return {"id": identity, "name": name, "category": category, "origin": "standard"}
    record = policy._selected(conn, identity, "payment_method")
    return {
        "id": identity,
        "name": record["name"],
        "category": record["attributes"]["category"],
        "origin": "company",
        "configuration": record,
    }
