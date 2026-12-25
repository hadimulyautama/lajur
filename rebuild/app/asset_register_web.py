"""Staff ingress and React shell for the asset register list; Rust owns the data.

The shell opens no database transaction: the Rust read verifies the installed
schema itself, so the page does not repeat the catalogue checks of the forms.
"""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import web,aset_gate62 as gate,frontend_assets,receiving_api
router=APIRouter()
PROFILE=receiving_api.ASSET_REGISTER
API=PROFILE.prefix

def _closed():return receiving_api.error('unavailable',PROFILE.label+' belum diaktifkan.',503)

@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.enabled():return _closed()
    return await run_in_threadpool(receiving_api._bootstrap,request,PROFILE)

@router.get(API)
async def assets(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'',PROFILE)

def shell(request):
    """The page carries no list data; None keeps the native list available."""
    if request.query_params.get('native')=='1'or not gate.enabled():return None
    bundle=frontend_assets.asset_register_markup()
    if not bundle:return None
    active=web._session(request)
    if active[1]is None:return None
    body='<div id="lajur-asset-register">'+frontend_assets.loading_status()+'</div><noscript><p>Daftar ini membutuhkan JavaScript. <a href="/aset-tetap?native=1">Buka daftar tanpa JavaScript</a>.</p></noscript>'+bundle
    response=web._page('Aset Tetap',body,active)
    response.headers['Cache-Control']='no-store';return response
