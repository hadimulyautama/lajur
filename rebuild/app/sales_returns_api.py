"""Sales Return ingress reuses genuine staff session, CSRF and signed hop."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from .receiving_api import SALES_RETURN,proxy,_bootstrap,error
from .internal_channel import ident
router=APIRouter();PREFIX=SALES_RETURN.prefix
@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request,SALES_RETURN)
async def identified(request,value,prefix,suffix=''):
    try:value=ident(value)
    except(ValueError,TypeError):return error('validation','Identitas Retur tidak sah.',422,field='id')
    return await proxy(request,prefix+'/'+value+suffix,SALES_RETURN)
@router.get(PREFIX+'/documents')
async def documents(request:Request):return await proxy(request,'/documents',SALES_RETURN)
@router.get(PREFIX+'/documents/{value}')
async def detail(request:Request,value:str):return await identified(request,value,'/documents')
@router.get(PREFIX+'/documents/{value}/history')
async def history(request:Request,value:str):return await identified(request,value,'/documents','/history')
@router.get(PREFIX+'/sources')
async def sources(request:Request):return await proxy(request,'/sources',SALES_RETURN)
@router.get(PREFIX+'/sources/{value}')
async def source(request:Request,value:str):return await identified(request,value,'/sources')
@router.get(PREFIX+'/choices')
async def choices(request:Request):return await proxy(request,'/choices',SALES_RETURN)
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview',SALES_RETURN)
@router.post(PREFIX+'/commands')
async def commands(request:Request):return await proxy(request,'/commands',SALES_RETURN)
@router.post(PREFIX+'/requests/status')
async def status(request:Request):return await proxy(request,'/requests/status',SALES_RETURN)
