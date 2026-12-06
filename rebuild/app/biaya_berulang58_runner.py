"""Recurring Biaya transport; all financial decisions remain in SQL58.

Each dispatch has a fresh attempt UUID from jadwal_runner. A failed receipt is
an immutable attempt, so reusing that UUID forever would prevent recovery.
The canonical document/save/post identities are deterministic in SQL by
company + schedule root + ordinal, independent of template version or attempt.
For an uncertain individual request, reconcile its receipt using the same
attempt key; never turn an unresolved request into a blind local retry.
"""
from . import biaya_berulang58_gate as gate
from . import dokumen_biaya_gate as expenses
from . import jadwal_runner as engine
from .jadwal_runner import State

BUDGET_SECONDS = engine.BUDGET_SECONDS
MAX_EVENTS = engine.MAX_EVENTS
MIN_DISPATCH_SECONDS = engine.MIN_DISPATCH_SECONDS
POLL_SECONDS = engine.POLL_SECONDS
SYSTEM_PRINCIPALS = engine.SYSTEM_PRINCIPALS


def enabled():
    """Both new switches default off; ordinary expense posting is required."""
    return gate.configured() and gate.runner_configured() and expenses.enabled()


def spec():
    return engine.Spec(
        gate.async_ready, gate.REGISTRY, gate.MIGRATION_SHA,
        'SELECT * FROM lajur.biaya_berulang_jatuh_tempo58(%s,%s)',
        'SELECT lajur.jalankan_biaya_berulang58(%s,%s,%s,%s)', 'biaya58',
        principals_query=SYSTEM_PRINCIPALS,
        continue_after_progress=True,
        health_query='SELECT lajur.catat_kesehatan_biaya_berulang58(%s,%s,%s,%s)',
    )


async def tick(state, stop, *, connect=engine.system_connection):
    if not enabled():
        return dict(selected=0, committed=0, failed=0, conflicts=0, errors=0,
                    timed_out=False, disabled=True)
    return await engine.tick(
        state, stop, spec(), connect=connect,
        budget_seconds=BUDGET_SECONDS, max_events=MAX_EVENTS,
        min_dispatch_seconds=MIN_DISPATCH_SECONDS,
    )


async def serve(stop, state=None, *, connect=engine.system_connection):
    if not enabled():
        return
    return await engine.serve(stop, spec(), state, connect=connect)
