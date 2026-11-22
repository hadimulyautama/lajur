"""Exact base quantities from immutable contract conversion snapshots."""

from __future__ import annotations

from typing import Any

from . import accounting as ac
from .inventory import MAX_QUANTITY, parse_quantity


def resolve(snapshot: dict[str, Any], value: Any, unit: Any = None) -> tuple[int, str, int, int]:
    quantity = parse_quantity(value)
    base = snapshot["product"]["unit"]
    if unit is not None and (not isinstance(unit, str) or not unit.strip()):
        raise ac.ValidationError("Satuan harus teks dari snapshot kontrak.")
    name = unit or base
    choices = [
        (base, 1, 1),
        *[(x["unit_name"], x["numerator"], x["denominator"]) for x in snapshot["unit_conversions"]],
    ]
    matches = [x for x in choices if x[0].casefold() == name.casefold()]
    if len(matches) != 1:
        raise ac.ValidationError("Satuan tidak tersedia atau ambigu pada snapshot kontrak.")
    label, numerator, denominator = matches[0]
    if quantity * numerator % denominator:
        raise ac.ValidationError("Konversi tidak tepat ke0,001 unit dasar; ubah qty/satuan.")
    result = quantity * numerator // denominator
    if not 0 < result <= MAX_QUANTITY:
        raise ac.ValidationError("Kuantitas hasil konversi di luar batas.")
    return result, label, numerator, denominator
