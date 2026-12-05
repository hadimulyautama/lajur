"""Finite prepaid38 adapter; SQL alone advances successfully committed occurrences."""
import os
from . import biaya_dimuka_gate as gate, jadwal_runner as engine
from .jadwal_runner import State, connection
BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS

def spec():
    return engine.Spec(gate.async_ready,'SELECT lajur.registri_biaya_dimuka38()',gate.MIGRATION_SHA,
        'SELECT * FROM lajur.biaya_dimuka_jatuh_tempo38(%s,%s)',
        'SELECT lajur.jalankan_pengakuan38(%s,%s,%s,%s)','prepaid38')

async def tick(state,stop,*,connect=connection):
    return await engine.tick(state,stop,spec(),connect=connect,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS)

async def serve(stop,state=None):
    return await engine.serve(stop,spec(),state)

def enabled():
    return gate.configured() and gate.runner_configured() and os.environ.get('LAJUR_POSTING_ENABLED')=='1'
