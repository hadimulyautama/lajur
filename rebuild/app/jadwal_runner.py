"""Bounded scheduler transport shared by recurring journals and finite prepayments."""
import asyncio,logging,os
from dataclasses import dataclass
from uuid import UUID,uuid4
import psycopg
from . import db
from .konfigurasi import database
LOG=logging.getLogger(__name__)
BUDGET_SECONDS=20
MAX_EVENTS=10
MIN_DISPATCH_SECONDS=7
POLL_SECONDS=60
@dataclass(frozen=True)
class Spec:
    ready: object
    registry_query: str
    registry_sha: str
    due_query: str
    run_query: str
    log_tag: str
    dispatch_args: object = None

@dataclass
class State:
    role_cursor:str=''
async def connection(role=None):
    cfg=database(dict(os.environ))
    c=await psycopg.AsyncConnection.connect(host=cfg.host,dbname=cfg.nama,user=role or cfg.pengguna,
        password=db.role_password(role) if role else cfg.sandi,sslmode='verify-full',sslrootcert=cfg.ca,connect_timeout=3,
        options='-c statement_timeout=4000 -c lock_timeout=1000 -c idle_in_transaction_session_timeout=5000')
    if not c.pgconn.ssl_in_use:
        await c.close();raise ValueError('Koneksi privat tidak tersedia.')
    return c
async def _one(c,query,params=()):
    return await (await c.execute(query,params)).fetchone()
async def tick(state,stop,spec,*,connect=connection,budget_seconds=BUDGET_SECONDS,max_events=MAX_EVENTS,min_dispatch_seconds=MIN_DISPATCH_SECONDS):
    """One controlled pass. Production clock only comes from the SQL writer."""
    loop=asyncio.get_running_loop();deadline=loop.time()+budget_seconds
    result=dict(selected=0,committed=0,failed=0,conflicts=0,errors=0,timed_out=False)
    if stop.is_set():return result
    roles=[];excluded={}
    try:
        async with asyncio.timeout_at(deadline):
            identity=await connect()
            try:
                await identity.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                if not await spec.ready(identity):return dict(result,not_ready=True)
                query="""SELECT p.role_name FROM lajur.prinsipal p
                    JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
                    JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
                    JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
                    WHERE m.aktif AND u.aktif AND c.aktif AND m.peran='admin'
                    AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND p.role_name>%s
                    ORDER BY p.role_name LIMIT 100"""
                roles=[row[0] for row in await (await identity.execute(query,(state.role_cursor,))).fetchall()]
                if not roles and state.role_cursor:
                    state.role_cursor=''
                    roles=[row[0] for row in await (await identity.execute(query,('',))).fetchall()]
            finally:await identity.close()
            if not roles:return result
            while result['selected']<max_events and not stop.is_set():
                progress=False
                for role in roles:
                    if result['selected']>=max_events or stop.is_set() or deadline-loop.time()<min_dispatch_seconds:break
                    state.role_cursor=role
                    c=None
                    try:
                        c=await connect(role)
                        # Never carry a session/transaction across companies.
                        if await _one(c,spec.registry_query)!=(spec.registry_sha,):
                            raise ValueError('Reader jadwal belum siap.')
                        queue=await (await c.execute(spec.due_query,(1,excluded.get(role,[])))).fetchall()
                        await c.commit()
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
                        out=(await _one(c,spec.run_query,args))[0]
                        await c.commit()  # Receipt + journal become visible together.
                        result['committed']+=out['jenis']=='berhasil'
                        result['failed']+=out['jenis']=='gagal'
                    except psycopg.Error as exc:
                        if exc.sqlstate=='P0003':result['conflicts']+=1
                        else:result['errors']+=1
                    except ValueError:result['errors']+=1
                    finally:
                        if c is not None:await c.close()
                if not progress or deadline-loop.time()<min_dispatch_seconds:break
    except TimeoutError:result['timed_out']=True
    return result
async def serve(stop,spec,state=None):
    state=state or State()
    while not stop.is_set():
        try:
            result=await tick(state,stop,spec)
            if result.get('not_ready') or result['errors'] or result['failed'] or result['timed_out']:
                LOG.warning('%s_tick %s',spec.log_tag,result) # Aggregates only; no secrets or document data.
        except (psycopg.Error,ValueError):
            LOG.warning('%s_tick unavailable',spec.log_tag)
        if stop.is_set():break
        try:await asyncio.wait_for(stop.wait(),POLL_SECONDS)
        except TimeoutError:pass
