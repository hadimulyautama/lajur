"""Company recurring42 adapter; shared System41 transport, canonical posting."""
import os
from . import jurnal_berulang_gate as gate, berulang_perusahaan_gate as company, jadwal_runner as engine
SYSTEM_PRINCIPALS=engine.SYSTEM_PRINCIPALS
from .jadwal_runner import State, connection
BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS
POLL_SECONDS=engine.POLL_SECONDS

def spec():
    return engine.Spec(company.async_ready,company.REGISTRY,company.MIGRATION_SHA,
        'SELECT * FROM lajur.jadwal_jatuh_tempo42(%s,%s)',
        'SELECT lajur.jalankan_jurnal_berulang42(%s,%s,%s,%s)','recurring41',
        principals_query=SYSTEM_PRINCIPALS,continue_after_progress=True,
        health_query='SELECT lajur.catat_kesehatan_otomasi41(%s,%s,%s,%s)')

async def tick(state,stop,*,connect=engine.system_connection):
    return await engine.tick(state,stop,spec(),connect=connect,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS)

async def serve(stop,state=None):
    return await engine.serve(stop,spec(),state,connect=engine.system_connection)

def enabled():
    return gate.configured() and gate.runner_configured() and os.environ.get('LAJUR_JURNAL_MANUAL_ENABLED')=='1' and os.environ.get('LAJUR_POSTING_ENABLED')=='1'
