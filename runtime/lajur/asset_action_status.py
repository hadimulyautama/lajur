"""Display-only state gate; does not authorize posting or suppress zero periods."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def depreciation_unavailable_reason(asset: Mapping[str, Any]) -> str:
    if asset["status"] != "active":
        return "Aset telah dilepas; pulihkan pelepasan sebelum meninjau jadwalnya."
    if asset["method"] == "none":
        return "Metode aset ini tidak menggunakan penyusutan."
    if not asset["next_month"]:
        return "Tidak ada periode penyusutan berikutnya pada jadwal saat ini."
    return ""
