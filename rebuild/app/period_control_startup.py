"""Compiled candidate source76 contract. No feature activation or release waiver."""
MODULE='0076_laporan_periode_aset'
REGISTRY_SHA='7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a'

def compiled_contract():
    from . import next110_startup as reference
    return MODULE==reference.MODULE and REGISTRY_SHA==reference.REGISTRY_SHA and reference.pinned()
