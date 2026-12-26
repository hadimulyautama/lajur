"""Staff ingress and React shell for the cash and bank tabs; Rust owns the data."""
import os
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import web,frontend_assets,receiving_api
from .navigasi_halaman import STYLE
router=APIRouter()
PROFILE=receiving_api.CASH_BANK
API=PROFILE.prefix
PAGES={'rekening':('Kas & Bank','/kas-bank','Rekening'),'mutasi':('Mutasi Kas & Bank','/kas-bank/mutasi','Mutasi'),'pemasok':('Pembayaran Pemasok','/kas-bank/pembayaran-pemasok','Pembayaran pemasok')}

def _closed():return receiving_api.error('unavailable',PROFILE.label+' belum diaktifkan.',503)

@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not web._posting_enabled():return _closed()
    return await run_in_threadpool(receiving_api._bootstrap,request,PROFILE)

@router.get(API+'/accounts')
async def accounts(request:Request):
    if not web._posting_enabled():return _closed()
    return await receiving_api.proxy(request,'/accounts',PROFILE)

@router.get(API+'/movements')
async def movements(request:Request):
    if not web._posting_enabled():return _closed()
    return await receiving_api.proxy(request,'/movements',PROFILE)

def available(tab):return tab!='pemasok'or os.environ.get('LAJUR_SUPPLIER_MONEY71_ENABLED')=='1'

def shell(request,active,tab):
    """The page carries no list data; None keeps the native page available."""
    if request.query_params.get('native')=='1'or active[1]is None:return None
    bundle=frontend_assets.cash_bank_markup()
    if not bundle:return None
    title,_,_=PAGES[tab]
    links=''.join('<li><a href="'+path+'"'+(' aria-current="page"'if key==tab else'')+'>'+label+'</a></li>'for key,(_,path,label)in PAGES.items()if available(key))
    ledger='1'if os.environ.get('LAJUR_BUKU_BESAR_ENABLED')=='1'else'0'
    body=(STYLE+'<nav class="page-sections" data-cash-nav aria-label="Kas &amp; Bank"><ul>'+links+'</ul></nav>'
        +'<div id="lajur-cash-bank" data-ledger="'+ledger+'">'+frontend_assets.loading_status()+'</div>'
        +'<noscript><p>Daftar ini membutuhkan JavaScript. <a href="/kas-bank?native=1">Buka daftar tanpa JavaScript</a>.</p></noscript>'+bundle)
    response=web._page(title,body,active)
    response.headers['Cache-Control']='no-store';return response
