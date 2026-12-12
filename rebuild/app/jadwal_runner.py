"""Bounded scheduler transport shared by recurring journals and finite prepayments."""
import asyncio,logging,os
from dataclasses import dataclass,field
from uuid import UUID,uuid4
import psycopg
from . import db,worker_metadata
from .konfigurasi import database
LOG=logging.getLogger(__name__)
RUNTIME_LOG=logging.getLogger('uvicorn.error')
BUDGET_SECONDS=20
MAX_EVENTS=10
MIN_DISPATCH_SECONDS=7
POLL_SECONDS=60
SYSTEM_PRINCIPALS="""SELECT p.role_name,p.perusahaan_id FROM lajur.eksekutor_perusahaan41 p
 JOIN lajur.perusahaan c ON c.id=p.perusahaan_id JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 WHERE p.aktif AND c.aktif AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND p.role_name>%s
 ORDER BY p.role_name LIMIT 100"""

@dataclass(frozen=True)
class Spec:
    ready: object
    registry_query: str
    registry_sha: str
    due_query: str
    run_query: str
    log_tag: str
    dispatch_args: object = None
    principals_query: str | None = None
    continue_after_progress: bool = False
    health_query: str | None = None

@dataclass
class State:
    role_cursor:str=''
    last_health:dict=field(default_factory=dict)
async def connection(role=None,*,system=False):
    cfg=database(dict(os.environ))
    c=await psycopg.AsyncConnection.connect(host=cfg.host,dbname=cfg.nama,user=role or cfg.pengguna,
        password=(db.system_password(role)if system else db.role_password(role)) if role else cfg.sandi,sslmode='verify-full',sslrootcert=cfg.ca,connect_timeout=3,
        options='-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000')
    if not c.pgconn.ssl_in_use:
        await c.close();raise ValueError('Koneksi privat tidak tersedia.')
    return c
async def _one(c,query,params=()):
    return await (await c.execute(query,params)).fetchone()
def catalogue_checks():
    # This is a query allowlist, never a ready verdict or a pre-executed check.
    # Legacy validators still execute/compare their own exact contracts. Unknown
    # catalogue queries pass through, so absence of a newer manifest is safe.
    try:
        from . import financial_startup74 as metadata
    except ImportError:
        return ()
    factory=getattr(metadata,'catalogue_checks',None)
    return tuple(factory()) if factory is not None else ()
async def metadata_ready(validator,connect):
    return await worker_metadata.ready(validator,connect,catalogue_checks())
async def tick(state,stop,spec,*,connect=connection,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS):
    """One controlled pass. Production clock only comes from the SQL writer."""
    loop=asyncio.get_running_loop();deadline=loop.time()+budget_seconds
    result=dict(selected=0,committed=0,failed=0,conflicts=0,errors=0,timed_out=False,
                phase='idle',metadata_ms=0,eligible_roles=0,scanned_roles=0,health_updates=0,health_errors=0)
    if stop.is_set():return result
    roles=[];excluded={};companies={}
    async def report(role,status,reason):
        if not spec.health_query or role not in companies:return
        previous=state.last_health.get(role)
        now=loop.time()
        if previous and previous[:2]==(status,reason)and now-previous[2]<30:return
        identity=None
        try:
            identity=await connect()
            await identity.execute(spec.health_query,(companies[role],spec.log_tag,status,reason))
            await identity.commit()
            state.last_health[role]=(status,reason,now)
            result['health_updates']+=1
        except(psycopg.Error,ValueError):
            result['health_errors']+=1
            LOG.warning('%s_health unavailable',spec.log_tag)
        finally:
            if identity is not None:await identity.close()
    try:
        async with asyncio.timeout_at(deadline):
            result['phase']='metadata';started=loop.time()
            try:
                valid=await metadata_ready(spec.ready,connect)
            finally:
                result['metadata_ms']=round((loop.time()-started)*1000,3)
            if not valid:return dict(result,not_ready=True)
            result['phase']='principals'
            identity=await connect()
            try:
                await identity.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                query="""SELECT p.role_name FROM lajur.prinsipal p
                    JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
                    JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
                    JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
                    WHERE m.aktif AND u.aktif AND c.aktif AND m.peran='admin'
                    AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND p.role_name>%s
                    ORDER BY p.role_name LIMIT 100"""
                query=spec.principals_query or query
                found=await(await identity.execute(query,(state.role_cursor,))).fetchall()
                roles=[row[0]for row in found];companies={row[0]:row[1]for row in found if len(row)>1}
                if not roles and state.role_cursor:
                    state.role_cursor=''
                    found=await(await identity.execute(query,('',))).fetchall()
                    roles=[row[0]for row in found];companies={row[0]:row[1]for row in found if len(row)>1}
            finally:await identity.close()
            result['eligible_roles']=len(roles)
            if not roles:
                result['phase']='complete';return result
            while result['selected']<max_events and not stop.is_set():
                progress=False
                for role in roles:
                    if result['selected']>=max_events or stop.is_set() or deadline-loop.time()<min_dispatch_seconds:break
                    state.role_cursor=role
                    c=None
                    try:
                        result['phase']='role_connect';c=await connect(role)
                        # Never carry a session/transaction across companies.
                        result['phase']='registry'
                        if await _one(c,spec.registry_query)!=(spec.registry_sha,):
                            raise ValueError('Reader jadwal belum siap.')
                        result['phase']='select_due'
                        queue=await (await c.execute(spec.due_query,(1,excluded.get(role,[])))).fetchall()
                        await c.commit()
                        result['scanned_roles']+=1;result['phase']='heartbeat'
                        await report(role,'siap','')
                        if not queue:continue
                        selected=queue[0][0];root=UUID(selected['akar'])
                        excluded.setdefault(role,[]).append(root)
                        result['selected']+=1;progress=True
                        # Selection must not implicitly authorize a changed version/event.
                        if stop.is_set() or deadline-loop.time()<min_dispatch_seconds:break
                        budget_ms=min(4000,int((deadline-loop.time()-2)*1000))
                        await c.execute("SELECT set_config('statement_timeout',%s,true),set_config('lock_timeout',%s,true)",(str(budget_ms),str(min(1000,budget_ms))))
                        key=uuid4()
                        args=spec.dispatch_args(root,selected,key)if spec.dispatch_args else(root,selected['versi'],selected['ordinal'],key)
                        result['phase']='dispatch'
                        out=(await _one(c,spec.run_query,args))[0]
                        await c.commit()  # Receipt + journal become visible together.
                        result['committed']+=out['jenis']=='berhasil'
                        result['failed']+=out['jenis']=='gagal'
                    except psycopg.Error as exc:
                        if exc.sqlstate=='P0003':result['conflicts']+=1
                        else:
                            result['errors']+=1
                            await report(role,'gangguan','transport')
                    except ValueError:
                        result['errors']+=1
                        await report(role,'gangguan','konfigurasi')
                    finally:
                        if c is not None:await c.close()
                if not progress or deadline-loop.time()<min_dispatch_seconds:break
            result['phase']='complete'
    except TimeoutError:result['timed_out']=True
    return result
async def serve(stop,spec,state=None,*,connect=connection):
    state=state or State();completed_reported=False
    while not stop.is_set():
        result={}
        try:
            result=await tick(state,stop,spec,connect=connect)
            if result.get('not_ready') or result['errors'] or result['failed'] or result['timed_out'] or result.get('health_errors'):
                completed_reported=False
                LOG.warning('%s_tick %s',spec.log_tag,result) # Aggregates only; no secrets or document data.
            elif not completed_reported:
                RUNTIME_LOG.info('%s_tick_completed %s',spec.log_tag,result)
                completed_reported=True
        except (psycopg.Error,ValueError):
            completed_reported=False
            LOG.warning('%s_tick unavailable',spec.log_tag)
        if stop.is_set():break
        delay=.25 if spec.continue_after_progress and result.get('committed',0)>0 else POLL_SECONDS
        try:await asyncio.wait_for(stop.wait(),delay)
        except TimeoutError:pass

async def system_connection(role=None):
    return await connection(role,system=True)
