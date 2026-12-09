"""Settlement routes on the existing authenticated/HMAC ingress; no writer here."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from .receiving_api import PURCHASING,proxy,_bootstrap,error
from .internal_channel import ident
router=APIRouter();PREFIX=PURCHASING.prefix

@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request,PURCHASING)

@router.get(PREFIX+'/sources')
async def sources(request:Request):return await proxy(request,'/sources',PURCHASING)
@router.get(PREFIX+'/choices')
async def choices(request:Request):return await proxy(request,'/choices',PURCHASING)
@router.get(PREFIX+'/documents')
async def documents(request:Request):return await proxy(request,'/documents',PURCHASING)

async def identified(request,value,prefix,suffix=''):
    try:value=ident(value)
    except(ValueError,TypeError):return error('validation','Identitas dokumen tidak sah.',422,field='id')
    return await proxy(request,prefix+'/'+value+suffix,PURCHASING)

@router.get(PREFIX+'/sources/{value}')
async def source(request:Request,value:str):return await identified(request,value,'/sources')
@router.get(PREFIX+'/documents/{value}')
async def document(request:Request,value:str):return await identified(request,value,'/documents')
@router.get(PREFIX+'/documents/{value}/history')
async def history(request:Request,value:str):return await identified(request,value,'/documents','/history')
@router.get(PREFIX+'/documents/{value}/payments')
async def payments(request:Request,value:str):return await identified(request,value,'/documents','/payments')
@router.get(PREFIX+'/requests/{value}')
async def request_status(request:Request,value:str):return await identified(request,value,'/requests')
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview',PURCHASING)
@router.post(PREFIX+'/commands')
async def commands(request:Request):return await proxy(request,'/commands',PURCHASING)
