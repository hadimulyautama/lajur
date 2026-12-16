"""Runtime switch and public metadata readiness for formal Aset Tetap62."""
import os
from . import aset_startup62 as spec,aset_startup63 as automation,aset_startup64 as dependency,aset_startup65 as purchasing,aset_startup66 as tax_purchasing,pengadaan_startup67 as goods_purchasing,receiving_startup68 as receiving
from . import purchasing_startup69 as settlements
from . import lot_startup72 as lot, payment_correction_startup73 as correction,financial_startup74 as financial
AUTOMATION_CONTRACTS=(automation,dependency,purchasing,tax_purchasing,goods_purchasing,receiving,settlements,lot,correction,financial)
WORKER_CONTRACTS=tuple(selected for selected in AUTOMATION_CONTRACTS if selected is not automation)
FOOTPRINT='SELECT ('+spec.FOOTPRINT[7:]+')OR('+automation.FOOTPRINT[7:]+')OR('+dependency.FOOTPRINT[7:]+')OR('+purchasing.FOOTPRINT[7:]+')OR('+tax_purchasing.FOOTPRINT[7:]+')OR('+goods_purchasing.FOOTPRINT[7:]+')OR('+receiving.FOOTPRINT[7:]+')OR('+settlements.FOOTPRINT[7:]+')OR('+lot.FOOTPRINT[7:]+')OR('+correction.FOOTPRINT[7:]+')OR('+financial.FOOTPRINT[7:]+')'

def configured():return 'LAJUR_ASET_TETAP_ENABLED'in os.environ

def enabled():return os.getenv('LAJUR_ASET_TETAP_ENABLED')=='1'and os.getenv('LAJUR_POSTING_ENABLED')=='1'

def writable():return enabled()and os.getenv('LAJUR_ASET_TETAP_WRITE_ENABLED')=='1'

def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)

def contract(c):
    from .catalogue_reads118 import prime_current
    prime_current(c)
    return financial if financial.installed(c)else correction if correction.installed(c)else lot if lot.installed(c)else settlements if settlements.installed(c)else receiving if receiving.installed(c)else goods_purchasing if goods_purchasing.installed(c)else tax_purchasing if tax_purchasing.installed(c)else purchasing if purchasing.installed(c)else dependency if dependency.installed(c)else automation if automation.installed(c)else spec

def _ready_after_selection(c,selected):
    # financial.installed() already performs all strict pinned74 checks and
    # raises on any partial/drifted installation. Repeating ready() immediately
    # on the same connection replays the identical catalogue. Legacy selectors may only establish presence, so their existing
    # validation remains required.
    return selected is financial or selected.ready(c)

def ready(c):
    selected=contract(c)
    return _ready_after_selection(c,selected)

def automatic_ready(c):
    selected=contract(c)
    return selected in AUTOMATION_CONTRACTS and _ready_after_selection(c,selected)

def worker_ready(c):
    selected=contract(c)
    return selected in WORKER_CONTRACTS and _ready_after_selection(c,selected)

def health_readiness(c):
    """One exact successor check, shared only by this health request."""
    present=installed(c)
    if not present:return False,False,False
    selected=contract(c)
    valid=_ready_after_selection(c,selected)
    return True,valid,valid and selected in AUTOMATION_CONTRACTS

def system_catalogue(c):
    # The System getter already validates the full selected successor. Probe
    # presence first so contract() does not perform that same validation twice.
    # Partial/drifted74/75/76 still raises in the original strict getter.
    if financial.present(c):
        return financial.expected_system_catalogue(c)
    selected=contract(c)
    # Never read the legacy74 constant after a verified additive successor.
    # The getter validates that same successor before returning its System seal.
    if selected is financial:return financial.expected_system_catalogue(c)
    if not _ready_after_selection(c,selected):raise ValueError('Metadata aset belum terverifikasi.')
    # Settlement69 delegates readiness to70 when installed; its System digest
    # must follow the same verified successor, including after a DB restart.
    from . import advances_startup70 as advances
    from . import supplier_money_startup71 as money
    if selected is settlements and money.present(c):return money.SYSTEM_AFTER
    return advances.SYSTEM_AFTER if selected is settlements and advances.installed(c)else selected.SYSTEM_AFTER

async def async_ready(c):
    if financial._presence(await(await c.execute(financial.FOOTPRINT)).fetchone()):return await financial.async_ready(c)
    if correction._presence(await(await c.execute(correction.FOOTPRINT)).fetchone()):return await correction.async_ready(c)
    if lot._presence(await(await c.execute(lot.FOOTPRINT)).fetchone()):return await lot.async_ready(c)
    for selected in(settlements,receiving,goods_purchasing,tax_purchasing,purchasing,dependency,automation):
        row=await c.execute(selected.FOOTPRINT)
        if await row.fetchone()==(True,):return await selected.async_ready(c)
    return await spec.async_ready(c)
