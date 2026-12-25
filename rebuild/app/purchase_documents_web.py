"""Staff ingress and React shell for quotes and orders; Rust owns the data."""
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

def shell(stage,active):
    """The page carries no business data; None keeps the native list available."""
    assets=frontend_assets.purchase_documents_markup()
    if not assets:return None
    body=pembelian_navigasi67.shell(stage)+'<div id="lajur-purchase-documents">'+frontend_assets.loading_status()+'</div><noscript><p>Daftar ini membutuhkan JavaScript. <a href="/pembelian?tab='+stage+'&amp;native=1">Buka daftar tanpa JavaScript</a>.</p></noscript>'+assets
    response=web._page('Pembelian',body,active,frontend_header=True)
    response.headers['Cache-Control']='no-store';return response
