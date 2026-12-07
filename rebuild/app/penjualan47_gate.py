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
    if not pinned():return False
    from . import biaya_berulang58_gate as recurring
    if recurring.installed(conn):return recurring.ready(conn)
    from . import biaya_lunas57_gate as settled
    if settled.installed(conn):return settled.ready(conn)
    return all(conn.execute(query,params).fetchone()==(expected,)for query,params,expected in checks())

async def async_ready(conn):
    if not pinned():return False
    from . import biaya_berulang58_gate as recurring
    probe=await conn.execute(recurring.FOOTPRINT)
    if await probe.fetchone()==(True,):return await recurring.async_ready(conn)
    from . import biaya_lunas57_gate as settled
    probe=await conn.execute(settled.FOOTPRINT)
    if await probe.fetchone()==(True,):return await settled.async_ready(conn)
    for query,params,expected in checks():
        row=await conn.execute(query,params)
        if await row.fetchone()!=(expected,):return False
    return True
