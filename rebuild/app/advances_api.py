"""DP ingress: same authenticated session, CSRF and bounded Rust transport."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from .receiving_api import ADVANCES,proxy,_bootstrap,error
from .internal_channel import ident
router=APIRouter();PREFIX=ADVANCES.prefix
@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request,ADVANCES)
@router.get(PREFIX+'/choices')
async def choices(request:Request):return await proxy(request,'/choices',ADVANCES)
async def identified(request,value,prefix,suffix=''):
    try:value=ident(value)
    except(ValueError,TypeError):return error('validation','Identitas dokumen tidak sah.',422,field='id')
    return await proxy(request,prefix+'/'+value+suffix,ADVANCES)
@router.get(PREFIX+'/orders/{value}')
async def order(request:Request,value:str):return await identified(request,value,'/orders')
@router.get(PREFIX+'/orders/{value}/documents')
async def documents(request:Request,value:str):return await identified(request,value,'/orders','/documents')
@router.get(PREFIX+'/orders/{value}/invoices')
async def invoices(request:Request,value:str):return await identified(request,value,'/orders','/invoices')
@router.get(PREFIX+'/invoices/{value}')
async def invoice(request:Request,value:str):return await identified(request,value,'/invoices')
@router.get(PREFIX+'/documents/{value}')
async def detail(request:Request,value:str):return await identified(request,value,'/documents')
@router.get(PREFIX+'/documents/{value}/history')
async def history(request:Request,value:str):return await identified(request,value,'/documents','/history')
@router.get(PREFIX+'/requests/{value}')
async def request_status(request:Request,value:str):return await identified(request,value,'/requests')
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview',ADVANCES)
@router.post(PREFIX+'/commands')
async def commands(request:Request):return await proxy(request,'/commands',ADVANCES)

@router.post(PREFIX+'/cancel-request')
async def cancel(request:Request):return await proxy(request,'/cancel-request',ADVANCES)
