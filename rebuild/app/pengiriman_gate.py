"""Bounded Pengiriman46 successor; no writer is enabled by an unverified schema."""
from . import pengiriman, pengiriman_startup46 as frozen, dp_pemesanan_gate as prior
VERSION=frozen.VERSION
MIGRATION_SHA=frozen.MIGRATION_SHA
EXPECTED=frozen.EXPECTED
ORDER44_AFTER=frozen.ORDER_AFTER
STOCK34_AFTER=frozen.STOCK_AFTER
AUTOMATION41_AFTER=frozen.SYSTEM_AFTER
NUMBER37_AFTER=frozen.NUMBER_AFTER
RELATIONS=frozen.RELATIONS
FUNCTIONS=frozen.FUNCTIONS
CATALOG=frozen.CATALOG
# Human/identity roles cannot read the private registry table. Runtime probes
# inspect only public catalogue identities; frozen startup checks the marker as
# the database operator, and ready() verifies the definer registry accessor.
FOOTPRINT="SELECT "+' OR '.join("to_regclass('lajur."+x+"')IS NOT NULL"for x in RELATIONS)+" OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+'))'
REGISTRY=frozen.REGISTRY

def enabled():return pengiriman.enabled()
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)

def checks():
    from . import pemesanan_gate as order,formula_opsional_gate as stock,otomasi_perusahaan_gate as automation,nomor_jurnal_gate as numbers
    # DP45 catalogue and frozen pins stay unchanged. Only actual46 deltas override.
    overrides={order.CATALOG:ORDER44_AFTER,stock.CATALOG:STOCK34_AFTER,automation.CATALOG:AUTOMATION41_AFTER,numbers.CATALOG:NUMBER37_AFTER}
    return [(q,p,overrides.get(q,v))for q,p,v in prior.checks()]+[(FOOTPRINT,None,True),(CATALOG,None,EXPECTED),(REGISTRY,None,MIGRATION_SHA)]

def pinned():
    return prior.pinned()and all(frozen._digest(v)for v in(EXPECTED,MIGRATION_SHA,ORDER44_AFTER,STOCK34_AFTER,AUTOMATION41_AFTER,NUMBER37_AFTER))

def ready(conn):
    if not pinned():return False
    from . import penjualan47_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return pinned()and all(conn.execute(q,p).fetchone()==(v,)for q,p,v in checks())

async def async_ready(conn):
    if not pinned():return False
    from . import penjualan47_gate as successor
    probe=await conn.execute(successor.FOOTPRINT)
    if await probe.fetchone()==(True,):return await successor.async_ready(conn)
    if not pinned():return False
    for q,p,v in checks():
        cursor=await conn.execute(q,p)
        if await cursor.fetchone()!=(v,):return False
    return True
