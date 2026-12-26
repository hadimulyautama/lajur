"""Staff ingress and React shell for purchase document lists; Rust owns the data."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import web,aset_gate62 as gate,frontend_assets,pembelian_navigasi67,receiving_api
router=APIRouter()
PROFILE=receiving_api.PURCHASE_DOCUMENTS
API=PROFILE.prefix

def _closed():return receiving_api.error('unavailable',PROFILE.label+' belum diaktifkan.',503)

@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.enabled():return _closed()
    return await run_in_threadpool(receiving_api._bootstrap,request,PROFILE)

@router.get(API)
async def documents(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'',PROFILE)

@router.get(API+'/assets')
async def assets(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'/assets',PROFILE)

@router.get(API+'/payments')
async def payments(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'/payments',PROFILE)

def shell(stage,active,*,asset=False):
    """The page carries no business data; None keeps the native list available."""
    bundle=frontend_assets.purchase_documents_markup()
    if not bundle:return None
    native=('/pembelian-aset'if asset else'/pembelian')+'?tab='+stage+'&amp;native=1'
    body=pembelian_navigasi67.shell(stage,asset=asset)+'<div id="'+('lajur-asset-purchases'if asset else'lajur-purchase-documents')+'">'+frontend_assets.loading_status()+'</div><noscript><p>Daftar ini membutuhkan JavaScript. <a href="'+native+'">Buka daftar tanpa JavaScript</a>.</p></noscript>'+bundle
    response=web._page('Pembelian',body,active,frontend_header=True)
    response.headers['Cache-Control']='no-store';return response
