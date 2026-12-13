"""Compiled candidate source76 contract. No feature activation or release waiver."""
MODULE='0076_laporan_periode_aset'
REGISTRY_SHA='1e341390d08de1c94a4ba12dd664d3ccfdc8c34ef846631fc643f45b653e6bc5'

def compiled_contract():
    from . import next110_startup as reference
    return MODULE==reference.MODULE and REGISTRY_SHA==reference.REGISTRY_SHA and reference.pinned()
