"""Recurring-expense read capability and independent write/worker switches."""
import os
from . import biaya_berulang58_startup as frozen
VERSION=frozen.VERSION
MIGRATION_SHA=frozen.MIGRATION_SHA
CATALOG=frozen.CATALOG
FOOTPRINT=frozen.FOOTPRINT
REGISTRY=frozen.REGISTRY

def configured():return os.environ.get('LAJUR_BIAYA_BERULANG_ENABLED')=='1'
def runner_configured():return os.environ.get('LAJUR_BIAYA_BERULANG_RUNNER_ENABLED')=='1'
def pinned():return frozen.pinned()
def installed(conn):return frozen.installed(conn)
def ready(conn):
    from . import biaya_berulang59_gate as tax
    if tax.installed(conn):return tax.ready(conn)
    if tax.configured():return False
    return frozen.ready(conn)
async def async_ready(conn):
    from . import biaya_berulang59_gate as tax
    probe=await conn.execute(tax.FOOTPRINT)
    if await probe.fetchone()==(True,):return await tax.async_ready(conn)
    if tax.configured():return False
    return await frozen.async_ready(conn)
def checks():return list(frozen.catalogue_checks())
