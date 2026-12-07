"""Independent VAT-entry switch; schema readiness never depends on feature flags."""
import os
from . import biaya_berulang59_startup as frozen
VERSION=frozen.VERSION
MIGRATION_SHA=frozen.MIGRATION_SHA
FOOTPRINT=frozen.FOOTPRINT
REGISTRY=frozen.REGISTRY

def configured():return os.environ.get('LAJUR_PPN_BIAYA_BERULANG_ENABLED')=='1'
def pinned():return frozen.pinned()
def installed(conn):return frozen.installed(conn)
def ready(conn):return frozen.ready(conn)
async def async_ready(conn):return await frozen.async_ready(conn)
def checks():return list(frozen.catalogue_checks())
