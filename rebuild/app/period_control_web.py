"""Private, UNMOUNTED host adapter; Rust/SQL own period rules and transaction commit."""
from uuid import UUID
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import receiving_api as api,period_control_startup as gate
router=APIRouter();PROFILE=api.PERIOD_CONTROL;PREFIX=PROFILE.prefix

def held():return api.error('unavailable','Kontrol periode belum terhubung ke kontrak rilis yang terverifikasi. Buku tidak berubah.',503)

@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.compiled_contract():return held()
    return await run_in_threadpool(api._bootstrap,request,PROFILE)

async def dispatch(request,suffix):
    if not gate.compiled_contract():return held()
    return await api.proxy(request,suffix,PROFILE)

@router.get(PREFIX+'/periods')
async def periods(request:Request):return await dispatch(request,'/periods')
@router.get(PREFIX+'/periods/{period_id}')
async def state(request:Request,period_id:UUID):return await dispatch(request,'/periods/'+str(period_id))
@router.get(PREFIX+'/periods/{period_id}/preview')
async def preview(request:Request,period_id:UUID):return await dispatch(request,'/periods/'+str(period_id)+'/preview')
@router.get(PREFIX+'/periods/{period_id}/history')
async def history(request:Request,period_id:UUID):return await dispatch(request,'/periods/'+str(period_id)+'/history')
@router.post(PREFIX+'/commands')
async def command(request:Request):return await dispatch(request,'/commands')
