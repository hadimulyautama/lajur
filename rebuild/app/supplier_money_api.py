"""Supplier money ingress: existing session, CSRF and private signed transport."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from .receiving_api import SUPPLIER_MONEY,proxy,_bootstrap,error
from .internal_channel import ident
router=APIRouter();PREFIX=SUPPLIER_MONEY.prefix
@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):return await run_in_threadpool(_bootstrap,request,SUPPLIER_MONEY)
async def identified(request,value,prefix,suffix=''):
    try:value=ident(value)
    except(ValueError,TypeError):return error('validation','Identitas dokumen tidak sah.',422,field='id')
    return await proxy(request,prefix+'/'+value+suffix,SUPPLIER_MONEY)
@router.get(PREFIX+'/advances')
async def advances(request:Request):return await proxy(request,'/advances',SUPPLIER_MONEY)
@router.get(PREFIX+'/direct-goods-advances')
async def direct_goods_advances(request:Request):return await proxy(request,'/direct-goods-advances',SUPPLIER_MONEY)
@router.get(PREFIX+'/purchase-defaults')
async def purchase_defaults(request:Request):return await proxy(request,'/purchase-defaults',SUPPLIER_MONEY)
@router.get(PREFIX+'/supplier-credit-default')
async def supplier_credit_default(request:Request):return await proxy(request,'/supplier-credit-default',SUPPLIER_MONEY)
@router.get(PREFIX+'/invoices')
async def invoices(request:Request):return await proxy(request,'/invoices',SUPPLIER_MONEY)
@router.get(PREFIX+'/suppliers')
async def suppliers(request:Request):return await proxy(request,'/suppliers',SUPPLIER_MONEY)
@router.get(PREFIX+'/accounts')
async def accounts(request:Request):return await proxy(request,'/accounts',SUPPLIER_MONEY)
@router.get(PREFIX+'/documents')
async def documents(request:Request):return await proxy(request,'/documents',SUPPLIER_MONEY)
@router.get(PREFIX+'/documents/{value}')
async def detail(request:Request,value:str):return await identified(request,value,'/documents')
@router.get(PREFIX+'/documents/{value}/history')
async def history(request:Request,value:str):return await identified(request,value,'/documents','/history')
@router.get(PREFIX+'/requests/{value}')
async def request_status(request:Request,value:str):return await identified(request,value,'/requests')
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await proxy(request,'/preview',SUPPLIER_MONEY)
@router.post(PREFIX+'/commands')
async def commands(request:Request):return await proxy(request,'/commands',SUPPLIER_MONEY)
@router.post(PREFIX+'/cancel-request')
async def cancel(request:Request):return await proxy(request,'/cancel-request',SUPPLIER_MONEY)


@router.get(PREFIX+'/purchase-policy')
async def purchase_policy(request:Request):
    return await proxy(request,'/purchase-policy',SUPPLIER_MONEY)

@router.get(PREFIX+'/purchase-policy/requests/{value}')
async def purchase_policy_status(request:Request,value:str):
    return await identified(request,value,'/purchase-policy/requests')
