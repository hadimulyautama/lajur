"""Finite prepaid38 adapter; SQL alone advances successfully committed occurrences."""
import os
from . import biaya_dimuka_gate as gate, biaya_dimuka_penanggung_gate as owner, jadwal_runner as engine
from uuid import UUID
from .jadwal_runner import State, connection
BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS

def dispatch_args(root,selected,key):
    if 'penugasan'not in selected:raise ValueError('Generasi penanggung jawab tidak tersedia.')
    assignment=selected['penugasan']
    if assignment is not None:
        if not isinstance(assignment,str):raise ValueError('Generasi penanggung jawab tidak valid.')
        try:assignment=UUID(assignment)
        except(ValueError,TypeError,AttributeError):raise ValueError('Generasi penanggung jawab tidak valid.')from None
    return(root,selected['versi'],selected['ordinal'],key,assignment)

def spec():
    # A schema39 reader rollout cannot dispatch40; ready stays closed until the
    # exact successor is installed. UI flag does not disable ownership checks.
    return engine.Spec(owner.async_ready,'SELECT lajur.registri_penanggung_biaya_dimuka40()',owner.MIGRATION_SHA,
        'SELECT * FROM lajur.biaya_dimuka_jatuh_tempo40(%s,%s)',
        'SELECT lajur.jalankan_pengakuan40(%s,%s,%s,%s,%s)','prepaid40',dispatch_args)

async def tick(state,stop,*,connect=connection):
    return await engine.tick(state,stop,spec(),connect=connect,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS)

async def serve(stop,state=None):
    return await engine.serve(stop,spec(),state)

def enabled():
    return gate.configured() and gate.runner_configured() and os.environ.get('LAJUR_POSTING_ENABLED')=='1'
