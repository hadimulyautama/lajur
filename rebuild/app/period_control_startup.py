"""Compiled candidate source76 contract. No feature activation or release waiver."""
MODULE='0076_laporan_periode_aset'
REGISTRY_SHA='c292fa0ece2dc0d593ad3df25fba728e57874787b2736984e554094a9fa2ae2a'

def compiled_contract():
    from . import next110_startup as reference
    return MODULE==reference.MODULE and REGISTRY_SHA==reference.REGISTRY_SHA and reference.pinned()
