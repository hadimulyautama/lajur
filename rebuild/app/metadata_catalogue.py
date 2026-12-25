"""Exact metadata query keys shared by owned read-only snapshots.

This contains no ready verdict and performs no database reads. Each validator
still checks its own pinned source and expected result. Rows live only in the
existing request/cohort connection; unknown SQL always passes through.
"""
from functools import lru_cache
from . import financial_startup74 as v74, pajak_pasangan_startup as v75, next110_startup as v76, combined77_startup435 as v77, aset_gate62
from .health_catalogue import _key

@lru_cache(maxsize=1)
def checks():
    result = []
    seen = set()
    for version in (v74, v75, v76, v77):
        for query, params, expected in version.catalogue_checks():
            key = _key(query, params)
            if key is not None and key not in seen:
                seen.add(key)
                result.append((query, params, expected))
    for query in (v74.FOOTPRINT, v74.AVAILABLE, v75.FOOTPRINT, v76.FOOTPRINT, v77.FOOTPRINT, aset_gate62.FOOTPRINT):
        key = _key(query, None)
        if key not in seen:
            seen.add(key)
            result.append((query, None, None))
    return tuple(result)
