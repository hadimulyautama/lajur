"""Company System transport for automatic book depreciation after activation.

Manual activation owns the explicit plan; SQL62 alone selects due occurrences,
validates the live plan/version/ordinal and decides book dates or held periods.
No local date, catch-up policy, creator membership or financial math lives here.
A dispatch uses the shared runner's attempt UUID; journal identity and exactly-once
occurrence enforcement remain inside the atomic SQL writer.
"""
import os
from . import aset_gate62 as gate,pengadaan_startup67 as metadata,jadwal_runner as engine
from .jadwal_runner import State

BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS
POLL_SECONDS=engine.POLL_SECONDS
SYSTEM_PRINCIPALS=engine.SYSTEM_PRINCIPALS


def enabled():
    """All switches are explicit; the new runner remains off by default."""
    return gate.enabled() and gate.writable() and os.getenv('LAJUR_ASET_SUSUT_RUNNER_ENABLED')=='1'


def spec():
    return engine.Spec(
        metadata.async_ready,metadata.REGISTRY,metadata.MIGRATION_SHA,
        'SELECT * FROM lajur.aset_susut_jatuh_tempo62(%s,%s)',
        'SELECT lajur.jalankan_susut_aset62(%s,%s,%s,%s)','aset62',
        principals_query=SYSTEM_PRINCIPALS,
        continue_after_progress=True,
        health_query='SELECT lajur.catat_kesehatan_aset62(%s,%s,%s,%s)',
    )


async def tick(state,stop,*,connect=engine.system_connection):
    if not enabled():
        return dict(selected=0,committed=0,failed=0,conflicts=0,errors=0,
                    timed_out=False,disabled=True)
    return await engine.tick(state,stop,spec(),connect=connect,
        budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,
        min_dispatch_seconds=MIN_DISPATCH_SECONDS)


async def serve(stop,state=None,*,connect=engine.system_connection):
    if not enabled():return
    return await engine.serve(stop,spec(),state,connect=connect)
