"""Staff ingress and React shell for the three expense lists; Rust owns the data."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import web,biaya_berulang58_gate,biaya_dimuka_gate,dokumen_biaya_gate as gate,frontend_assets,receiving_api
router=APIRouter()
PROFILE=receiving_api.EXPENSES
API=PROFILE.prefix

def _closed(label=PROFILE.label):return receiving_api.error('unavailable',label+' belum diaktifkan.',503)

@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.enabled():return _closed()
    return await run_in_threadpool(receiving_api._bootstrap,request,PROFILE)

@router.get(API+'/documents')
async def documents(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'/documents',PROFILE)

@router.get(API+'/schedules')
async def schedules(request:Request):
    if not gate.enabled()or not biaya_berulang58_gate.configured():return _closed('Biaya Berulang')
    return await receiving_api.proxy(request,'/schedules',PROFILE)

@router.get(API+'/prepaid')
async def prepaid(request:Request):
    if not gate.enabled()or not biaya_dimuka_gate.configured():return _closed('Biaya Dibayar di Muka')
    return await receiving_api.proxy(request,'/prepaid',PROFILE)

@router.get(API+'/payees')
async def payees(request:Request):
    if not gate.enabled():return _closed()
    return await receiving_api.proxy(request,'/payees',PROFILE)

TITLES={'biaya':('Biaya','/biaya'),'berulang':('Biaya Berulang','/biaya/berulang'),'dimuka':('Biaya Dibayar di Muka','/biaya-dibayar-di-muka')}

def shell(request,active,tab,*,notice=''):
    """The page carries no list data; None keeps the native list available."""
    if request.query_params.get('native')=='1'or not gate.enabled():return None
    bundle=frontend_assets.expenses_markup()
    if not bundle:return None
    from . import biaya69_tampilan as ui
    title,path=TITLES[tab]
    body=ui.STYLES+ui.tabs(tab)+notice+'<div id="lajur-expenses">'+frontend_assets.loading_status()+'</div><noscript><p>Daftar ini membutuhkan JavaScript. <a href="'+path+'?native=1">Buka daftar tanpa JavaScript</a>.</p></noscript>'+bundle
    response=web._page(title,body,active)
    response.headers['Cache-Control']='no-store';return response
