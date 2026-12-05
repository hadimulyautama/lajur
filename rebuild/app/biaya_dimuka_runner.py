"""Finite prepaid38 adapter; SQL alone advances successfully committed occurrences."""
import os
from . import biaya_dimuka_gate as gate, biaya_dimuka_penanggung_gate as owner, jadwal_runner as engine
from uuid import UUID
from .jadwal_runner import State, connection
BUDGET_SECONDS=engine.BUDGET_SECONDS
MAX_EVENTS=engine.MAX_EVENTS
MIN_DISPATCH_SECONDS=engine.MIN_DISPATCH_SECONDS

SYSTEM_PRINCIPALS="""SELECT p.role_name,p.perusahaan_id FROM lajur.eksekutor_perusahaan41 p
 JOIN lajur.perusahaan c ON c.id=p.perusahaan_id JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 WHERE p.aktif AND c.aktif AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND p.role_name>%s
 ORDER BY p.role_name LIMIT 100"""

def spec():
    from . import otomasi_perusahaan_gate as company
    return engine.Spec(company.async_ready,company.REGISTRY,company.MIGRATION_SHA,
        'SELECT * FROM lajur.biaya_dimuka_jatuh_tempo41(%s,%s)',
        'SELECT lajur.jalankan_pengakuan41(%s,%s,%s,%s)','prepaid41',
        principals_query=SYSTEM_PRINCIPALS,continue_after_progress=True,
        health_query='SELECT lajur.catat_kesehatan_otomasi41(%s,%s,%s,%s)')

async def tick(state,stop,*,connect=engine.system_connection):
    return await engine.tick(state,stop,spec(),connect=connect,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS)

async def serve(stop,state=None):
    return await engine.serve(stop,spec(),state,connect=engine.system_connection)

def enabled():
    return gate.configured() and gate.runner_configured() and os.environ.get('LAJUR_POSTING_ENABLED')=='1'
