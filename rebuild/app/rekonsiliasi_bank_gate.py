"""Bank evidence reader61 presence is independent of its business write flag.

The source contract is adopted only after the feature owner freezes SQL. Missing
or partial successors fail closed; no QA factory or privilege injection is used.
"""
import importlib
import os

VERSION='0061_rekonsiliasi_bank_manual'
FLAG='LAJUR_REKONSILIASI_BANK_ENABLED'
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname LIKE 'kas_bank_%')OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND(p.proname LIKE '%kas_bank%'OR p.proname='registri_rekonsiliasi_bank61'))OR EXISTS(SELECT FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND t.tgname='kas_bank_jaga_induk7')"
# Used by the DB operator/startup bridge only, which already verifies its role.
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0061_rekonsiliasi_bank_manual')"


def configured():return os.environ.get(FLAG)=='1'
def writable():return configured()and os.environ.get('LAJUR_POSTING_ENABLED')=='1'


def _contract():
    try:return importlib.import_module('.rekonsiliasi_bank_startup61',__package__)
    except ModuleNotFoundError:return None


def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)


def pinned():
    contract=_contract()
    return contract is not None and contract.pinned()


def ready(conn):
    from . import aset_gate62 as asset
    if asset.installed(conn):return asset.ready(conn)
    if not installed(conn):return False
    contract=_contract()
    return contract is not None and contract.pinned()and contract.ready(conn)


async def async_ready(conn):
    from . import aset_gate62 as asset
    probe=await conn.execute(asset.FOOTPRINT)
    if await probe.fetchone()==(True,):return await asset.async_ready(conn)
    probe=await conn.execute(FOOTPRINT)
    if await probe.fetchone()!=(True,):return False
    contract=_contract()
    return contract is not None and contract.pinned()and await contract.async_ready(conn)


def system_catalogue(conn):
    """Public read path; never queries the private migration table."""
    from . import aset_gate62 as asset
    if asset.installed(conn):return asset.system_catalogue(conn)
    if not ready(conn):raise ValueError('Rekonsiliasi bank belum terverifikasi.')
    contract=_contract()
    return contract.SYSTEM_AFTER


def expected_system_catalogue(conn):
    """DB startup also rejects a lone marker from a partial installation."""
    present=conn.execute(STARTUP_FOOTPRINT).fetchone()
    if present==(False,):return None
    if present!=(True,):raise ValueError('Instalasi rekonsiliasi bank tidak sesuai.')
    return system_catalogue(conn)
