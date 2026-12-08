"""Runtime switch and public metadata readiness for formal Aset Tetap62."""
import os
from . import aset_startup62 as spec,aset_startup63 as automation
FOOTPRINT='SELECT ('+spec.FOOTPRINT[7:]+')OR('+automation.FOOTPRINT[7:]+')'

def configured():return 'LAJUR_ASET_TETAP_ENABLED'in os.environ

def enabled():return os.getenv('LAJUR_ASET_TETAP_ENABLED')=='1'and os.getenv('LAJUR_POSTING_ENABLED')=='1'

def writable():return enabled()and os.getenv('LAJUR_ASET_TETAP_WRITE_ENABLED')=='1'

def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)

def contract(c):return automation if automation.installed(c)else spec

def ready(c):return contract(c).ready(c)

def automatic_ready(c):return automation.installed(c)and automation.ready(c)

def health_readiness(c):
    """One exact successor check, shared only by this health request."""
    present=installed(c)
    if not present:return False,False,False
    selected=contract(c)
    valid=selected.ready(c)
    return True,valid,valid and selected is automation

def system_catalogue(c):
    selected=contract(c)
    if not selected.ready(c):raise ValueError('Metadata aset belum terverifikasi.')
    return selected.SYSTEM_AFTER

async def async_ready(c):
    row=await c.execute(automation.FOOTPRINT)
    selected=automation if await row.fetchone()==(True,)else spec
    return await selected.async_ready(c)
