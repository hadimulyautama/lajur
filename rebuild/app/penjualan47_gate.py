"""Complete-Sales successor. Partial installs never enable an older writer."""
import os
from . import pengiriman_gate as prior, penjualan47_startup as frozen

FLAG='LAJUR_PENJUALAN_UTUH_ENABLED'
FOOTPRINT=frozen.FOOTPRINT
CATALOG=frozen.CATALOG
REGISTRY=frozen.REGISTRY


def configured():return os.environ.get(FLAG)=='1'

def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)

def pinned():return prior.pinned()and frozen.pinned()

def checks():
    return [(FOOTPRINT,None,True),*frozen.catalogue_checks()]

def ready(conn):
    return pinned()and all(conn.execute(query,params).fetchone()==(expected,)for query,params,expected in checks())

async def async_ready(conn):
    if not pinned():return False
    for query,params,expected in checks():
        row=await conn.execute(query,params)
        if await row.fetchone()!=(expected,):return False
    return True
