"""Readiness only; the existing correction write switch remains authoritative."""
from . import biaya_lunas57_startup as frozen

VERSION=frozen.VERSION
MIGRATION_SHA=frozen.MIGRATION_SHA
EXPECTED=frozen.EXPECTED
FOOTPRINT=frozen.FOOTPRINT
CATALOG=frozen.CATALOG
REGISTRY=frozen.REGISTRY


def pinned():
    return frozen.pinned()


def installed(conn):
    return frozen.installed(conn)


def catalogue_checks():
    yield from frozen.catalogue_checks()


def checks():
    return list(catalogue_checks())


def ready(conn):
    from . import biaya_berulang58_gate as successor
    if successor.installed(conn):return successor.ready(conn)
    return frozen.ready(conn)


async def async_ready(conn):
    from . import biaya_berulang58_gate as successor
    probe=await conn.execute(successor.FOOTPRINT)
    if await probe.fetchone()==(True,):return await successor.async_ready(conn)
    return await frozen.async_ready(conn)


def expected_system_catalogue(conn):
    return frozen.expected_system_catalogue(conn)
