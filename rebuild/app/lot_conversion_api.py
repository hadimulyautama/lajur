"""Lot conversion ingress reuses verified staff session, CSRF and signed hop.
No inventory calculation, credentials, SQL or second posting writer here.
"""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from .receiving_api import LOT_CONVERSION,proxy,_bootstrap,error
from .internal_channel import ident
router=APIRouter();PREFIX=LOT_CONVERSION.prefix
@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request,LOT_CONVERSION)
async def identified(request,value,prefix,suffix=''):
    try:value=ident(value)
    except(ValueError,TypeError):return error('validation','Identitas konversi tidak sah.',422,field='id')
    return await proxy(request,prefix+'/'+value+suffix,LOT_CONVERSION)
@router.get(PREFIX+'/availability')
async def availability(request:Request):return await proxy(request,'/availability',LOT_CONVERSION)
@router.get(PREFIX+'/available-lots')
async def available_lots(request:Request):return await proxy(request,'/available-lots',LOT_CONVERSION)
@router.get(PREFIX+'/lots')
async def lots(request:Request):return await proxy(request,'/lots',LOT_CONVERSION)
@router.get(PREFIX+'/warehouses')
async def warehouses(request:Request):return await proxy(request,'/warehouses',LOT_CONVERSION)
@router.get(PREFIX+'/products')
async def products(request:Request):return await proxy(request,'/products',LOT_CONVERSION)
@router.get(PREFIX+'/accounts')
async def accounts(request:Request):return await proxy(request,'/accounts',LOT_CONVERSION)
@router.get(PREFIX+'/formulas')
async def formulas(request:Request):return await proxy(request,'/formulas',LOT_CONVERSION)
@router.get(PREFIX+'/formulas/{value}')
async def formula(request:Request,value:str):return await identified(request,value,'/formulas')
@router.get(PREFIX+'/documents')
async def documents(request:Request):return await proxy(request,'/documents',LOT_CONVERSION)
@router.get(PREFIX+'/documents/{value}')
async def detail(request:Request,value:str):return await identified(request,value,'/documents')
@router.get(PREFIX+'/documents/{value}/lots')
async def correction_lots(request:Request,value:str):return await identified(request,value,'/documents','/lots')
@router.get(PREFIX+'/documents/{value}/history')
async def history(request:Request,value:str):return await identified(request,value,'/documents','/history')
@router.get(PREFIX+'/requests/{value}')
async def request_status(request:Request,value:str):return await identified(request,value,'/requests')
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview',LOT_CONVERSION)
@router.post(PREFIX+'/apply')
async def apply(request:Request):return await proxy(request,'/apply',LOT_CONVERSION)
@router.post(PREFIX+'/cancel')
async def cancel(request:Request):return await proxy(request,'/cancel',LOT_CONVERSION)
