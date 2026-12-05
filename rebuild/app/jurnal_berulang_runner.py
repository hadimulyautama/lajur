"""Recurring36 adapter; shared transport never changes module accounting rules."""
import os
from . import jurnal_berulang_gate as gate, jadwal_runner as engine
from .jadwal_runner import State, connection
BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS
POLL_SECONDS=engine.POLL_SECONDS

def spec():
    return engine.Spec(gate.async_ready,'SELECT lajur.registri_jurnal_berulang36()',gate.MIGRATION_SHA,
        'SELECT * FROM lajur.jadwal_jatuh_tempo36(%s,%s)',
        'SELECT lajur.jalankan_jurnal_berulang36(%s,%s,%s,%s)','recurring36')

async def tick(state,stop,*,connect=connection):
    return await engine.tick(state,stop,spec(),connect=connect,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS)

async def serve(stop,state=None):
    return await engine.serve(stop,spec(),state)

def enabled():
    return gate.configured() and gate.runner_configured() and os.environ.get('LAJUR_JURNAL_MANUAL_ENABLED')=='1'
